#!/usr/bin/env python3
"""Prototype: whole-row redraw for the residual supplement slots.

For each platform, borrow another user's real comment frame, erase the whole
comment row (name + colon + body) and redraw "target：<body>" at natural
relative positions, with the platform font, the target's measured name colour,
the row's own font size and the delivery green box.
"""
import argparse
import io
import json
import os
import random
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "mock_scale" / "rows"))
sys.path.insert(0, str(REPO / "mock_scale" / "core"))
import rows_mock as RM  # noqa: E402
from draw_text import load_font  # noqa: E402
from platform_style import font_profile_for  # noqa: E402

GREEN = (38, 229, 38)
PLATFORM_KEY = {"抖音": "douyin", "视频号": "generic", "快手": "kuaishou_app", "微博": "weibo"}
FONT_SIZE = {"douyin": 21, "generic": 20, "kuaishou_app": 20, "weibo": 26}
NAME_DEFAULT = {"douyin": (181, 224, 240), "generic": (151, 141, 136),
                "kuaishou_app": (238, 218, 196), "weibo": (191, 190, 190)}
# 每平台评论行最左文字列（药丸起点），用于和上下行左侧对齐
ROW_LEFT = {"douyin": 34, "generic": 30, "kuaishou_app": 30, "weibo": 33}
GREEN_BOX = {"douyin": (5, 589), "generic": (16, 484), "kuaishou_app": (16, 591), "weibo": (0, None)}


def rows_at(rows_idx, seg, t):
    return rows_idx.get(seg, {}).get(round(float(t), 3)) or \
        rows_idx.get(seg, {}).get(("r1", round(float(t), 1)), [])


UI_NOISE = ("立即订阅", "提醒我", "说点什么", "来自发现", "加入直播间", "点了赞")


def clean_text(t):
    """Corpus contents carry OCR artefacts: spaces left where emoji were, and
    floating-button labels merged into the row text."""
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    t = re.sub(r"(?<=[一-鿿])\s+(?=[一-鿿])", "", t)
    return t


def is_noise(t):
    return any(x in t for x in UI_NOISE)


def measure_color(rows_imgs, platform):
    cols = []
    for row, path in rows_imgs[:6]:
        box = row.get("box") or []
        colon = row.get("colon_box") or []
        if len(box) != 4:
            continue
        cx = colon[0] if colon and colon[0] > box[0] else box[2]
        if cx <= box[0]:
            continue
        try:
            a = np.array(Image.open(path).convert("RGB")).astype(int)
        except Exception:  # noqa: BLE001
            continue
        sub = a[box[1]:box[3], box[0]:cx].reshape(-1, 3)
        if not len(sub):
            continue
        lum = sub.mean(axis=1)
        m = lum >= np.percentile(lum, 92)
        if m.sum() >= 10:
            cols.append(np.median(sub[m], axis=0))
    if not cols:
        return NAME_DEFAULT[platform]
    return tuple(int(v) for v in np.median(np.array(cols), axis=0))


def measure_body_color(rows_imgs, platform):
    """正文颜色取该账号自己截图里正文的亮像素。正常是纯白；截图整体在淡出
    状态（如视频号 激情M）时正文只有 ~150，重画也按同样的亮度写，避免
    名字暗、正文亮的两截感。"""
    cols = []
    for row, path in rows_imgs[:6]:
        box = row.get("box") or []
        colon = row.get("colon_box") or []
        if len(box) != 4:
            continue
        cx = colon[2] if colon and colon[2] > box[0] else box[0]
        if cx >= box[2]:
            continue
        try:
            a = np.array(Image.open(path).convert("RGB")).astype(int)
        except Exception:  # noqa: BLE001
            continue
        sub = a[box[1]:box[3], cx:box[2]].reshape(-1, 3)
        if not len(sub):
            continue
        lum = sub.mean(axis=1)
        m = lum >= np.percentile(lum, 98)
        if m.sum() >= 8:
            cols.append(np.median(sub[m], axis=0))
    if not cols:
        return (255, 255, 255)
    return tuple(int(v) for v in np.median(np.array(cols), axis=0))


def frame_text_left(rows, row, platform):
    """同一帧里各评论行的最左文字列 ⇒ 重画行与上下行左侧对齐。
    抖音的无药丸行名字从固定名字列（x≈85）起、有药丸行药丸从 x≈34 起；OCR box
    起点比药丸左缘晚 5~6px，所以取「同帧最小起点」和平台药丸列的较小值。"""
    xs = [r["box"][0] for r in rows
          if r is not row and len(r.get("box") or []) == 4
          and r.get("colon_box") and (r.get("text") or "").strip()]
    if xs:
        return int(min(min(xs), ROW_LEFT[platform]))
    return ROW_LEFT[platform]


def wipe_green_box(im, keep_band):
    """底图是交付原图，本身带该账号的绿框；先抹掉，只保留重画后画的框。
    只处理被替换行上下 30px，避免误伤别行表情里的绿色。"""
    a = np.array(im).astype(int)
    gm = (a[:, :, 1] > 180) & (a[:, :, 0] < 120) & (a[:, :, 2] < 120)
    lo, hi = max(0, keep_band[0] - 30), min(im.height, keep_band[1] + 30)
    gm[:lo] = False
    gm[hi:] = False
    h = a.shape[0]
    for y in np.where(gm.any(axis=1))[0]:
        m = gm[y]
        src = None
        for dy in (3, 4, 2, 5, 6, 1):
            for yy in (y - dy, y + dy):
                if 0 <= yy < h and not gm[yy].any():
                    src = a[yy][m]
                    break
            if src is not None:
                break
        if src is None:
            vals = a[y][~m]
            if not len(vals):
                continue
            src = np.median(vals, axis=0)
        a[y][m] = src
    return Image.fromarray(a.astype(np.uint8))


def build_sprite(img, box):
    """把「等级标 + 完整用户名 + 冒号」从该账号自己的交付图里整段抠出来，
    按与源背景的差值做柔边 alpha，贴到新背景上不露矩形底。"""
    x0, y0, x1, y1 = box
    img = wipe_green_box(img, (y0, y1))
    reg = np.array(img.crop((x0, y0, x1, y1)).convert("RGB")).astype(int)
    lum = reg.mean(axis=2)
    bg = np.median(reg[lum <= np.percentile(lum, 30)], axis=0)
    diff = np.abs(reg - bg).max(axis=2)
    alpha = np.clip((diff - 8) / 26.0, 0, 1)
    rgba = np.dstack([reg, (alpha * 255).astype(np.uint8)])
    return Image.fromarray(rgba.astype(np.uint8), "RGBA")


def erase_row_soft(im, bounds):
    """整行擦除：文字、药丸、表情全部去掉。
    底色是半透明气泡（视频透出、各处深浅不一），用单一填充色会在原文字处留下
    字形残影；改为把前景像素换成邻域中值估计的本地底色。"""
    left, top, right, bot = bounds
    left, right = max(0, left), min(im.width - 1, right)
    top, bot = max(0, top), min(im.height - 1, bot)
    if left + 3 >= right or top + 3 >= bot:
        return im
    a = np.array(im)
    y0, y1, x0, x1 = top + 2, bot - 1, left + 2, right - 1
    reg = a[y0:y1, x0:x1].astype(int)
    dark = reg[reg.max(axis=2) < 80]
    fill = np.array(np.median(dark if len(dark) > 50 else reg.reshape(-1, 3), axis=0), dtype=int)
    mask = np.abs(reg - fill).max(axis=2) > 18
    m = mask.copy()
    for _ in range(2):  # 膨胀 2px，盖住抗锯齿边缘
        mm = m.copy()
        mm[1:, :] |= m[:-1, :]
        mm[:-1, :] |= m[1:, :]
        mm[:, 1:] |= m[:, :-1]
        mm[:, :-1] |= m[:, 1:]
        m = mm
    base = reg.copy()
    base[m] = fill
    bg = np.array(Image.fromarray(base.astype(np.uint8)).filter(
        ImageFilter.MedianFilter(size=9))).astype(int)
    out = reg.copy()
    out[m] = bg[m]
    a[y0:y1, x0:x1] = out.astype(np.uint8)
    return Image.fromarray(a)


def render(frame_path, rows, row, name, color, platform, bodies, rng, font_size, sprite=None,
           usage=None, body_color=(255, 255, 255)):
    im = Image.open(frame_path).convert("RGB")
    box = row.get("box") or []
    if len(box) != 4:
        return None
    im = wipe_green_box(im, (box[1], box[3]))
    left, top, right, bot = RM.bubble_bounds(im, box)
    im = erase_row_soft(im, (left, top, right, bot))
    d = ImageDraw.Draw(im)
    f = load_font(font_size, font_profile_for(platform).weight)
    cy = (box[1] + box[3]) // 2
    start_x = max(frame_text_left(rows, row, platform), left + 2)
    if sprite is not None:
        im.paste(sprite, (start_x, cy - sprite.height // 2), sprite)
        body_x = start_x + sprite.width + 8
    else:
        name_w = RM.text_w(name, f)
        colon_w = RM.text_w("：", f)
        d.text((start_x, cy), name, font=f, fill=color, anchor="lm")
        # 冒号跟名字同色（平台把「昵称：」作为一个着色段），正文白色
        d.text((start_x + name_w, cy), "：", font=f, fill=color, anchor="lm")
        body_x = start_x + name_w + colon_w + 4
    d = ImageDraw.Draw(im)
    end = min(right - 6, im.width - 8)
    avail = end - body_x
    if avail < 60:
        return None
    seen = set()
    for r in rows:
        t = clean_text(r.get("text") or "")
        if "：" in t:
            seen.add(t.split("：", 1)[1].strip())
        elif ":" in t:
            seen.add(t.split(":", 1)[1].strip())
    cands = [b for b in bodies
             if b.strip() not in seen
             and not any(b in ft or ft in b for ft in seen if len(ft) >= 2)
             and (usage is None or usage.get(b, 0) < 2)]
    fits = [(RM.text_w(t, f), t) for t in cands if RM.text_w(t, f) <= avail]
    if not fits:
        fits = [(RM.text_w(t, f), t) for t in bodies if RM.text_w(t, f) <= avail]
    if not fits:
        return None
    roomy = [t for w, t in fits if w >= avail * 0.35] or [max(fits)[1]]
    body = rng.choice(roomy)
    if usage is not None:
        usage[body] += 1
    d.text((body_x, cy), body, font=f, fill=body_color, anchor="lm")
    gx1, gx2 = GREEN_BOX[platform]
    gx2 = im.width - 1 if gx2 is None else min(gx2, im.width - 1)
    # 微博交付框就是行 ROI：贴住原行文字框，不跟气泡走（右侧浮层会撑坏气泡检测）
    gy0, gy1 = (box[1], box[3]) if platform == "weibo" else (top, bot)
    d.rectangle([gx1, gy0, gx2, gy1], outline=GREEN, width=2)
    out = io.BytesIO()
    im.save(out, format="JPEG", quality=92, optimize=True)
    return out.getvalue(), {"left": left, "top": top, "right": right, "bot": bot,
                            "body": body, "font": font_size, "name_color": list(color)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--platform", required=True, choices=list(PLATFORM_KEY.values()))
    ap.add_argument("--root", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--count", type=int, default=3)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--font-size", type=int, default=0)
    ap.add_argument("--bodies", default=str(REPO / "mock_scale/mock/data/bodies_llm_live.jsonl"),
                    help="LLM 生成的正文句子库（JSONL，每行 text 字段）")
    ap.add_argument("--color", default="", help="名字色 r,g,b；缺省时测该账号自己的截图（无截图走平台默认）")
    ap.add_argument("--sprite-image", default="", help="账号真图（manifest 里没有该账号时用）")
    ap.add_argument("--sprite-box", default="", help="sprite 裁切框 x0,y0,x1,y1（配合 --sprite-image）")
    args = ap.parse_args()
    root = Path(args.root)
    plat = args.platform
    font_size = args.font_size or FONT_SIZE[plat]
    rng = random.Random(args.seed)
    # 正文只用 LLM 生成的句子库
    bodies, seen_txt = [], set()
    for l in open(args.bodies, encoding="utf-8"):
        if not l.strip():
            continue
        t = clean_text(json.loads(l).get("text", ""))
        if 2 <= len(t) <= 40 and t not in seen_txt and not is_noise(t) \
                and "：" not in t and ":" not in t:
            seen_txt.add(t)
            bodies.append(t)
    doc = RM.load_manifest(root)
    segs = [s["name"] for s in doc.get("segments") or []]
    rows_idx = {s: RM.load_rows(root.parent / s) for s in segs}

    # target colour from own images
    own = [u for u in doc.get("users") or [] if str(u.get("username")) == args.target]
    own_rows = []
    for u in own:
        for im in u.get("images") or []:
            rs = rows_at(rows_idx, im.get("seg"), im["t"])
            r = RM.owner_row(rs, im.get("roi")) if rs else None
            if r:
                own_rows.append((r, root / im["rel"]))
    color = measure_color(own_rows, plat)
    if args.color:
        color = tuple(int(v) for v in args.color.split(","))

    # 「等级标 + 完整用户名 + 冒号」整段从该账号自己的真图抠出
    sprite = None
    if own_rows:
        r0, p0 = own_rows[0]
        b0 = r0.get("box") or []
        c0 = r0.get("colon_box") or []
        if len(b0) == 4:
            bl = r0.get("badge_left") or 0
            x0 = bl if (b0[0] - bl) > 20 else b0[0]
            x1 = c0[2] if c0 and c0[0] > b0[0] else b0[2]
            sprite = build_sprite(Image.open(p0), (x0, b0[1], x1, b0[3]))
            print("sprite from", p0.name, (x0, b0[1], x1, b0[3]), sprite.size, file=sys.stderr)
    elif args.sprite_image and args.sprite_box:
        x0, y0, x1, y1 = (int(v) for v in args.sprite_box.split(","))
        sprite = build_sprite(Image.open(args.sprite_image), (x0, y0, x1, y1))
        print("sprite from", args.sprite_image, (x0, y0, x1, y1), sprite.size, file=sys.stderr)

    from collections import Counter
    usage = Counter()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for u in doc.get("users") or []:
        if str(u.get("username")) == args.target:
            continue
        for im in u.get("images") or []:
            if im.get("label") != "正面":
                continue
            rs = rows_at(rows_idx, im.get("seg"), im["t"])
            if not rs:
                continue
            row = RM.owner_row(rs, im.get("roi"))
            if not row or not RM.is_single_line(row, rs) or not RM.gap_ok(row, rs):
                continue
            res = render(root / im["rel"], rs, row, args.target, color, plat, bodies, rng,
                         font_size, sprite=sprite, usage=usage)
            if not res:
                continue
            data, meta = res
            idx = len(made) + 1
            p = out / f"{plat}_{idx:02d}.jpg"
            p.write_bytes(data)
            made.append({"file": str(p), "base_user": u.get("dir"), "base_image": im.get("rel"),
                         "row": row.get("text"), **meta})
            if len(made) >= args.count:
                break
        if len(made) >= args.count:
            break
    print(json.dumps({"platform": plat, "target": args.target, "color": color,
                      "font": font_size, "made": len(made), "items": made},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
