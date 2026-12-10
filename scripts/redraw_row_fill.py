#!/usr/bin/env python3
"""Batch whole-row redraw fill for the residual supplement slots.

For every spec row (one delivery account) render ``len(remaining)`` replacements
with ``redraw_row_preview.render``: borrow another user's real comment frame,
erase the whole row softly (texture-preserving), paste the target's own
"badge + full username + colon" sprite, write an LLM body sentence and draw the
delivery green box.

Scan safety: every generated image is assigned to a video frame whose
video-region md5 is not present among the account's current images and is not
reused by another generated image of the same account.  Each replacement thus
forms a brand-new single-image frame group inside the account, so the
``<=3 mocks per frame`` and ``no adjacent serials`` rules cannot be triggered,
whatever slot order the apply step pairs them in.

Output layout matches ``apply_retime_replacements.py``::

    <out>/<sha1(corpus_root|platform_key)[:10]>/<account-dir>/NNN.jpg

Usage::

    python3 -I scripts/redraw_row_fill.py \
        --spec /tmp/retime5-residual.json --delivery 交付 --out /tmp/redraw_fill
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import random
import sys
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "mock_scale" / "rows"))
sys.path.insert(0, str(REPO / "mock_scale" / "core"))
import redraw_row_preview as RP  # noqa: E402
import rows_mock as RM  # noqa: E402


def frame_hash_bytes(data: bytes) -> str:
    im = Image.open(io.BytesIO(data)).convert("RGB")
    w, h = im.size
    c = im.crop((0, int(h * 0.16), w, int(h * 0.46)))
    return hashlib.md5(c.tobytes()).hexdigest()


def group_of(corpus: str, platform: str) -> str:
    key = RP.PLATFORM_KEY.get(platform, platform)
    return hashlib.sha1(f"{corpus}|{key}".encode()).hexdigest()[:10]


def map_path(path: str, maps: list[tuple[str, str]]) -> str:
    for src, dst in maps:
        if path == src or path.startswith(src.rstrip("/") + "/"):
            return dst + path[len(src):]
    return path


def load_bodies(path: str) -> list[str]:
    bodies, seen = [], set()
    for line in open(path, encoding="utf-8"):
        if not line.strip():
            continue
        t = RP.clean_text(json.loads(line).get("text", ""))
        if 2 <= len(t) <= 40 and t not in seen and not RP.is_noise(t) \
                and "：" not in t and ":" not in t:
            seen.add(t)
            bodies.append(t)
    return bodies


def fill_row(row: dict, args, bodies: list[str], maps: list[tuple[str, str]]) -> dict:
    platform = str(row["platform"])
    plat = RP.PLATFORM_KEY[platform]
    target = str(row["account_key"])
    dir_name = str(row["dir_name"])
    remaining = sorted(row.get("remaining") or [])
    need = len(remaining)
    corpus_local = Path(map_path(str(row["corpus_root"]), maps))
    out_dir = Path(args.out) / group_of(str(row["corpus_root"]), platform) / dir_name
    base_report = {"dir_name": dir_name, "platform": platform, "target": target,
                   "need": need, "corpus": str(corpus_local)}
    if need == 0:
        return {**base_report, "made": 0, "skipped": "no slots"}
    existing = sorted(p for p in out_dir.glob("*.jpg")) if out_dir.is_dir() else []
    if len(existing) >= need and not args.force:
        return {**base_report, "made": len(existing), "skipped": "already generated"}

    manifest = corpus_local / "manifest.json"
    if not manifest.is_file():
        return {**base_report, "made": 0, "error": "no manifest"}
    doc = RM.load_manifest(corpus_local)
    segs = [s["name"] for s in doc.get("segments") or []]
    rows_idx = {s: RM.load_rows(corpus_local.parent / s) for s in segs}

    own_rows = []
    for u in doc.get("users") or []:
        if str(u.get("username")) != target:
            continue
        for im in u.get("images") or []:
            rs = RP.rows_at(rows_idx, im.get("seg"), im["t"])
            r = RM.owner_row(rs, im.get("roi")) if rs else None
            if r:
                own_rows.append((r, corpus_local / im["rel"]))
    if not own_rows:
        return {**base_report, "made": 0, "error": "target not in manifest rows"}
    color = RP.measure_color(own_rows, plat)
    body_color = RP.measure_body_color(own_rows, plat)
    r0, p0 = own_rows[0]
    b0, c0 = r0.get("box") or [], r0.get("colon_box") or []
    if len(b0) != 4:
        return {**base_report, "made": 0, "error": "target row has no box"}
    bl = r0.get("badge_left") or 0
    sx0 = bl if (b0[0] - bl) > 20 else b0[0]
    sx1 = c0[2] if c0 and c0[0] > b0[0] else b0[2]
    sprite = RP.build_sprite(Image.open(p0), (sx0, b0[1], sx1, b0[3]))

    zpath = Path(args.delivery) / str(row["zip"])
    prefix = remaining[0].rsplit("/", 1)[0] + "/"
    avoid: set[str] = set()
    with ZipFile(zpath) as zf:
        for n in zf.namelist():
            if n.startswith(prefix) and n.lower().endswith((".jpg", ".jpeg")):
                try:
                    avoid.add(frame_hash_bytes(zf.read(n)))
                except Exception:  # noqa: BLE001
                    continue

    font_size = RP.FONT_SIZE[plat]
    rng = random.Random(args.seed + int(hashlib.sha1(dir_name.encode()).hexdigest()[:8], 16))
    usage: Counter = Counter()
    used: set[str] = set()
    made = []
    out_dir.mkdir(parents=True, exist_ok=True)
    for u in doc.get("users") or []:
        if str(u.get("username")) == target:
            continue
        for im in u.get("images") or []:
            if im.get("label") != "正面":
                continue
            rs = RP.rows_at(rows_idx, im.get("seg"), im["t"])
            if not rs:
                continue
            r = RM.owner_row(rs, im.get("roi"))
            if not r or not RM.is_single_line(r, rs) or not RM.gap_ok(r, rs):
                continue
            res = RP.render(corpus_local / im["rel"], rs, r, target, color, plat, bodies,
                            rng, font_size, sprite=sprite, usage=usage,
                            body_color=body_color)
            if not res:
                continue
            data, meta = res
            h = frame_hash_bytes(data)
            if h in avoid or h in used:
                continue
            used.add(h)
            idx = len(made) + 1
            p = out_dir / f"{idx:03d}.jpg"
            p.write_bytes(data)
            made.append({"file": p.name, "base_user": u.get("dir"),
                         "base_image": im.get("rel"), "base_row": r.get("text"), **meta})
            print(f"  {dir_name} {idx}/{need} {u.get('dir')}/{im.get('rel')} "
                  f"[{meta['body']}]", flush=True)
            if len(made) >= need:
                break
        if len(made) >= need:
            break
    return {**base_report, "made": len(made), "sprite": [sx0, b0[1], sx1, b0[3]],
            "name_color": list(color), "body_color": list(body_color), "items": made}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--delivery", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--bodies",
                    default=str(REPO / "mock_scale/mock/data/bodies_llm_live.jsonl"))
    ap.add_argument("--map", action="append", default=[],
                    help="路径映射 src=dst，可多次；默认 /root/oss-bucket=/home/puyu/oss-bucket")
    ap.add_argument("--only", default="", help="只跑这些 dir_name（逗号分隔）")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    maps = [tuple(p.split("=", 1)) for p in args.map if "=" in p]
    if not maps:
        maps = [("/root/oss-bucket", "/home/puyu/oss-bucket")]
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    only = {s for s in args.only.split(",") if s}
    if only:
        spec = [r for r in spec if r["dir_name"] in only]
    bodies = load_bodies(args.bodies)
    Path(args.out).mkdir(parents=True, exist_ok=True)
    print(f"spec rows={len(spec)} slots={sum(len(r.get('remaining') or []) for r in spec)} "
          f"bodies={len(bodies)}", flush=True)
    reports = []
    for row in spec:
        print(f"[{row['dir_name']}] {row['platform']} need={len(row.get('remaining') or [])}",
              flush=True)
        rep = fill_row(row, args, bodies, maps)
        reports.append(rep)
        if rep.get("error"):
            print(f"  FAIL {rep['error']}", flush=True)
        else:
            print(f"  made {rep['made']}/{rep['need']}", flush=True)
    (Path(args.out) / "report.json").write_text(
        json.dumps(reports, ensure_ascii=False, indent=1), encoding="utf-8")
    short = [r for r in reports if r.get("made", 0) < r["need"]]
    print(f"rows={len(reports)} short={len(short)} "
          f"made={sum(r.get('made', 0) for r in reports)}/"
          f"{sum(r['need'] for r in reports)}")
    return 0 if not short else 1


if __name__ == "__main__":
    raise SystemExit(main())
