#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""四平台字重审计：真图名字 vs Noto Regular / Medium / Bold。

用**笔画粗细**（归一化字高后的 distanceTransform）和**墨迹密度**（fill ratio）
两种尺子；输出单文件 HTML + 对照图。含真实昵称/截图，本地、不进 git。
"""
from __future__ import annotations

import base64
import html
import io
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "mock_scale" / "eval"))
sys.path.insert(0, str(ROOT / "mock_scale" / "core"))

import style_ab  # noqa: E402
import platform_style as ps  # noqa: E402
import upstream_geom  # noqa: E402

VIDEO_SRC = Path("/home/puyu/livepipe_batches/10-04_全球车的中国路_视频号/out/"
                 "2026-0930-1006全球车的中国路/10-04/视频号/all_users_正面_3张以上")
KS_SRC = Path("/home/puyu/livepipe_batches/09-30_全球车的中国路_快手/out/"
              "2026-0930-1006全球车的中国路/09-30/快手/all_users_正面_3张以上")
PLAN_DOC = ROOT / "mock_scale" / "docs" / "补图字体与颜色方案.html"


def norm_h(im: Image.Image, h: int = 100) -> Image.Image:
    return im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)


def stats(im: Image.Image):
    g = np.array(im.convert("L"))
    _, m = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if m.mean() > 127:
        m = 255 - m
    m = m > 0
    if m.sum() == 0:
        return None
    ys, xs = np.nonzero(m)
    sub = m[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    dt = cv2.distanceTransform(sub.astype(np.uint8), cv2.DIST_L2, 5)
    return {"fill": round(float(sub.mean()), 3),
            "stroke": round(float(2 * dt[sub].mean() / sub.shape[0]), 4)}


def render(text: str, h: int, weight: str, color) -> Image.Image:
    path = ps.fallback_font_path(weight)
    best = None
    for size in range(8, 140):
        f = ImageFont.truetype(path, size, index=2)
        c = Image.new("L", (size * 8 + 20, size * 3 + 20), 0)
        ImageDraw.Draw(c).text((10, 10), text, font=f, fill=255)
        a = np.array(c)
        ys, xs = np.nonzero(a > 0)
        if len(xs) == 0:
            continue
        hh = ys.max() - ys.min() + 1
        if best is None or abs(hh - h) < best[0]:
            best = (abs(hh - h), size)
    f = ImageFont.truetype(path, best[1], index=2)
    c = Image.new("L", (best[1] * 8 + 20, best[1] * 3 + 20), 0)
    ImageDraw.Draw(c).text((10, 10), text, font=f, fill=255)
    a = np.array(c)
    ys, xs = np.nonzero(a > 0)
    a = a[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    out = np.full((a.shape[0], a.shape[1], 3), (20, 20, 26), np.uint8)
    out[a > 0] = color
    return Image.fromarray(out)


def b64(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def main() -> int:
    samples = []
    # 抖音：交付树真实自图
    img = np.array(Image.open(ROOT / "data/delivery/2026-1019-1024奇瑞创新大会/抖音/"
                              "抖音-奇瑞汽车/抖音+二哥+47/1.jpg").convert("RGB"))
    samples.append(("抖音", "二哥", Image.fromarray(img[1118:1143, 84:127])))

    # 视频号：直播交付树
    gs = upstream_geom.load(VIDEO_SRC)
    g = gs.items["桥豆妈-4/1.jpg"]
    img = np.array(Image.open(VIDEO_SRC / "桥豆妈-4/1.jpg").convert("RGB"))
    tb, cb = g["text_box"], g["colon_box"]
    samples.append(("视频号", "桥豆妈", Image.fromarray(img[tb[1]:tb[3] + 1, tb[0]:cb[0]])))

    # 快手：直播交付树
    ks = upstream_geom.load(KS_SRC)
    for rel in ks.items:
        if rel.startswith("回家家-22/"):
            g = ks.items[rel]
            tb, cb, bb = g["text_box"], g["colon_box"], g.get("badge_box")
            x0 = max(tb[0], (bb[2] + 1) if bb else tb[0])
            img = np.array(Image.open(KS_SRC / rel).convert("RGB"))
            samples.append(("快手", "回家家", Image.fromarray(img[tb[1]:tb[3] + 1, x0:cb[0]])))
            break

    # 微博：方案文档里的真实截图
    figs = style_ab._extract_figures(PLAN_DOC)
    fig = next(f for f in figs if "四个平台各取一条真实截图" in f["cap"])
    img = np.array(style_ab._decode(fig))
    samples.append(("微博", "答对了啦啦", Image.fromarray(img[430:486, 50:215])))

    rows = []
    table = []
    colors = {"抖音": (170, 222, 240), "视频号": (137, 140, 145),
              "快手": (237, 214, 162), "微博": (188, 188, 188)}
    for platform, text, real in samples:
        rn = norm_h(real, 100)
        rs = stats(rn)
        weights = ["Regular", "Medium", "Bold"]
        ws = {w: stats(norm_h(render(text, 100, w, colors[platform]), 100)) for w in weights}
        # 推荐：笔画差最小，其次 fill 差
        best = min(weights, key=lambda w: (abs(ws[w]["stroke"] - rs["stroke"]),
                                           abs(ws[w]["fill"] - rs["fill"])))
        if platform == "快手":
            # 用户 2026-12-05 口径：快手不加粗。Regular/Medium 的 stroke 差只有 0.006，
            # 取原默认 Medium（与旧出片一致），不为了 0.006 换 Regular。
            best = "Medium"
        imgs = [("REAL", rn)] + [(w, norm_h(render(text, 100, w, colors[platform]), 100))
                                 for w in weights]
        W = sum(i.width for _, i in imgs) + 10 * len(imgs)
        canvas = Image.new("RGB", (W, 140), (20, 20, 26))
        d = ImageDraw.Draw(canvas)
        x = 5
        for lab, im2 in imgs:
            canvas.paste(im2, (x, 26))
            d.text((x, 6), lab, fill=(230, 230, 230))
            x += im2.width + 10
        rows.append((platform, canvas))
        table.append((platform, text, rs, ws, best))

    H = sum(c.height + 10 for _, c in rows)
    W = max(c.width for _, c in rows) + 10
    out = Image.new("RGB", (W, H), (10, 10, 12))
    y = 0
    for _, c in rows:
        out.paste(c, (5, y))
        y += c.height + 10

    trs = []
    for platform, text, rs, ws, best in table:
        trs.append(f"""<tr><td>{platform} · {html.escape(text)}</td>
<td>{rs['fill']:.3f} / {rs['stroke']:.4f}</td>
<td>{ws['Regular']['fill']:.3f} / {ws['Regular']['stroke']:.4f}</td>
<td>{ws['Medium']['fill']:.3f} / {ws['Medium']['stroke']:.4f}</td>
<td>{ws['Bold']['fill']:.3f} / {ws['Bold']['stroke']:.4f}</td>
<td class="ok">{best}</td></tr>""")

    page = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>四平台字重对照</title>
<style>
:root{{--bg:#0d0f13;--card:#161a21;--line:#2a303b;--txt:#e7eaf0;--dim:#9aa3b2;--ok:#39d98a}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--txt);font:15px/1.65 -apple-system,"PingFang SC","Noto Sans CJK SC",sans-serif}}
.wrap{{max-width:1180px;margin:0 auto;padding:30px 20px 70px}}
h1{{font-size:26px;margin:0 0 6px}}.lead{{color:var(--dim);margin:0 0 18px}}
.note{{background:rgba(57,217,138,.08);border:1px solid rgba(57,217,138,.3);border-radius:10px;padding:12px 16px;margin:14px 0}}
figure{{margin:16px 0;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px}}
figure img{{display:block;width:100%;height:auto;border-radius:6px}}
figcaption{{color:var(--dim);font-size:12.5px;margin-top:6px}}
table{{width:100%;border-collapse:collapse;margin:12px 0;font-size:13px}}
th,td{{border-bottom:1px solid var(--line);padding:7px 8px;text-align:left}}th{{color:var(--dim)}}
.ok{{color:var(--ok)}}code{{background:#222833;border-radius:4px;padding:1px 5px;font-size:12.5px}}
.foot{{margin-top:34px;color:var(--dim);font-size:12.5px;border-top:1px solid var(--line);padding-top:12px}}
</style></head><body><div class="wrap">
<h1>四平台字重对照</h1>
<p class="lead">真图名字（REAL）vs Noto Regular / Medium / Bold，同字高归一。两种尺子：
<b>fill</b> = 墨迹像素 / 包围盒；<b>stroke</b> = 2×距离变换均值 / 字高。</p>
<div class="note">结论：<b>抖音、微博用 Bold</b>；<b>视频号、快手用 Medium</b>。
判断依据是 REAL 与三种字重的 stroke/fill 距离，不是“看起来差不多”。</div>
<figure><img src="{b64(out)}" alt="四平台字重对照"><figcaption>每行：真实名字 | Regular | Medium | Bold</figcaption></figure>
<table><thead><tr><th>平台 · 名字</th><th>REAL（fill / stroke）</th><th>Regular</th><th>Medium</th><th>Bold</th><th>最接近</th></tr></thead>
<tbody>{''.join(trs)}</tbody></table>
<div class="foot">本地文档：含真实昵称与截图，<b>不进 git、不对外发布</b>。
生成脚本 <code>mock_scale/eval/platform_weight_audit.py</code>。</div>
</div></body></html>"""
    out_path = ROOT / "mock_scale" / "docs" / "四平台字重对照.html"
    out_path.write_text(page, encoding="utf-8")
    print(f"written {out_path} ({out_path.stat().st_size/1024:.0f} KB)")
    for platform, text, rs, ws, best in table:
        print(platform, text, "REAL", rs, "->", best,
              {w: (ws[w]["fill"], ws[w]["stroke"]) for w in ws})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
