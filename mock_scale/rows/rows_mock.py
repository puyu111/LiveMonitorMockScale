"""rows.jsonl 行级直出 mock（试点实现）。

画布 = 交付语料里的原始画面（流水线从直播视频抽的帧），先擦掉导出器画的绿色
标注框（像素级填补），再按 rows.jsonl 的行几何把一条评论整条重绘：

  擦气泡内墨迹（保留气泡底/描边/表情）
  → 写目标用户名（有徽章贴自己的徽章，无徽章贴左）
  → 按可用宽度选正文
  → 画交付图同款绿框

只读源语料；输出写到 --out。
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mock_scale" / "core"))
from draw_text import load_font  # noqa: E402
from platform_style import font_profile_for  # noqa: E402

DEFAULT_NAME_COLOR = (170, 221, 238)
GREEN = (38, 229, 38)


# ---------------------------------------------------------------- corpus/rows
def load_manifest(source: Path) -> dict:
    return json.loads((source / "manifest.json").read_text(encoding="utf-8"))


def load_rows(seg_dir: Path) -> dict[float, list[dict]]:
    idx: dict[float, list[dict]] = defaultdict(list)
    p = seg_dir / "rows.jsonl"
    if not p.exists():
        return idx
    for line in p.open(encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if r.get("panel") == "comments":
            t = float(r["t"])
            idx[round(t, 3)].append(r)
            idx[("r1", round(t, 1))].append(r)   # 直播帧文件名只有 1 位小数
    return idx


def display_name(dirname: str) -> str:
    return dirname.rsplit("-", 1)[0]


def owner_row(rows: list[dict], roi) -> dict | None:
    """manifest 的 roi 是发布者自己那条评论的行带；取纵向重叠最大的行。"""
    if not roi or len(roi) != 4:
        return None
    y1, y2 = roi[1], roi[3]
    best = (0, None)
    for r in rows:
        b = r.get("box") or []
        if len(b) != 4:
            continue
        ov = max(0, min(b[3], y2) - max(b[1], y1))
        if ov > best[0]:
            best = (ov, r)
    return best[1] if best[0] >= 8 else None


# ---------------------------------------------------------------- canvas/green
def green_mask(a: np.ndarray) -> np.ndarray:
    a = a.astype(np.int16)  # uint8 的 R+60 会溢出，必须先升位宽
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    return (G > 150) & (G > R + 60) & (G > B + 60)


def green_fringe_mask(a: np.ndarray) -> np.ndarray:
    """绿色框线的抗锯齿边缘（G≈120），只用于框几何内。"""
    a = a.astype(np.int16)
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    return (G > 90) & (G > R + 25) & (G > B + 25)


def remove_green_box(frame: Image.Image, roi) -> Image.Image:
    """擦掉导出器画在发布者评论外的绿色矩形框。

    框是贴边矩形（竖边在 x≈0–8 / x≈582–589），先用竖边在评论行附近定位
    框的真实上下沿（上下留白随行高变化，roi±10 不够），再整条擦掉。
    """
    a = np.array(frame)
    h, w = a.shape[:2]
    g = green_mask(a)
    if not g.any():
        return frame
    if roi and len(roi) == 4:
        win_top, win_bot = max(0, roi[1] - 80), min(h, roi[3] + 80)
    else:
        win_top, win_bot = 0, h
    edge = np.zeros_like(g)
    edge[win_top:win_bot, :10] = True
    edge[win_top:win_bot, w - 10:] = True
    # 框的上下横边是整行宽（~584px）；按“宽行”取上下沿，单个绿色噪点不会带偏
    row_counts = g[win_top:win_bot].sum(axis=1)
    cand = np.where(row_counts >= 300)[0]
    if len(cand):
        top, bot = win_top + int(cand.min()), win_top + int(cand.max())
    else:
        ys, xs = np.where(g & edge)
        if len(ys):
            top, bot = int(ys.min()), int(ys.max())
        elif roi and len(roi) == 4:
            top, bot = max(0, roi[1] - 6), min(h - 1, roi[3] + 6)
        else:
            return frame
    m = np.zeros_like(g)
    m[max(0, top - 2):min(h, top + 5), :] = True     # 上横边
    m[max(0, bot - 4):min(h, bot + 3), :] = True     # 下横边
    m[max(0, top - 2):min(h, bot + 3), :12] = True   # 左竖边
    m[max(0, top - 2):min(h, bot + 3), w - 12:] = True  # 右竖边
    gb = green_fringe_mask(a)
    m &= gb
    if not m.any():
        return frame
    src = a.copy()
    remaining = m.copy()
    for dy, dx in [(0, -4), (0, 4), (-4, 0), (4, 0), (0, -6), (0, 6), (-6, 0), (6, 0),
                   (0, -9), (0, 9), (-9, 0), (9, 0)]:
        ys, xs = np.where(remaining)
        if len(ys) == 0:
            break
        ys2, xs2 = ys + dy, xs + dx
        ok = (ys2 >= 0) & (ys2 < h) & (xs2 >= 0) & (xs2 < w)
        ys, xs, ys2, xs2 = ys[ok], xs[ok], ys2[ok], xs2[ok]
        # 不从任何绿像素取样（避免把促销卡里的绿色图片搬进框线缺口）
        good = ~gb[ys2, xs2]
        a[ys[good], xs[good]] = src[ys2[good], xs2[good]]
        remaining[ys[good], xs[good]] = False
    ys, xs = np.where(remaining)
    for y, x in zip(ys, xs):
        a[y, x] = np.array([26, 26, 34], dtype=np.uint8)
    return Image.fromarray(a)


# ---------------------------------------------------------------- colors/badge
def measure_name_color(owner_rows: list[dict], images: list[Path]):
    cols = []
    for r, p in owner_rows:
        box = r.get("box") or [0, 0, 0, 0]
        colon = r.get("colon_box") or [0, 0, 0, 0]
        x1, y1, x2, y2 = box
        cx = colon[0] if colon and colon[0] > x1 else x2
        if cx <= x1:
            continue
        sub = np.array(Image.open(p).convert("RGB")).astype(int)[y1:y2, x1:cx].reshape(-1, 3)
        R, G, B = sub[:, 0], sub[:, 1], sub[:, 2]
        # 名字是亮青色（G≈205–225）；等级徽章的数字/菱形是饱和蓝紫（G≈95–115），
        # 白色正文/符号 R 接近 255 —— 都要排除。
        m = (G > 185) & (B > 195) & (R < 215) & (B > R + 20)
        if m.sum() >= 15:
            cols.append(np.median(sub[m], axis=0))
    if not cols:
        return DEFAULT_NAME_COLOR
    return tuple(int(v) for v in np.median(np.array(cols), axis=0))


def crop_badge(owner_rows: list[dict]):
    """裁发布者自己的完整等级药丸（左沿固定在 x≈33，badge_box 只圈数字）。"""
    for r, p in owner_rows:
        bb = r.get("badge_box")
        if not bb:
            continue
        x1, y1, x2, y2 = bb
        # OCR 有时把相邻两行/多个徽章并进一个 box（实测高 60px、宽 200px），
        # 只接受单行药丸的尺寸，否则换下一张自己的图。
        if not (12 <= y2 - y1 <= 22 and 6 <= x2 - x1 <= 60):
            continue
        left = 33
        if x2 <= left + 6:
            continue
        im = Image.open(p).convert("RGB")
        crop = im.crop((left, max(0, y1 - 3), min(im.width, x2 + 2), min(im.height, y2 + 3)))
        return crop
    return None


# ---------------------------------------------------------------- bubble/text
def bubble_bounds(frame: Image.Image, box) -> tuple[int, int, int, int]:
    a = np.array(frame.convert("L"), dtype=int)
    x1, y1, x2, y2 = box
    cx = (x1 + x2) // 2
    left = right = None
    for yy in range(max(0, y1 - 8), y1 - 1):
        if a[yy, cx] < 80:
            l = cx
            while l > 0 and a[yy, l - 1] < 80:
                l -= 1
            r = cx
            while r < 589 and a[yy, r + 1] < 80:
                r += 1
            left = l if left is None else min(left, l)
            right = r if right is None else max(right, r)
    if left is None:
        left, right = max(0, x1 - 10), min(589, x2 + 20)
    return left, max(0, y1 - 6), right, min(frame.height - 1, y2 + 6)


def erase_ink(frame: Image.Image, bounds, keep_boxes=()):
    left, top, right, bot = bounds
    left, right = max(0, left), min(frame.width - 1, right)
    top, bot = max(0, top), min(frame.height - 1, bot)
    if left + 3 >= right or top + 3 >= bot:
        return frame
    a = np.array(frame)
    reg = a[top + 2:bot - 1, left + 2:right - 1].astype(int)
    if reg.size == 0:
        return frame
    dark = reg[reg.max(axis=2) < 80]
    fill = tuple(int(v) for v in np.median(dark if len(dark) > 50 else reg.reshape(-1, 3), axis=0))
    mask = np.abs(reg - np.array(fill)).max(axis=2) > 18
    for (kx1, ky1, kx2, ky2) in keep_boxes:
        x0 = max(0, kx1 - (left + 2)); x1 = max(0, kx2 - (left + 2))
        mask[:, x0:x1] = False
    reg[mask] = fill
    a[top + 2:bot - 1, left + 2:right - 1] = reg.astype(np.uint8)
    return Image.fromarray(a)


def text_w(text: str, font) -> int:
    b = ImageDraw.Draw(Image.new("RGB", (8, 8))).textbbox((0, 0), text, font=font)
    return b[2] - b[0]


def choose_body(texts: list[str], avail: int, font, rng=None) -> str | None:
    cands = [(text_w(t, font), t) for t in texts if text_w(t, font) <= avail]
    if not cands:
        return None
    band = [t for w, t in cands if w >= avail * 0.8]
    if not band:
        band = [t for w, t in cands if w >= avail * 0.7]
    if band:
        return (rng or random).choice(band)
    return max(cands)[1]


def is_single_line(row: dict, t_index: list[dict]) -> bool:
    """同一帧里紧挨着的、没有冒号的短行视为续行 ⇒ 多行评论先跳过。"""
    if "：" not in (row.get("text") or ""):
        return False
    box = row.get("box") or [0, 0, 0, 0]
    for other in t_index:
        if other is row:
            continue
        ob = other.get("box") or [0, 0, 0, 0]
        if box[3] - 1 <= ob[1] <= box[3] + 26 and not other.get("colon_box") \
                and (other.get("text") or "").strip():
            return False
    return True


def gap_ok(row: dict, t_index: list[dict]) -> bool:
    """评论气泡单行时下一行间距稳定在 8~32px；更远说明 OCR 漏掉了续行，
    只擦本行会在下面留下半句 ⇒ 跳过。没有下一行的最后一行也不选。"""
    box = row.get("box") or [0, 0, 0, 0]
    nxt = [(o.get("box") or [0, 0, 0, 0])[1] for o in t_index
           if o is not row and (o.get("box") or [0, 0, 0, 0])[1] > box[3]]
    if not nxt:
        return False
    return 8 <= min(nxt) - box[3] <= 32


def row_name(row: dict) -> str:
    return (row.get("text") or "").split("：", 1)[0].strip()


def same_name(row: dict, name: str) -> bool:
    """用户名可能就是数字开头（如 11爱）；只有“纯数字前缀 + 用户名”才算等级前缀。"""
    raw = row_name(row)
    return raw == name or raw.lstrip("0123456789") == name


# ---------------------------------------------------------------- render
def render(canvas: Image.Image, row: dict, target: dict, bodies: list[str],
           green: bool = True, rng=None):
    box = row.get("box") or []
    if len(box) != 4:
        return None
    f = load_font(21, font_profile_for("douyin").weight)
    name = target["name"]
    left, top, right, bot = bubble_bounds(canvas, box)
    if right - left < 60 or bot - top < 10:
        return None
    emojis = [e.get("box") for e in (row.get("emojis") or []) if e.get("box")]
    keep = [tuple(e) for e in emojis]
    im = erase_ink(canvas, (left, top, right, bot), keep_boxes=keep)
    d = ImageDraw.Draw(im)
    cy = (box[1] + box[3]) // 2
    badge = target["badge"]
    if badge is not None:
        bx = 33
        im.paste(badge, (bx, cy - badge.height // 2),
                 _rounded_mask(badge.size, badge.height // 2))
        start_x = bx + badge.width + 4
    else:
        start_x = 39
    name_w = text_w(name, f)
    colon_w = text_w("：", f)
    end = min(right - 6, (min(e[0] for e in keep) - 4) if keep else right - 6)
    avail = end - (start_x + name_w + colon_w)
    if avail < 60:
        return None
    body = choose_body(bodies, avail, f, rng)
    if body is None:
        return None
    body_w = text_w(body, f)
    if body_w < avail * 0.7:
        return None
    d.text((start_x, cy), name, font=f, fill=target["color"], anchor="lm")
    d.text((start_x + name_w, cy), "：", font=f, fill=(255, 255, 255), anchor="lm")
    d.text((start_x + name_w + colon_w, cy), body, font=f, fill=(255, 255, 255), anchor="lm")
    if green:
        d.rectangle([6, top, 589, bot], outline=GREEN, width=2)
    return im, {"left": left, "top": top, "right": right, "bot": bot,
                "avail": avail, "body_w": body_w, "body": body}


def _rounded_mask(size, radius):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=radius, fill=255)
    return m


# ---------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=None, help="交付语料根（含 manifest.json）")
    ap.add_argument("--frames", default=None,
                    help="直播跑全量帧根（含 seg*/frames/*_roi.jpg 与 seg*/rows.jsonl）")
    ap.add_argument("--out", required=True)
    ap.add_argument("--targets", required=True, help="JSON: {用户目录: 要补的假图数}")
    ap.add_argument("--bodies", default=None)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--passes", type=int, default=1,
                    help="画面最多扫几遍（每遍每画面最多出 1 张）；2 遍≈每画面 2 张")
    ap.add_argument("--no-green", action="store_true")
    args = ap.parse_args()

    if not args.source and not args.frames:
        raise SystemExit("--source 与 --frames 至少给一个")
    source = Path(args.source) if args.source else None
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    bodies_path = Path(args.bodies) if args.bodies else (
        Path(__file__).resolve().parents[2] / "mock_scale" / "mock" / "data" / "bodies.jsonl")
    bodies = [json.loads(l)["text"] for l in bodies_path.open(encoding="utf-8") if l.strip()]
    targets = {k: int(v) for k, v in json.loads(Path(args.targets).read_text(encoding="utf-8")).items()}

    frames_mode = bool(args.frames)
    images = []
    if frames_mode:
        froot = Path(args.frames)
        for f in sorted(froot.glob("seg*/frames/*.jpg")):
            images.append({
                "dir": None, "rel": str(f), "t": float(f.stem.replace("_roi", "")),
                "seg": f.parent.parent.name, "roi": None, "content": "", "path": f,
            })
        segs = sorted({i["seg"] for i in images})
        rows_idx = {s: load_rows(froot / s) for s in segs}
    else:
        manifest = load_manifest(source)
        for u in manifest.get("users", []):
            for im in u.get("images", []):
                images.append({
                    "dir": u["dir"], "rel": im["rel"], "t": float(im["t"]),
                    "seg": im.get("seg"), "roi": im.get("roi"), "content": im.get("content") or "",
                    "path": source / im["rel"],
                })
        segs = sorted({i["seg"] for i in images if i["seg"]})
        rows_idx = {s: load_rows(source.parent / s) for s in segs}

    def rows_at(im):
        idx = rows_idx.get(im["seg"], {})
        return idx.get(round(im["t"], 3)) or idx.get(("r1", round(im["t"], 1)), [])

    # 目标用户资料：名字、名字色、徽章（从自己图上量）
    tinfo = {}
    if frames_mode:
        # 全量帧模式没有交付目录：扫所有帧里出现的本人评论，取名字色与徽章
        fpath = {(i["seg"], round(i["t"], 1)): i["path"] for i in images}
        name2dirs: dict[str, list[str]] = defaultdict(list)
        for d in targets:
            name2dirs[display_name(d)].append(d)
        recs: dict[str, list] = {d: [] for d in targets}
        for s, idx in rows_idx.items():
            for k, rs in idx.items():
                if not isinstance(k, tuple):
                    continue
                frame_path = fpath.get((s, k[1]))
                if frame_path is None:
                    continue
                for r in rs:
                    for d in name2dirs.get(row_name(r), ()):
                        if len(recs[d]) < 6:
                            recs[d].append((r, frame_path))
        for d, need in targets.items():
            rows_d = recs[d]
            color = measure_name_color(rows_d, [p for _, p in rows_d])
            badge = crop_badge(rows_d)
            tinfo[d] = {"name": display_name(d), "color": color, "badge": badge,
                        "has_badge": badge is not None, "need": need, "todo": need, "done": 0}
    else:
        for d, need in targets.items():
            name = display_name(d)
            own = [i for i in images if display_name(i["dir"]) == name]
            owner_rows = []
            for i in own:
                r = owner_row(rows_at(i), i["roi"])
                if r is not None:
                    owner_rows.append((r, i["path"]))
            color = measure_name_color(owner_rows, [p for _, p in owner_rows])
            badge = crop_badge(owner_rows)
            tinfo[d] = {"name": name, "color": color, "badge": badge,
                        "has_badge": badge is not None, "need": need, "todo": need, "done": 0}

    # 画布：每个 (seg, t) 一组；发布者自己的图优先（同 t 可能是同一帧）
    canvases: dict[tuple, list[dict]] = defaultdict(list)
    for i in images:
        canvases[(i["seg"], round(i["t"], 3))].append(i)
    items = list(canvases.values())
    rng = random.Random(args.seed)
    rng.shuffle(items)

    report = []
    produced = 0
    used_tc: set[tuple] = set()               # (目标, 画面) 不重复
    used_rows: dict[tuple, set] = defaultdict(set)   # 同一画面不重复用同一行
    for pass_i in range(max(1, args.passes)):
        if all(t["todo"] <= 0 for t in tinfo.values()):
            break
        for ci, group in enumerate(items):
            if all(t["todo"] <= 0 for t in tinfo.values()):
                break
            if args.limit and produced >= args.limit:
                break
            base = group[0]
            rows = rows_at(base)
            if not rows:
                continue
            ckey = (base["seg"], round(base["t"], 3))
            canvas = Image.open(base["path"]).convert("RGB")
            if not frames_mode:
                canvas = remove_green_box(canvas, base["roi"])
            if frames_mode:
                own, owner_name = None, None
            else:
                own = owner_row(rows, base["roi"])
                owner_name = display_name(base["dir"])
            chosen = False
            # 发布者自己的画面优先给它本人（这张图只有它能安全改自己那条），
            # 其余名额再按缺口从大到小分给不在画面里的目标。
            owner_dir = None
            if not frames_mode:
                owner_dir = next((d for d in tinfo if tinfo[d]["name"] == owner_name), None)
            order = sorted(tinfo, key=lambda x: (0 if x == owner_dir else 1,
                                                -tinfo[x]["todo"], x))
            for d in order:
                info = tinfo[d]
                if info["todo"] <= 0 or (d, ckey) in used_tc:
                    continue
                hits = [r for r in rows if same_name(r, info["name"])]
                if hits:
                    # 目标已在这张画面里：只能改它自己那条（且只有一条），
                    # 否则同一画面会出现“真评论 + mock 评论”，徽章还对不上。
                    if frames_mode:
                        if len(hits) != 1:
                            continue
                    elif not (owner_name == info["name"] and len(hits) == 1 and hits[0] is own):
                        continue
                    row_pool = hits
                else:
                    row_pool = rows
                picks = []
                for r in row_pool:
                    if not is_single_line(r, rows) or not gap_ok(r, rows):
                        continue
                    box = r.get("box") or []
                    if len(box) != 4 or not (646 <= box[1] and box[3] <= 1194):
                        continue
                    if bool(r.get("badge_box")) != info["has_badge"]:
                        continue
                    if tuple(box) in used_rows[ckey]:
                        continue
                    picks.append(r)
                if not picks:
                    continue
                picks.sort(key=lambda r: -((r.get("box") or [0, 0, 0, 0])[2] - (r.get("box") or [0, 0, 0, 0])[0]))
                for r in picks:
                    res = render(canvas, r, info, bodies, green=not args.no_green, rng=rng)
                    if res is None:
                        continue
                    img, meta = res
                    info["done"] += 1
                    info["todo"] -= 1
                    produced += 1
                    chosen = True
                    used_tc.add((d, ckey))
                    used_rows[ckey].add(tuple(r.get("box") or []))
                    rel = f"{d}/rows_{info['done']}.png"
                    (out / rel).parent.mkdir(parents=True, exist_ok=True)
                    img.save(out / rel)
                    report.append({
                        "canvas": f"{base['seg']}:{round(base['t'], 3)}", "target": d,
                        "row_text": (r.get("text") or "")[:40], "row_box": r.get("box"),
                        "fill": round(meta["body_w"] / meta["avail"], 3),
                        "avail": meta["avail"], "body": meta["body"],
                        "out": rel,
                    })
                    break
                if chosen:
                    break
            if ci % 20 == 0:
                print(f"[p{pass_i} {ci}/{len(items)}] produced={produced} "
                      f"{ {k: (v['done'], v['need']) for k, v in tinfo.items()} }", flush=True)

    summary = {d: {"need": v["need"], "done": v["done"]} for d, v in tinfo.items()}
    (out / "report.json").write_text(json.dumps({"summary": summary, "items": report},
                                                ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
