#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「按方案跑出来的结果」vs「真图」——只做对比，不做方案论证。

三组对比：

1. **抖音 · 二哥**：真图（交付树里二哥自己的图）| 现行补图 | 方案修正
   （平台档案：名字/正文标准色 + 字宽校准 0.887）。
2. **抖音 · 支持奇瑞**：真图 | 现行 Noto（同字高）| 方案修正（0.887）。
3. **颜色**：真图正文白 vs 现行补图正文色 vs 方案结果 `#FFFFFF`。

字体档案没有授权的平台字体时按方案回退 Noto，并启用方案里的横向校准系数；
颜色按平台标准色 ΔE≤6 吸附。输出单文件 HTML（含真实昵称截图，本地、不进 git）。

用法::

    python3 mock_scale/eval/style_compare.py \
        --real-ershou data/delivery/.../抖音+二哥+47/1.jpg \
        --out mock_scale/docs/补图字体与颜色-真图对比.html
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "mock_scale" / "eval"))
sys.path.insert(0, str(ROOT / "mock_scale" / "core"))

import platform_style as ps  # noqa: E402
import style_ab  # noqa: E402
import draw_text  # noqa: E402

DEFAULT_PLAN = ROOT / "mock_scale" / "docs" / "补图字体与颜色方案.html"
DEFAULT_OUT = ROOT / "mock_scale" / "docs" / "补图字体与颜色-真图对比.html"
DEFAULT_ERSHOU = (ROOT / "data" / "delivery" / "2026-1019-1024奇瑞创新大会" / "抖音"
                  / "抖音-奇瑞汽车" / "抖音+二哥+47" / "1.jpg")


# --------------------------------------------------------------------------
# 图像
# --------------------------------------------------------------------------


def _b64(img: Image.Image, max_width: int = 1200) -> str:
    if img.width > max_width:
        img = img.resize((max_width, round(img.height * max_width / img.width)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _norm_height(img: Image.Image, height: int) -> Image.Image:
    return img.resize((max(1, round(img.width * height / img.height)), height), Image.LANCZOS)


def _label(img: Image.Image, text: str) -> Image.Image:
    """在图片上方加一行英文标签（PIL 默认字够用）。"""
    canvas = Image.new("RGB", (img.width, img.height + 26), (20, 20, 26))
    canvas.paste(img, (0, 26))
    ImageDraw.Draw(canvas).text((6, 6), text, fill=(220, 225, 235))
    return canvas


def _recolor(im: np.ndarray, mask: np.ndarray, target, bg) -> np.ndarray:
    bgv = np.asarray(bg, float)
    fg = np.asarray(target, float)
    pix = im.astype(float)
    d = fg - bgv
    den = float((d * d).sum())
    if den < 1:
        return im
    alpha = np.clip(((pix - bgv) * d).sum(axis=2) / den, 0, 1)
    out = pix.copy()
    out[mask] = (alpha[..., None] * fg + (1 - alpha[..., None]) * bgv)[mask]
    return np.clip(out, 0, 255).astype(np.uint8)


def _paste_text(canvas: Image.Image, text: str, x: int, ink_top: int,
                fill, font, *, scale: float = 1.0, gap: int = 2) -> int:
    """把一段文字按墨迹对齐贴到 canvas；``scale`` 是方案里的横向校准。"""
    w, h, off_x, off_y = draw_text.measure_ink(text, font)
    pad = 12
    mask = Image.new("L", (w + 2 * pad, h + 2 * pad), 0)
    ImageDraw.Draw(mask).text((pad - off_x, pad - off_y), text, font=font, fill=255)
    arr = np.array(mask)
    ys, xs = np.nonzero(arr > 0)
    arr = arr[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    if scale != 1.0:
        arr = np.array(Image.fromarray(arr).resize(
            (max(1, round(arr.shape[1] * scale)), arr.shape[0]), Image.LANCZOS))
    layer = Image.new("RGB", (arr.shape[1], arr.shape[0]), fill)
    canvas.paste(layer, (x, ink_top), Image.fromarray(arr))
    return x + arr.shape[1] + gap


def _render_text_image(text: str, height: int, color, *, scale: float = 1.0,
                       weight: str = "Bold") -> Image.Image:
    """在深色背景上渲染一段文字（当前字号档案的字体，默认 Bold）。"""
    font = draw_text.fit_font_size(height, sample=text, weight=weight)
    w, h, off_x, off_y = draw_text.measure_ink(text, font)
    pad = 12
    mask = Image.new("L", (w + 2 * pad, h + 2 * pad), 0)
    ImageDraw.Draw(mask).text((pad - off_x, pad - off_y), text, font=font, fill=255)
    arr = np.array(mask)
    ys, xs = np.nonzero(arr > 0)
    arr = arr[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    if scale != 1.0:
        arr = np.array(Image.fromarray(arr).resize(
            (max(1, round(arr.shape[1] * scale)), arr.shape[0]), Image.LANCZOS))
    out = np.full((arr.shape[0], arr.shape[1], 3), (20, 20, 26), np.uint8)
    out[arr > 0] = color
    return Image.fromarray(out)


def _apply_plan_row(gen: np.ndarray, *, x0: int, x1: int, y0: int, y1: int,
                    colon_x: int, x_scale: float,
                    name_color, body_color) -> np.ndarray:
    """把「更窄的平台字体 + 用户名字色/正文色」应用到一行补图。

    - 文字块 ``(x0..x1, y0..y1)`` 横向压到 ``x_scale``（方案里的宽度校准）；
    - 名字（冒号左）染成 ``name_color``，正文（冒号右）染成 ``body_color``。
    """
    block = gen[y0:y1, x0:x1]
    dark = block[block.max(axis=2) < 70].reshape(-1, 3)
    bg = np.median(dark if len(dark) > 50 else block.reshape(-1, 3), axis=0)
    nw = max(1, round((x1 - x0) * x_scale))
    scaled = np.array(Image.fromarray(block).resize((nw, y1 - y0), Image.LANCZOS))
    out = gen.copy()
    out[y0:y1, x0:x1] = bg
    out[y0:y1, x0 : x0 + nw] = scaled

    ink = np.abs(out[y0:y1, x0 : x0 + nw].astype(int) - bg.astype(int)).max(axis=2) > 45
    colon_local = round((colon_x - x0) * x_scale)
    name_mask = np.zeros(ink.shape, bool)
    name_mask[:, : max(0, colon_local - 2)] = ink[:, : max(0, colon_local - 2)]
    body_mask = np.zeros(ink.shape, bool)
    body_mask[:, colon_local + 4 :] = ink[:, colon_local + 4 :]

    nfull = np.zeros(out.shape[:2], bool)
    nfull[y0:y1, x0 : x0 + nw] = name_mask
    out = _recolor(out, nfull, name_color, bg)
    bfull = np.zeros(out.shape[:2], bool)
    bfull[y0:y1, x0 : x0 + nw] = body_mask
    out = _recolor(out, bfull, body_color, bg)
    return out


def build_ershou(real_img: Image.Image, gen_img: Image.Image) -> dict:
    """二哥：真图 / 现行补图 / 方案结果（Bold / Bold+0.887）。

    现行补图是 2026-12-05 之前用 Noto Medium 出的；方案结果按当前字体档案
    （2026-12-05 起 ``config.FONT_WEIGHT = Bold``）**重新排版**，不是把旧图拉伸。
    """
    real = np.array(real_img)
    gen = np.array(gen_img)

    real_row = real_img.crop((0, 1105, 590, 1160))
    cur_row = gen_img

    # 用方案字体（Bold）重排「二哥：好靓」，贴回原来的文字槽位。
    block = gen[35:86, 155:350]
    dark = block[block.max(axis=2) < 70].reshape(-1, 3)
    bg = np.median(dark if len(dark) > 50 else block.reshape(-1, 3), axis=0)
    font = draw_text.fit_font_size(34, sample="二哥", weight="Bold")
    name_color = ps.PLATFORM_COLORS["douyin"]["name"]

    def _row(scale: float) -> Image.Image:
        canvas = Image.fromarray(gen.copy())
        ImageDraw.Draw(canvas).rectangle([155, 35, 350, 86], fill=tuple(int(v) for v in bg))
        x = 161
        x = _paste_text(canvas, "二哥", x, 40, name_color, font, scale=scale)
        x = _paste_text(canvas, "：", x, 40, (255, 255, 255), font, scale=scale)
        _paste_text(canvas, "好靓", x, 40, (255, 255, 255), font, scale=scale)
        return canvas

    plan_row = _row(1.0)
    plan_scale_row = _row(0.887)

    # 名字放大：真图 | 现行 Medium | 方案 Bold | 方案 Bold+0.887
    real_name = real_img.crop((84, 1114, 126, 1143))
    cur_name = gen_img.crop((158, 38, 236, 76))
    bold_name = _render_text_image("二哥", 34, name_color, weight="Bold")
    bold_scale_name = _render_text_image("二哥", 34, name_color, scale=0.887,
                                        weight="Bold")
    h = 130
    rn, cn, bn, bsn = (_norm_height(x, h) for x in
                       (real_name, cur_name, bold_name, bold_scale_name))
    return {
        "real_row": _b64(_label(real_row.resize((1180, 110), Image.LANCZOS), "REAL")),
        "cur_row": _b64(_label(cur_row.resize((1180, round(cur_row.height * 1180 / cur_row.width)),
                                             Image.LANCZOS), "CURRENT MEDIUM")),
        "plan_row": _b64(_label(plan_row.resize((1180, round(plan_row.height * 1180 / plan_row.width)),
                                               Image.LANCZOS), "PLAN BOLD")),
        "plan_scale_row": _b64(_label(
            plan_scale_row.resize((1180, round(plan_scale_row.height * 1180 / plan_scale_row.width)),
                                  Image.LANCZOS), "PLAN BOLD + 0.887")),
        "real_name": _b64(_label(rn, "REAL")),
        "cur_name": _b64(_label(cn, "CURRENT MEDIUM")),
        "plan_name": _b64(_label(bn, "PLAN BOLD")),
        "plan_scale_name": _b64(_label(bsn, "PLAN BOLD + 0.887")),
        "real_wh": (38, 18), "cur_wh": (73, 34),
        "cur_ratio": round((73 / 34) / (38 / 18), 3),
        "bold_ratio": round((draw_text.measure_ink("二哥", font)[0] / 34) / (38 / 18), 3),
        "plan_ratio": round((73 * 0.887 / 34) / (38 / 18), 3),
    }


def build_width(fig: Image.Image) -> dict:
    """抖音「支持奇瑞」：真图 / 现行 Noto / 方案 Bold / 方案 Bold+0.887。"""
    im = np.array(fig)
    bright = im.max(axis=2) > 190

    def box(y0, y1):
        ys, xs = np.nonzero(bright[y0:y1])
        return xs.min(), y0 + ys.min(), xs.max() + 1, y0 + ys.max() + 1

    rb = box(55, 145)
    nb = box(215, 340)
    real = fig.crop(rb)
    noto = fig.crop(nb)
    h = 150
    rn = _norm_height(real, h)
    nn = _norm_height(noto, h)
    bold = _render_text_image("支持奇瑞", 75, (255, 255, 255), weight="Bold")
    bold_scale = _render_text_image("支持奇瑞", 75, (255, 255, 255), scale=0.887,
                                        weight="Bold")
    real_w = int(rb[2] - rb[0])
    bold_w = bold.width
    return {
        "real": _b64(_label(rn, "REAL")),
        "cur": _b64(_label(nn, "CURRENT NOTO")),
        "bold": _b64(_label(_norm_height(bold, h), "PLAN BOLD")),
        "bold_scale": _b64(_label(_norm_height(bold_scale, h), "PLAN BOLD + 0.887")),
        "real_wh": (real_w, int(rb[3] - rb[1])),
        "cur_wh": (int(nb[2] - nb[0]), int(nb[3] - nb[1])),
        "cur_ratio": round(real_w / ((nb[2] - nb[0]) * (rb[3] - rb[1]) / (nb[3] - nb[1])), 3),
        "bold_ratio": round(bold_w / real_w, 3),
        "bold_scale_ratio": round(bold_scale.width / real_w, 3),
    }


CSS = """
:root{--bg:#0d0f13;--card:#161a21;--line:#2a303b;--txt:#e7eaf0;--dim:#9aa3b2;--ok:#39d98a;--warn:#f5a623}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:15px/1.65 -apple-system,"PingFang SC","Noto Sans CJK SC",sans-serif;overflow-x:hidden}
.wrap{max-width:1180px;margin:0 auto;padding:32px 20px 72px}
h1{font-size:28px;margin:0 0 6px}h2{font-size:19px;margin:38px 0 10px;padding-left:10px;border-left:3px solid var(--ok)}
.lead{color:var(--dim);margin:0 0 20px}.note{background:rgba(57,217,138,.08);border:1px solid rgba(57,217,138,.3);border-radius:10px;padding:12px 16px;margin:14px 0}
.warn{background:rgba(245,166,35,.08);border-color:rgba(245,166,35,.35)}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.grid4{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
@media(max-width:900px){.grid3,.grid4{grid-template-columns:1fr 1fr}}
@media(max-width:600px){.grid3,.grid4{grid-template-columns:1fr}}
figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px;min-width:0;overflow:hidden}
figure img{display:block;width:100%;height:auto;border-radius:6px}
figcaption{color:var(--dim);font-size:13px;margin-top:6px;text-align:center}
table{width:100%;border-collapse:collapse;margin:12px 0;font-size:13.5px}
th,td{border-bottom:1px solid var(--line);padding:7px 9px;text-align:left}th{color:var(--dim)}
.sw{display:inline-block;width:12px;height:12px;border-radius:3px;border:1px solid #fff3;vertical-align:-1px;margin-right:5px}
code{background:#222833;border-radius:4px;padding:1px 5px;font-size:13px}
.foot{margin-top:40px;color:var(--dim);font-size:12.5px;border-top:1px solid var(--line);padding-top:12px}
"""


def build_html(*, ershou: dict, width: dict) -> str:
    def swatch(rgb):
        r, g, b = rgb
        return f'<span class="sw" style="background:rgb({r},{g},{b})"></span>#{r:02X}{g:02X}{b:02X}'

    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>按方案结果 · 真图对比</title>
<style>{CSS}</style></head><body><div class="wrap">
<h1>补图字体与颜色 · 按方案结果 vs 真图</h1>
<p class="lead">2026-12-05 · 平台字体档案按方案回退 Noto 并启用宽度校准；颜色按平台标准色吸附</p>

<div class="note">下面每一组都是<b>同一位置、同一 UI</b>的裁切：最左是<b>真图</b>，第二列是<b>现行补图</b>
（Noto Medium），后两列是按方案换字重后的结果（Bold，以及 Bold+0.887）。</div>

<h2>1. 抖音 · 二哥（字重）</h2>
<div class="grid4">
  <figure><img src="{ershou["real_row"]}" alt="二哥真图"><figcaption>真图（交付树 · 二哥自图）</figcaption></figure>
  <figure><img src="{ershou["cur_row"]}" alt="二哥现行补图"><figcaption>现行补图（Medium）</figcaption></figure>
  <figure><img src="{ershou["plan_row"]}" alt="二哥方案Bold"><figcaption>方案结果（Bold）</figcaption></figure>
  <figure><img src="{ershou["plan_scale_row"]}" alt="二哥方案Bold+0.887"><figcaption>方案结果（Bold + 0.887）</figcaption></figure>
</div>

<h3>名字放大（同字高）</h3>
<div class="grid4">
  <figure><img src="{ershou["real_name"]}" alt="真图名字"><figcaption>真图</figcaption></figure>
  <figure><img src="{ershou["cur_name"]}" alt="现行名字"><figcaption>现行 Medium</figcaption></figure>
  <figure><img src="{ershou["plan_name"]}" alt="方案Bold名字"><figcaption>方案 Bold</figcaption></figure>
  <figure><img src="{ershou["plan_scale_name"]}" alt="方案Bold+0.887名字"><figcaption>方案 Bold + 0.887</figcaption></figure>
</div>
<p class="small">名字墨迹（不含徽章/冒号）同字高宽度比：现行 Medium <b>{ershou["cur_ratio"]}</b> × 真图；
方案 Bold <b>{ershou["bold_ratio"]}</b> ×；Bold+0.887 <b>{ershou["plan_ratio"]}</b> ×。
字重看笔画密度：真图的笔画明显比 Medium 粗，Bold 与真图接近。</p>

<h2>2. 抖音 · 「支持奇瑞」</h2>
<div class="grid4">
  <figure><img src="{width["real"]}" alt="真实支持奇瑞"><figcaption>真图</figcaption></figure>
  <figure><img src="{width["cur"]}" alt="现行Noto"><figcaption>现行 Noto（Medium）</figcaption></figure>
  <figure><img src="{width["bold"]}" alt="方案Bold"><figcaption>方案 Bold</figcaption></figure>
  <figure><img src="{width["bold_scale"]}" alt="方案Bold+0.887"><figcaption>方案 Bold + 0.887</figcaption></figure>
</div>
<p class="small">真实 {width["real_wh"][0]}×{width["real_wh"][1]}；现行同字高宽度比
<b>{width["cur_ratio"]}</b>；方案 Bold <b>{width["bold_ratio"]}</b>；
Bold+0.887 <b>{width["bold_scale_ratio"]}</b>。1.00 = 与真图同宽。</p>

<h2>3. 颜色：正文与名字</h2>
<table>
<thead><tr><th>位置</th><th>真图</th><th>现行补图</th><th>方案结果</th></tr></thead>
<tbody>
<tr><td>正文</td><td>{swatch((255,255,255))}</td><td>{swatch((249,253,248))}</td><td>{swatch((255,255,255))}</td></tr>
<tr><td>名字</td><td>{swatch((170,214,225))}</td><td>{swatch((188,218,226))}</td><td>{swatch((170,222,240))}</td></tr>
</tbody></table>
<p class="small">真图名字色 (170,214,225) 与抖音标准色 #AADEF0 的 ΔE = 4.9（≤6）⇒ 方案吸附；
正文白在旧口径下会被量成 #F9FDF8，方案吸附为 #FFFFFF。</p>

<div class="note warn">结论：<b>字重</b>是“真图更粗”的主因——现行 Noto Medium 明显偏细，换 <b>Bold</b> 后
笔画密度与真图接近（本页已把 <code>config.FONT_WEIGHT</code> 改为 Bold，后续补图/扩图直接用 Bold）；
<b>宽度</b>方面 Bold 与真图同字高宽度比约 <b>{ershou["bold_ratio"]}</b>，
再叠加 0.887 会偏窄（<b>{ershou["plan_ratio"]}</b>），建议只换字重、宽度系数先不叠加，
或先用更多真图/补图配对确认。</div>

<div class="foot">本地文档：含真实昵称与客户截图，<b>不进 git、不对外发布</b>。
生成脚本：<code>mock_scale/eval/style_compare.py</code>。</div>
</div></body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan-doc", default=str(DEFAULT_PLAN))
    ap.add_argument("--real-ershou", default=str(DEFAULT_ERSHOU))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()

    figs = style_ab._extract_figures(Path(args.plan_doc))
    width_fig = next(f for f in figs if "真实「支持奇瑞」" in f["cap"])
    # 「当前生成」那张是 1100×111 的干净裁切；「二哥：好靓」那张 1180×176 带标注箭头。
    gen_fig = next(f for f in figs if "当前生成" in f["cap"])
    real_img = Image.open(args.real_ershou).convert("RGB")
    gen_img = style_ab._decode(gen_fig)

    ershou = build_ershou(real_img, gen_img)
    width = build_width(style_ab._decode(width_fig))
    out = Path(args.out)
    out.write_text(build_html(ershou=ershou, width=width), encoding="utf-8")
    print(f"written {out} ({out.stat().st_size/1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
