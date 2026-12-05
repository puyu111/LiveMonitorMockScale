#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""快手多样例：用直播交付树（manifest.json + comments.jsonl）跑补图。

每条样例都要求：
  * 用户名↔冒号、冒号↔正文两段距离不变；
  * ROI 右沿之外（卡片/视频画面）改动像素 = 0；
  * 名字不截断、正文过八道闸。

生成单文件 HTML（含真实昵称/截图，本地、不进 git）。
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "mock_scale" / "core"))

import batch_body  # noqa: E402
import body_text  # noqa: E402
import draw_text  # noqa: E402
import platforms  # noqa: E402
import replace_username as ru  # noqa: E402
import upstream_geom  # noqa: E402

KS_SRC = Path("/home/puyu/livepipe_batches/09-30_全球车的中国路_快手/out/"
              "2026-0930-1006全球车的中国路/09-30/快手/all_users_正面_3张以上")
BODIES = ROOT / "mock_scale" / "mock" / "data" / "bodies.jsonl"
PLATFORM = "kuaishou_app"
TARGETS = ["二哥", "小兰", "西瓜", "快乐野猴子", "智林苑李雷婷", "看淡一切", "TEL人间十二月"]


def b64(img: Image.Image, max_width: int = 900) -> str:
    if img.width > max_width:
        img = img.resize((max_width, round(img.height * max_width / img.width)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def crop(img: np.ndarray, roi, pad: int = 14) -> Image.Image:
    x0, y0, x1, y1 = roi
    y0, y1 = max(0, y0 - pad), min(img.shape[0], y1 + pad)
    out = Image.fromarray(img[y0:y1, :])
    return out.resize((900, round(out.height * 900 / out.width)), Image.LANCZOS)


def gap(reg):
    if not reg.ok or not reg.colon_x:
        return None
    return int(reg.lines[0].left - reg.colon_x[1] - 1)


def candidates(width: int, em: int) -> list[str]:
    font = draw_text.load_font(em)
    out = []
    for line in BODIES.open(encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        t = json.loads(line)["text"]
        if abs(draw_text.measure_ink(t, font)[0] - width) <= em * 0.9:
            out.append(t)
    return out or ["好靓", "大气", "真棒"]


def run_one(source: Path, gs, man: dict, rel: str, roi, target: str, used: dict) -> dict | None:
    geom = gs.items.get(rel)
    if not geom or not geom.get("colon_box"):
        return None
    path = source / rel
    img = np.array(Image.open(path).convert("RGB"))
    try:
        orig = body_text.measure_body(img, geom, platform=PLATFORM)
    except Exception:  # noqa: BLE001
        return None
    if not orig.ok or orig.lines[0].width < 80:
        return None
    out = ru.process_image(
        path, target, bbox=tuple(roi), inset=0, vinset=0, geom=geom,
        profile=platforms.profile_for(PLATFORM), fill_slot=False,
        keep_result=True, save_output=False, save_compare=False,
    )
    if not out.ok or out.truncated_chars or out.overflow_px:
        return None
    res = out.result_image
    sg = batch_body._shift_geom(geom, out.tail_shift_px)
    try:
        mid = body_text.measure_body(res, sg, platform=PLATFORM)
    except Exception:  # noqa: BLE001
        return None
    if not mid.ok:
        return None
    texts = candidates(mid.lines[0].width, mid.em)
    rec = batch_body.process_one(res, "demo/1.png", sg, texts, used, 1,
                                platform=PLATFORM, body_color=(255, 255, 255))
    if rec["status"] != "ok":
        return None
    final = rec["image"]
    fin = body_text.measure_body(final, sg, platform=PLATFORM)
    if not fin.ok:
        return None
    diff = np.abs(final.astype(int) - img.astype(int)).max(axis=2) > 8
    right_changed = int(diff[:, roi[2] + 2:].sum())
    jb, ja = int(out.join_gap), int(out.gap_now)
    bb, ba = gap(orig), gap(fin)
    if jb != ja or bb != ba or right_changed != 0:
        return None
    used[rec["text"]] = used.get(rec["text"], 0) + 1
    return {
        "rel": rel,
        "user": rel.split("/")[0],
        "target": target,
        "before": b64(crop(img, roi)),
        "mid": b64(crop(res, roi)),
        "final": b64(crop(final, roi)),
        "join": (jb, ja),
        "body": (bb, ba),
        "card": right_changed,
        "text": rec["text"],
    }


CSS = """
:root{--bg:#0d0f13;--card:#161a21;--line:#2a303b;--txt:#e7eaf0;--dim:#9aa3b2;--ok:#39d98a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:15px/1.65 -apple-system,"PingFang SC","Noto Sans CJK SC",sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:30px 20px 70px}
h1{font-size:26px;margin:0 0 6px}.lead{color:var(--dim);margin:0 0 18px}
.note{background:rgba(57,217,138,.08);border:1px solid rgba(57,217,138,.3);border-radius:10px;padding:12px 16px;margin:14px 0}
.sample{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;margin:16px 0}
.sample h2{font-size:17px;margin:0 0 10px;padding-left:9px;border-left:3px solid var(--ok)}
.grid3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:9px}
@media(max-width:760px){.grid3{grid-template-columns:1fr}}
figure{margin:0}figure img{display:block;width:100%;height:auto;border-radius:6px}
figcaption{color:var(--dim);font-size:12.5px;margin-top:5px;text-align:center}
table{width:100%;border-collapse:collapse;margin:9px 0 0;font-size:13px}
th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left}th{color:var(--dim)}
.ok{color:var(--ok)}code{background:#222833;border-radius:4px;padding:1px 5px;font-size:12.5px}
.foot{margin-top:36px;color:var(--dim);font-size:12.5px;border-top:1px solid var(--line);padding-top:12px}
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=8)
    ap.add_argument("--out", default=str(ROOT / "mock_scale" / "docs" / "快手补图_多样例.html"))
    args = ap.parse_args()

    gs = upstream_geom.load(KS_SRC)
    man = json.loads((KS_SRC / "manifest.json").read_text(encoding="utf-8"))
    roi_of = {}
    for user in man["users"]:
        for image in user.get("images", []):
            roi_of[image.get("rel")] = image.get("roi")

    samples = []
    used: dict[str, int] = {}
    seen_users = set()
    target_i = 0
    for rel in gs.items:
        user = rel.split("/")[0]
        if user in seen_users:
            continue
        roi = roi_of.get(rel)
        if not roi:
            continue
        for attempt in range(3):
            target = TARGETS[(target_i + attempt) % len(TARGETS)]
            one = run_one(KS_SRC, gs, man, rel, roi, target, used)
            if one:
                samples.append(one)
                seen_users.add(user)
                target_i += attempt + 1
                break
        if len(samples) >= args.count:
            break

    cards = []
    for i, s in enumerate(samples, 1):
        cards.append(f"""
<div class="sample">
<h2>#{i} {html.escape(s["user"])} → 用户名「{html.escape(s["target"])}」</h2>
<div class="grid3">
  <figure><img src="{s["before"]}" alt="before"><figcaption>真图底图</figcaption></figure>
  <figure><img src="{s["mid"]}" alt="mid"><figcaption>换用户名后</figcaption></figure>
  <figure><img src="{s["final"]}" alt="final"><figcaption>换正文后（{html.escape(s["text"])}）</figcaption></figure>
</div>
<table>
<tr><th>用户名↔冒号</th><th>冒号↔正文</th><th>卡片/画面改动</th></tr>
<tr><td class="ok">{s["join"][0]} → {s["join"][1]}</td>
    <td class="ok">{s["body"][0]} → {s["body"][1]}</td>
    <td class="ok">{s["card"]} 像素</td></tr>
</table>
</div>""")

    page = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>快手补图 · 多样例</title>
<style>{CSS}</style></head><body><div class="wrap">
<h1>快手补图 · 多样例（直播交付树）</h1>
<p class="lead">数据：<code>manifest.json + comments.jsonl + all_users_正面_3张以上</code>；
只换用户名 + 正文，不合成整行。字体 NotoSansCJK-Medium（快手不加粗）。</p>
<div class="note">每条都检查：用户名↔冒号、冒号↔正文两段距离不变；ROI 右沿之外（卡片/视频画面）
改动像素 = 0。徽章沿用底图（真实补图会按目标用户贴徽章或配无丸底图），不在本页对照范围。</div>
{''.join(cards)}
<div class="foot">本地文档：含真实昵称与截图，<b>不进 git、不对外发布</b>。
生成脚本 <code>mock_scale/eval/kuaishou_samples.py</code>。</div>
</div></body></html>"""
    out = Path(args.out)
    out.write_text(page, encoding="utf-8")
    print(f"written {out} ({out.stat().st_size/1024:.0f} KB) · {len(samples)} samples")
    for s in samples:
        print(s["user"], "→", s["target"], "join", s["join"], "body", s["body"], "card", s["card"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
