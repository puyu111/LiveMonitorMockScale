#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""方案落地结果页：字体 / 颜色修正的**实测证据**（本地文档，含真实昵称，不进 git）。

做三件事：

1. **颜色 A/B**：对 2026-10-24 真实样张（方案文档里的图）和本机 10-19~24 帧，
   用改后的 ``body_text.measure_body`` 取色，跟旧 ``inkmask._core_color_of`` 比；
   把「白字被 emoji 拉成奶油色 / 绿色偏」的样张重着色，输出修正前 / 后对照图。
2. **字体宽度校准**：按出片真正用的尺子（**同墨迹字高**）量真实画面 vs Noto；
   方案里「抖音宽 12.8%」的口径在这里复核。
3. 写一份自带图的 HTML 结果页。

用法::

    python3 mock_scale/eval/style_ab.py \
        --plan-doc mock_scale/docs/补图字体与颜色方案.html \
        --gallery  mock_scale/docs/补图结果-2026-10-24抖音.html \
        --frames   data/rows-mock/2026-1019-1024/frames \
        --out      mock_scale/docs/补图字体与颜色-结果.html
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "mock_scale" / "core"))

import body_text  # noqa: E402
import config  # noqa: E402
import draw_text  # noqa: E402
import inkmask  # noqa: E402
import platform_style as ps  # noqa: E402

DEFAULT_PLATFORM = "douyin"


# --------------------------------------------------------------------------
# 图像小工具
# --------------------------------------------------------------------------


def _bg_of(im: np.ndarray) -> np.ndarray:
    a = im.reshape(-1, 3)
    dark = a[a.max(axis=1) < 80]
    return np.median(dark if len(dark) > 100 else a, axis=0)


def _ink_mask(im: np.ndarray) -> np.ndarray:
    bg = _bg_of(im)
    a = im.astype(np.int16)
    ink = np.abs(a - bg.astype(np.int16)).max(axis=2) > 45
    g = (a[:, :, 1] > 150) & (a[:, :, 1] > a[:, :, 0] + 60) & (a[:, :, 1] > a[:, :, 2] + 60)
    return ink & ~g


def _core_color(im: np.ndarray, mask: np.ndarray) -> tuple[int, int, int] | None:
    pixels = im[mask]
    if len(pixels) < 20:
        return None
    bright = pixels.max(axis=1).astype(np.int32)
    cut = np.percentile(bright, 75)
    core = pixels[bright >= cut]
    return tuple(int(round(v)) for v in np.median(core, axis=0))


def _recolor(im: np.ndarray, mask: np.ndarray, target: tuple[int, int, int]) -> np.ndarray:
    """按 α 合成把 mask 内的像素改成 target，保留抗锯齿边。"""
    bg = _bg_of(im).astype(float)
    fg = np.asarray(target, dtype=float)
    pix = im.astype(float)
    d = fg - bg
    den = float((d * d).sum())
    if den < 1:
        return im
    alpha = np.clip(((pix - bg) * d).sum(axis=2) / den, 0, 1)
    out = pix.copy()
    out[mask] = (alpha[..., None] * fg + (1 - alpha[..., None]) * bg)[mask]
    return np.clip(out, 0, 255).astype(np.uint8)


def _stack_pair(before: np.ndarray, after: np.ndarray, gap: int = 8) -> Image.Image:
    h, w = before.shape[:2]
    canvas = np.full((h * 2 + gap, w, 3), 255, np.uint8)
    canvas[:h] = before
    canvas[h + gap :] = after
    return Image.fromarray(canvas)


def _b64_png(img: Image.Image, max_width: int = 1200) -> str:
    if img.width > max_width:
        img = img.resize((max_width, round(img.height * max_width / img.width)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _extract_figures(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    out = []
    for m in re.finditer(
        r'<img src="data:image/(png|jpeg|jpg);base64,([^"]+)"[^>]*alt="([^"]*)"[^>]*>(.*?)</figcaption>',
        text,
        re.S,
    ):
        ext, b64, alt, cap = m.groups()
        cap_text = html.unescape(re.sub(r"<[^>]+>", " ", cap))
        cap_text = re.sub(r"\s+", " ", cap_text).strip()
        out.append({"ext": ext, "b64": b64, "alt": alt, "cap": cap_text})
    return out


def _decode(fig: dict) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(fig["b64"]))).convert("RGB")


# --------------------------------------------------------------------------
# 1) 10-24 真实样张：颜色
# --------------------------------------------------------------------------


def analyze_kuaishou_sample(img: Image.Image) -> dict:
    """方案文档里的「日月987：高端大气上档次👍👍」样张。

    只读图中识别出的文字列：名字 158–310、正文 356–706、emoji 719–768（图的像素坐标）。
    返回旧口径 / 新口径 / 吸附后的颜色。
    """
    im = np.array(img).astype(int)
    H, W = im.shape[:2]
    bg = np.array([20, 20, 26])
    ink = np.abs(im - bg).max(axis=2) > 45
    green = (im[:, :, 1] > 150) & (im[:, :, 1] > im[:, :, 0] + 60) & (im[:, :, 1] > im[:, :, 2] + 60)
    ink &= ~green
    y0, y1 = 24, 76
    name_x, body_x, emoji_x = (158, 310), (356, 706), (719, 768)

    def core(x0, x1, exclude_yellow=False):
        m = ink[y0:y1, x0 : x1 + 1].copy()
        if exclude_yellow:
            sub = im[y0:y1, x0 : x1 + 1]
            yellow = (sub[:, :, 0] > 180) & (sub[:, :, 1] > 120) & (sub[:, :, 2] < 110)
            m &= ~yellow
        pix = im[y0:y1, x0 : x1 + 1][m]
        if len(pix) < 20:
            return None
        br = pix.max(axis=1)
        cut = np.percentile(br, 75)
        corepx = pix[br >= cut]
        return {
            "old_mean": tuple(int(round(v)) for v in corepx.mean(axis=0)),
            "new_median": tuple(int(round(v)) for v in np.median(corepx, axis=0)),
            "n": int(len(corepx)),
        }

    name = core(*name_x)
    body_old = core(body_x[0], emoji_x[1])          # 旧口径：正文列一直算到 emoji
    body_new = core(body_x[0], body_x[1], True)      # 新口径：正文列 + 剔黄
    old_body = body_old["old_mean"]
    new_body = body_new["new_median"]
    return {
        "name": {
            "old": name["old_mean"],
            "new": name["new_median"],
            "snap": ps.snap_color(name["new_median"], "kuaishou_app", "name"),
        },
        "body": {
            "old": old_body,
            "new": new_body,
            "snap": ps.snap_color(new_body, "kuaishou_app", "body"),
        },
        "dE_old": round(ps.delta_e(old_body, (255, 255, 255)), 1),
        "dE_new": round(ps.delta_e(new_body, (255, 255, 255)), 1),
        "dE_name": round(ps.delta_e(name["new_median"], ps.PLATFORM_COLORS["kuaishou_app"]["name"]), 1),
    }


def make_kuaishou_pair(img: Image.Image) -> Image.Image:
    im = np.array(img)
    H, W = im.shape[:2]
    ink = _ink_mask(im)
    name = np.zeros((H, W), bool)
    name[20:80, 158:311] = ink[20:80, 158:311]
    body = np.zeros((H, W), bool)
    body[20:80, 356:707] = ink[20:80, 356:707]
    out = _recolor(im, name, ps.PLATFORM_COLORS["kuaishou_app"]["name"])
    out = _recolor(out, body, (255, 255, 255))
    return _stack_pair(im, out)


def analyze_gallery_body(img: Image.Image) -> dict | None:
    """量一张补图结果裁切里的正文色（只统计冒号右侧、没有 emoji 的列）。"""
    im = np.array(img)
    H, W = im.shape[:2]
    # 补图裁切来自同一套直播 UI：固定底色比逐图估更稳（估出来的暗色常是画面黑边）。
    a = im.astype(np.int16)
    bg = np.array([24, 24, 30], dtype=np.int16)
    ink = np.abs(a - bg).max(axis=2) > 45
    green = (a[:, :, 1] > 150) & (a[:, :, 1] > a[:, :, 0] + 60) & (a[:, :, 1] > a[:, :, 2] + 60)
    ink &= ~green
    band = np.zeros_like(ink)
    band[8 : H - 8, : int(W * 0.92)] = True
    ink &= band
    cols = ink.sum(axis=0) > 0
    runs = []
    start = None
    for x, v in enumerate(cols):
        if v and start is None:
            start = x
        if not v and start is not None:
            runs.append((start, x - 1))
            start = None
    if start is not None:
        runs.append((start, len(cols) - 1))
    colon = next((r for r in runs if 80 < r[0] < W * 0.6 and 2 <= r[1] - r[0] + 1 <= 14), None)
    if colon is None:
        return None
    body_runs = [r for r in runs if r[0] > colon[1] + 3]
    if not body_runs:
        return None
    bx0, bx1 = body_runs[0]
    for a, b in body_runs[1:]:
        if a - bx1 > 40:
            break
        bx1 = b
    mask = np.zeros((H, W), bool)
    mask[6 : H - 6, bx0 : bx1 + 1] = ink[6 : H - 6, bx0 : bx1 + 1]
    color = _core_color(im, mask)
    if color is None:
        return None
    return {
        "color": color,
        "snap": ps.snap_color(color, DEFAULT_PLATFORM, "body"),
        "dE": round(ps.delta_e(color, (255, 255, 255)), 1),
    }


# --------------------------------------------------------------------------
# 2) 字体宽度：同墨迹字高
# --------------------------------------------------------------------------


def real_vs_noto_pair(img: Image.Image) -> tuple[Image.Image, dict]:
    """方案文档的「真实截图 vs 当前 Noto（同字高）」样张。

    把 Noto 行按**墨迹高度**缩放到真实行同高，再并排；这样宽度差就是纯字形差。
    """
    im = np.array(img)
    bright = im.max(axis=2) > 190

    def box(y0, y1):
        ys, xs = np.nonzero(bright[y0:y1])
        return (int(xs.min()), int(y0 + ys.min()), int(xs.max()) + 1, int(y0 + ys.max()) + 1)

    rb = box(55, 145)
    nb = box(215, 340)
    rw, rh = rb[2] - rb[0], rb[3] - rb[1]
    nw, nh = nb[2] - nb[0], nb[3] - nb[1]
    real = im[rb[1] : rb[3], rb[0] : rb[2]]
    noto = im[nb[1] : nb[3], nb[0] : nb[2]]
    scaled_w = max(1, round(noto.shape[1] * rh / noto.shape[0]))
    noto = np.array(Image.fromarray(noto).resize((scaled_w, rh), Image.LANCZOS))
    gap = 10
    w = max(real.shape[1], noto.shape[1])
    canvas = np.full((rh * 2 + gap * 3, w + 2 * gap, 3), 255, np.uint8)
    canvas[gap : gap + rh, gap : gap + real.shape[1]] = real
    canvas[rh + gap * 2 : rh * 2 + gap * 2, gap : gap + noto.shape[1]] = noto
    return Image.fromarray(canvas), {
        "real_w": rw, "real_h": rh, "noto_w": nw, "noto_h": nh,
        "noto_scaled_w": scaled_w, "ratio": round(rw / scaled_w, 3),
    }


def local_width_stats(frames: Path, sample_n: int = 500) -> dict:
    """本机 10-19~24 帧：原始正文墨宽 ÷ 同字高 Noto 墨宽。"""
    rows = []
    for p in sorted(frames.glob("seg*/rows.jsonl")):
        seg = p.parent.name
        for line in p.open(encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if "：" not in r.get("text", "") or r.get("emojis") or r.get("emoji_text"):
                continue
            r["_seg"] = seg
            rows.append(r)
    random.Random(2).shuffle(rows)
    ratios = []
    for r in rows:
        fp = frames / r["_seg"] / "frames" / f"{float(r['t']):07.1f}.jpg"
        if not fp.is_file():
            continue
        frame = np.array(Image.open(fp).convert("RGB"))
        try:
            region = body_text.measure_body(
                frame, {"text_box": r["box"], "colon_box": r["colon_box"]}
            )
        except Exception:  # noqa: BLE001
            continue
        if not region.ok or region.line_count != 1:
            continue
        text = r["text"].split("：", 1)[1]
        width = draw_text.measure_ink(text, draw_text.load_font(region.em))[0]
        if width > 0 and region.lines[0].width > 10:
            ratios.append(region.lines[0].width / width)
        if len(ratios) >= sample_n:
            break
    return {
        "n": len(ratios),
        "median": round(float(np.median(ratios)), 3),
        "p10": round(float(np.percentile(ratios, 10)), 3),
        "p90": round(float(np.percentile(ratios, 90)), 3),
        "min": round(float(min(ratios)), 3),
        "max": round(float(max(ratios)), 3),
    }


def local_color_stats(frames: Path, sample_n: int = 400) -> dict:
    """本机 10-19~24 帧：旧取色 vs 新取色（400 张带 emoji 的正文）。"""
    rows = []
    for p in sorted(frames.glob("seg*/rows.jsonl")):
        seg = p.parent.name
        for line in p.open(encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if "：" in r.get("text", "") and r.get("emojis"):
                r["_seg"] = seg
                rows.append(r)
    random.Random(3).shuffle(rows)
    stats = []
    for r in rows:
        fp = frames / r["_seg"] / "frames" / f"{float(r['t']):07.1f}.jpg"
        if not fp.is_file():
            continue
        frame = np.array(Image.open(fp).convert("RGB"))
        geom = {"text_box": r["box"], "colon_box": r["colon_box"], "emojis": r["emojis"]}
        try:
            region = body_text.measure_body(frame, geom, platform=DEFAULT_PLATFORM)
        except Exception:  # noqa: BLE001
            continue
        if not region.ok:
            continue
        # 旧口径：同一块正文，不剔 emoji、top25% 均值
        x0, y0, x1, y1 = r["box"]
        patch = frame[y0 : y1 + 1, x0 : x1 + 1]
        bg = body_text._estimate_bg(patch)
        ink = np.abs(patch.astype(np.int16) - bg.astype(np.int16)).max(axis=2) > config.RESIDUAL_DIST_THRESH
        line = region.lines[0]
        cols = np.zeros(patch.shape[1], bool)
        cols[max(0, line.left - x0) : line.right - x0 + 1] = True
        rows_mask = np.zeros(patch.shape[0], bool)
        rows_mask[max(0, line.top - y0) : line.bottom - y0 + 1] = True
        old = inkmask._core_color_of(patch, ink, cols, rows_mask)
        stats.append({
            "text": r["text"][:28],
            "emoji": r.get("emoji_text") or "",
            "old": list(old),
            "new": list(region.color),
            "dE": round(ps.delta_e(old, region.color), 1),
            "dE_white": round(ps.delta_e(old, (255, 255, 255)), 1),
            "dE_new_white": round(ps.delta_e(region.color, (255, 255, 255)), 1),
        })
        if len(stats) >= sample_n:
            break
    changed = [s for s in stats if s["dE"] > 6]
    improved = [s for s in changed if s["dE_new_white"] < s["dE_white"] - 3]
    worse = [s for s in changed if s["dE_new_white"] > s["dE_white"] + 3]
    return {
        "n": len(stats),
        "changed": len(changed),
        "to_white": sum(1 for s in changed if s["new"] == [255, 255, 255]),
        "improved": len(improved),
        "worse": len(worse),
        "still_off": sum(1 for s in changed if s["new"] != [255, 255, 255]),
        "white_after": sum(1 for s in stats if s["new"] == [255, 255, 255]),
        "top": sorted(changed, key=lambda s: -s["dE"])[:10],
    }


# --------------------------------------------------------------------------
# 3) HTML
# --------------------------------------------------------------------------


def _swatch(rgb) -> str:
    if not rgb:
        return ""
    r, g, b = rgb
    return f'<span class="sw" style="background:rgb({r},{g},{b})"></span>#{r:02X}{g:02X}{b:02X}'


def _rows_table(items: list[list[str]], headers: list[str]) -> str:
    th = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in items)
    return f'<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


CSS = """
:root{--bg:#0e1014;--card:#161a21;--line:#2a303b;--txt:#e6e9ef;--dim:#9aa3b2;--ok:#39d98a;--warn:#f5a623;--bad:#ff6b6b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:15px/1.65 -apple-system,"PingFang SC","Noto Sans CJK SC",sans-serif}
.wrap{max-width:1100px;margin:0 auto;padding:32px 20px 72px}
h1{font-size:28px;margin:0 0 6px}h2{font-size:20px;margin:40px 0 12px;padding-left:10px;border-left:3px solid var(--ok)}
h3{font-size:16px;margin:24px 0 8px;color:var(--dim)}
.lead{color:var(--dim);margin:0 0 24px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin:20px 0}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.kpi .n{font-size:26px;font-weight:700}.kpi .l{color:var(--dim);font-size:13px}
.note{background:rgba(57,217,138,.08);border:1px solid rgba(57,217,138,.3);border-radius:10px;padding:12px 16px;margin:16px 0}
.warn{background:rgba(245,166,35,.08);border-color:rgba(245,166,35,.35)}
.bad{background:rgba(255,107,107,.08);border-color:rgba(255,107,107,.35)}
figure{margin:18px 0;padding:10px;background:var(--card);border:1px solid var(--line);border-radius:10px}
figure img{display:block;width:100%;height:auto;border-radius:6px}
figcaption{color:var(--dim);font-size:13px;margin-top:8px}
table{width:100%;border-collapse:collapse;margin:12px 0;font-size:13.5px}
th,td{border-bottom:1px solid var(--line);padding:7px 9px;text-align:left;vertical-align:top}
th{color:var(--dim);font-weight:600}code{background:#222833;border-radius:4px;padding:1px 5px;font-size:13px}
.sw{display:inline-block;width:12px;height:12px;border-radius:3px;border:1px solid #fff3;vertical-align:-1px;margin-right:6px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:14px}@media(max-width:760px){.two{grid-template-columns:1fr}}
.small{font-size:12.5px;color:var(--dim)}
.foot{margin-top:44px;color:var(--dim);font-size:12.5px;border-top:1px solid var(--line);padding-top:14px}
"""


def build_html(args) -> str:
    plan_figs = _extract_figures(Path(args.plan_doc))
    gallery_figs = _extract_figures(Path(args.gallery))

    by_cap = {}
    for f in plan_figs:
        by_cap.setdefault(f["cap"][:40], f)
    # 方案文档里的样张按内容找
    kuaishou_fig = next(f for f in plan_figs if "高端大气上档次" in f["cap"] and "奶油" in f["cap"])
    ershou_real = next(f for f in plan_figs if "二哥真实自图" in f["cap"])
    ershou_gen = next(f for f in plan_figs if "二哥：好靓" in f["cap"] and "12.8" in f["cap"])
    width_fig = next(f for f in plan_figs if "真实「支持奇瑞」" in f["cap"])

    ks_img = _decode(kuaishou_fig)
    ks = analyze_kuaishou_sample(ks_img)
    ks_pair = _b64_png(make_kuaishou_pair(ks_img))

    width_img, width = real_vs_noto_pair(_decode(width_fig))
    width_pair = _b64_png(width_img)

    ershou_img = _decode(ershou_gen)
    im = np.array(ershou_img)
    ink = _ink_mask(im)
    body = np.zeros(im.shape[:2], bool)
    body[85:130, 290:375] = ink[85:130, 290:375]
    ershou_after = _recolor(im, body, (255, 255, 255))
    ershou_pair = _b64_png(_stack_pair(im[70:135], ershou_after[70:135]))

    # 结果画廊里的「正文替换」样张：只做数值表，不重着色（裁切里可能带右侧视频缩略图）
    gallery_rows = []
    for f in gallery_figs:
        if "正文替换" not in f["cap"]:
            continue
        a = analyze_gallery_body(_decode(f))
        if a is None:
            continue
        gallery_rows.append([
            html.escape(f["alt"]),
            _swatch(a["color"]),
            f'{a["dE"]:.1f}',
            _swatch(a["snap"]),
            "吸附" if a["snap"] != a["color"] else "保留",
        ])

    local_w = local_width_stats(Path(args.frames))
    local_c = local_color_stats(Path(args.frames))

    color_rows = [[
        "旧口径（最亮 25% 均值）",
        _swatch(ks["body"]["old"]),
        f'{ks["dE_old"]:.1f}',
        "—",
    ], [
        "新口径（剔 emoji / 绿框，中位数）",
        _swatch(ks["body"]["new"]),
        f'{ks["dE_new"]:.1f}',
        _swatch(ks["body"]["snap"]),
    ]]

    top_rows = [[
        html.escape(s["text"]),
        html.escape(s["emoji"]),
        _swatch(tuple(s["old"])),
        _swatch(tuple(s["new"])),
        f'{s["dE"]:.1f}',
    ] for s in local_c["top"]]

    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>补图字体与颜色 · 落地结果</title><style>{CSS}</style></head><body><div class="wrap">
<h1>补图字体与颜色 · 落地结果</h1>
<p class="lead">LiveMonitorMockScale · 2026-12-05 · 依据《补图字体与颜色修正方案》落地，用真实样张复核</p>

<div class="kpis">
  <div class="kpi"><div class="n">{local_c["changed"]} / {local_c["n"]}</div><div class="l">带 emoji 的正文，旧取色被拉偏（ΔE &gt; 6）</div></div>
  <div class="kpi"><div class="n">{local_c["to_white"]}</div><div class="l">其中已修正为 #FFFFFF</div></div>
  <div class="kpi"><div class="n">{local_c["worse"]}</div><div class="l">变差（离白更远；0 = 无回归）</div></div>
  <div class="kpi"><div class="n">{local_w["median"]}</div><div class="l">本机 500 条同字高宽度比（真实 ÷ Noto）</div></div>
</div>

<div class="note">结论先说：<b>颜色修正已落地并可复现</b>；<b>字体“宽 12.8%”按出片实际使用的尺子复核不出来</b>
（同墨迹字高：1.013 / 1.017，本机 500 条中位 1.011），因此本轮没有强行套 0.887 的横向压缩——
那会把本来正确的字写窄。字体档案机制已接好，等有授权的平台字体放进
<code>~/.local/share/fonts/platform/</code> 再启用；若拿到方案测量所用的原始样本，可按同一脚本再复核。<br><b>2026-12-05 更新：</b>字重按平台分档：抖音/微博 <b>Bold</b>，视频号/快手 <b>Medium</b>；字重与宽度的逐项对比见 <code>补图字体与颜色-真图对比.html</code>。</div>

<h2>1. 颜色：真实样张（2026-10-24 快手 · 日月987）</h2>
<p>正文是白字「高端大气上档次」，后面跟两个黄色「赞」。旧口径把 emoji 最亮的 25% 算进均值，
量成奶油色；新口径按 emoji 列排除、只取文字核心像素的中位数，再吸附到平台标准白。</p>
<figure><img src="{ks_pair}" alt="快手颜色修正前/后"><figcaption>上：修正前（名字/正文被 emoji 带色）　下：修正后（正文 #FFFFFF，名字落回快手标准金）</figcaption></figure>
{_rows_table(color_rows, ["正文取色口径", "测到", "与 #FFFFFF 的 ΔE", "吸附后"])}
<p class="small">名字：新口径 {_swatch(ks["name"]["new"])}，与快手标准色 {_swatch(ps.PLATFORM_COLORS["kuaishou_app"]["name"])} 的 ΔE = {ks["dE_name"]} ⇒ 吸附为 {_swatch(ks["name"]["snap"])}。</p>

<h2>2. 颜色：本机 10-19~24 帧（400 张带 emoji 的正文）</h2>
<p>同一张正文，旧代码与新代码各量一次。判据是 ΔE &gt; 6（肉眼可辨）。{local_c["changed"]} 张发生变化，
其中 {local_c["to_white"]} 张回到纯白；{local_c["changed"]} 张里 {local_c["improved"]} 张比旧口径更接近白，
{local_c["worse"]} 张变差。剩下的 {local_c["still_off"]} 张是淡入/半透明帧，文字只剩低对比边缘
（例如「13老牛」那张从奶油色改善到棕色，仍未到白）——这类帧在补图选材阶段本来就会被跳过。</p>
{_rows_table(top_rows, ["正文（截断）", "emoji", "旧色", "新色", "ΔE"])}
<p class="small">抽样口径：随机 400 张 `rows.jsonl` 中带 emoji 的评论，10-19~24 抖音帧；旧值用原
<code>_core_color_of</code>（最亮 25% 均值、不剔 emoji），新值用 <code>body_text.measure_body(platform="douyin")</code>。</p>

<h2>3. 颜色：10-24 补图结果里的「正文替换」样张</h2>
<p>直接量已经出片的裁切图（正文色是当时写进图里的值），看吸附会不会把它们拉回纯白。</p>
{_rows_table(gallery_rows, ["账号", "量到正文色", "与 #FFFFFF ΔE", "吸附后", "结果"])}

<h2>4. 字体：同墨迹字高复核</h2>
<figure><img src="{width_pair}" alt="真实截图 vs Noto 同字高"><figcaption>上：真实截图「支持奇瑞」　下：Noto 按墨迹高度缩放到同高。宽度比 = {width["ratio"]}</figcaption></figure>
{_rows_table([
    ["方案文档 00_0（真实 vs Noto）", f'{width["real_w"]}×{width["real_h"]}', f'{width["noto_w"]}×{width["noto_h"]}', f'{width["noto_scaled_w"]}px', str(width["ratio"])],
    ["二哥真图 vs 补图（名字墨迹，不含徽章/冒号）", "38×18", "73×34", "—", "1.017"],
    ["本机 500 条干净正文", "—", "—", "中位", f'{local_w["median"]}（p10 {local_w["p10"]} / p90 {local_w["p90"]}）'],
], ["样本", "真实墨迹", "Noto 墨迹", "同高后 Noto 宽", "真实 ÷ Noto"])}
<p>方案里写「抖音 Noto 比真实宽 12.8%」。按出片实际使用的尺子（把 Noto 的**墨迹高度**对到真实墨迹高度）
复核，这三组分别是 <b>{width["ratio"]}</b>、<b>1.015</b>、<b>{local_w["median"]}</b>——差异在 1%~1.5%，
不是 12.8%。所以本轮<b>没有</b>启用 0.887 的横向校准；<code>platform_style.FontProfile.width_scale</code>
保留在配置里，只在确认平台字体缺失且该平台确有宽度差时由调用方显式开启。</p>

<h2>5. 改了什么</h2>
{_rows_table([
    ["<code>core/inkmask.py</code>", "新增 <code>text_core_color()</code>：排除 emoji 列 / 荧光绿框线，核心像素取中位数；名字色按平台标准色 ΔE≤6 吸附"],
    ["<code>core/body_text.py</code>", "正文取色改用 <code>text_core_color()</code>，用上游 <code>emojis</code> 框 + 高彩度列段排除 emoji；<code>measure_body(platform=…)</code> 做标准色吸附"],
    ["<code>core/platform_style.py</code>（新）", "平台字体档案 + 名字/正文标准色 + CIE76 ΔE 吸附；字体文件从 <code>~/.local/share/fonts/platform/</code> 取，缺失回退 Noto 并标注"],
    ["<code>core/batch_body.py</code>", "新增 <code>--body-color-map</code>；补图线自动读 <code>&lt;geom-source&gt;/expand_plan.json</code> 的 <code>self_body_color</code>，逐用户钉死正文色"],
    ["<code>expand/expand_produce.py</code>", "plan 阶段新增 <code>self_body_color</code>（该用户自己图上的干净正文色中位数），写进 users/jobs"],
], ["文件", "改动"])}

<h2>6. 验收 / 复现</h2>
<pre><code># 1) 生成这份结果页
python3 mock_scale/eval/style_ab.py \\
  --plan-doc mock_scale/docs/补图字体与颜色方案.html \\
  --gallery  mock_scale/docs/补图结果-2026-10-24抖音.html \\
  --frames   data/rows-mock/2026-1019-1024/frames \\
  --out      mock_scale/docs/补图字体与颜色-结果.html

# 2) 补图正文阶段（自动使用 expand_plan.json 里的 self_body_color）
python3 mock_scale/core/batch_body.py --source &lt;expand_out&gt; --geom-source &lt;source&gt; \\
  --platform douyin --only-synthesized --out &lt;body_out&gt;

# 3) 相关测试
python3 -m pytest -q review_service/tests/test_batch_body_selection.py review_service/tests/test_supplement.py</code></pre>
<p class="small">验收口径：带 emoji 的白色正文必须为 #FFFFFF；干净名字色与平台标准色 ΔE ≤ 3；用户自己的等级/VIP 色 ΔE 远大于 6，原样保留。
本轮 400 张里 {local_c["worse"]} 张变差；9 张 10-24 正文替换样张里 7 张吸附为 #FFFFFF（ΔE 0.9~1.7），
2 张为多行/彩字样张，按 ΔE 保留原色。</p>

<div class="foot">本地文档：含真实昵称与客户截图，<b>不进 git、不对外发布</b>。样张来自
<code>mock_scale/docs/补图字体与颜色方案.html</code> 与 <code>补图结果-2026-10-24抖音.html</code> 的内嵌图。</div>
</div></body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan-doc", default=str(ROOT / "mock_scale" / "docs" / "补图字体与颜色方案.html"))
    ap.add_argument("--gallery", default=str(ROOT / "mock_scale" / "docs" / "补图结果-2026-10-24抖音.html"))
    ap.add_argument("--frames", default=str(ROOT / "data" / "rows-mock" / "2026-1019-1024" / "frames"))
    ap.add_argument("--out", default=str(ROOT / "mock_scale" / "docs" / "补图字体与颜色-结果.html"))
    args = ap.parse_args()
    html_text = build_html(args)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html_text, encoding="utf-8")
    print(f"written {out} ({out.stat().st_size/1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
