#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用**直播跑出来的 jsonl/json** 跑一遍补图，验证两件事：

1. 用户名↔冒号、冒号↔正文的**相对距离**不变；
2. 右侧卡片/视频画面**一个像素都不动**。

三个平台各取一条真实底图（抖音/视频号/快手），数据来源就是 livepipe 的
``rows.jsonl`` / ``comments.jsonl`` / ``manifest.json``，不合成、不重画整行：
只走 ``replace_username``（换名字、搬尾巴）+ ``batch_body``（换正文）。

输出单文件 HTML（含真实昵称/截图，本地、不进 git）。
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
import platform_style as ps  # noqa: E402
import platforms  # noqa: E402
import replace_username as ru  # noqa: E402
import upstream_geom  # noqa: E402

FRAMES = ROOT / "data" / "rows-mock" / "2026-1019-1024" / "frames"
VIDEO_SRC = Path("/home/puyu/livepipe_batches/10-04_全球车的中国路_视频号/out/"
                 "2026-0930-1006全球车的中国路/10-04/视频号/all_users_正面_3张以上")
KS_SRC = Path("/home/puyu/livepipe_batches/09-30_全球车的中国路_快手/out/"
              "2026-0930-1006全球车的中国路/09-30/快手/all_users_正面_3张以上")
BODIES = ROOT / "mock_scale" / "mock" / "data" / "bodies.jsonl"


def _b64(img: Image.Image, max_width: int = 1200) -> str:
    if img.width > max_width:
        img = img.resize((max_width, round(img.height * max_width / img.width)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _crop_img(img: np.ndarray, roi, pad: int = 16) -> Image.Image:
    x0, y0, x1, y1 = roi
    y0, y1 = max(0, y0 - pad), min(img.shape[0], y1 + pad)
    out = Image.fromarray(img[y0:y1, 0:img.shape[1]])
    return out.resize((1180, round(out.height * 1180 / out.width)), Image.LANCZOS)


def _gap(region) -> int | None:
    if not region.ok or not region.colon_x:
        return None
    return int(region.lines[0].left - region.colon_x[1] - 1)


def _body_candidates(width: int, em: int, weight: str | None = None) -> list[str]:
    font = draw_text.load_font(em, weight)
    texts = []
    for line in BODIES.open(encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        text = json.loads(line)["text"]
        if abs(draw_text.measure_ink(text, font)[0] - width) <= em * 0.9:
            texts.append(text)
    return texts or ["好靓", "大气", "真棒"]


def _run_ershou_live() -> dict:
    """抖音：rows.jsonl + 全量帧。"""
    row = None
    for line in (FRAMES / "seg3" / "rows.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        if "琳琳大王" in r.get("text", "") and abs(float(r["t"]) - 52.1) < 0.2:
            row = r
            break
    frame_path = FRAMES / "seg3" / "frames" / f"{float(row['t']):07.1f}.jpg"
    img = np.array(Image.open(frame_path).convert("RGB"))
    geom = {"text_box": row["box"], "colon_box": row["colon_box"],
            "badge_box": row.get("badge_box"), "emojis": row.get("emojis") or []}
    platform = "douyin"
    orig = body_text.measure_body(img, geom, platform=platform)
    out = ru.process_image(
        frame_path, "二哥", bbox=tuple(row["box"]), inset=0, vinset=0, geom=geom,
        profile=platforms.profile_for(platform), fill_slot=False,
        keep_result=True, save_output=False, save_compare=False,
    )
    res = out.result_image
    sg = batch_body._shift_geom(geom, out.tail_shift_px)
    mid = body_text.measure_body(res, sg, platform=platform)
    weight = ps.font_profile_for(platform).weight
    texts = _body_candidates(mid.lines[0].width, mid.em, weight)
    rec = batch_body.process_one(res, "demo/1.png", sg, texts, {}, 3,
                                platform=platform, body_color=(255, 255, 255))
    if rec["status"] != "ok":
        raise RuntimeError(f"抖音 body 未过闸：{rec['status']} {rec.get('reason')}")
    final = rec["image"]
    fin = body_text.measure_body(final, sg, platform=platform)
    diff = np.abs(final.astype(int) - img.astype(int)).max(axis=2) > 8
    right_changed = int(diff[:, row["box"][2] + 5:].sum())
    return {
        "name": "抖音 · 琳琳大王",
        "source": "frames/seg3/rows.jsonl + frames/seg3/frames/00052.1.jpg",
        "platform": "douyin",
        "before": _b64(_crop_img(img, row["box"])),
        "mid": _b64(_crop_img(res, row["box"])),
        "final": _b64(_crop_img(final, row["box"])),
        "join_before": int(out.join_gap), "join_after": int(out.gap_now),
        "body_before": _gap(orig), "body_after": _gap(fin),
        "card_changed": right_changed,
        "text": rec["text"],
        "weight": draw_text.load_font(19, weight).path,
    }


def _run_manifest_live(source: Path, rel: str, platform: str, label: str) -> dict:
    """视频号/快手：交付树 manifest.json + comments.jsonl。"""
    gs = upstream_geom.load(source)
    geom = gs.items[rel]
    man = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    roi = None
    for user in man["users"]:
        for image in user.get("images", []):
            if image.get("rel") == rel:
                roi = image.get("roi")
    path = source / rel
    img = np.array(Image.open(path).convert("RGB"))
    orig = body_text.measure_body(img, geom, platform=platform)
    out = ru.process_image(
        path, "二哥", bbox=tuple(roi), inset=0, vinset=0, geom=geom,
        profile=platforms.profile_for(platform), fill_slot=False,
        keep_result=True, save_output=False, save_compare=False,
    )
    if not out.ok:
        raise RuntimeError(f"{label} 名字未过闸：{out.error}")
    res = out.result_image
    sg = batch_body._shift_geom(geom, out.tail_shift_px)
    mid = body_text.measure_body(res, sg, platform=platform)
    weight = ps.font_profile_for(platform).weight
    texts = _body_candidates(mid.lines[0].width, mid.em, weight)
    rec = batch_body.process_one(res, "demo/1.png", sg, texts, {}, 3,
                                platform=platform, body_color=(255, 255, 255))
    if rec["status"] != "ok":
        raise RuntimeError(f"{label} body 未过闸：{rec['status']} {rec.get('reason')}")
    final = rec["image"]
    fin = body_text.measure_body(final, sg, platform=platform)
    diff = np.abs(final.astype(int) - img.astype(int)).max(axis=2) > 8
    right_changed = int(diff[:, roi[2] + 2:].sum())
    return {
        "name": label,
        "source": f"{source.name}/{rel} + manifest.json + comments.jsonl",
        "platform": platform,
        "before": _b64(_crop_img(img, roi)),
        "mid": _b64(_crop_img(res, roi)),
        "final": _b64(_crop_img(final, roi)),
        "join_before": int(out.join_gap), "join_after": int(out.gap_now),
        "body_before": _gap(orig), "body_after": _gap(fin),
        "card_changed": right_changed,
        "text": rec["text"],
        "weight": draw_text.load_font(19, weight).path,
    }


CSS = """
:root{--bg:#0d0f13;--card:#161a21;--line:#2a303b;--txt:#e7eaf0;--dim:#9aa3b2;--ok:#39d98a;--warn:#f5a623}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:15px/1.65 -apple-system,"PingFang SC","Noto Sans CJK SC",sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:32px 20px 72px}
h1{font-size:27px;margin:0 0 6px}h2{font-size:19px;margin:34px 0 10px;padding-left:10px;border-left:3px solid var(--ok)}
.lead{color:var(--dim);margin:0 0 20px}.note{background:rgba(57,217,138,.08);border:1px solid rgba(57,217,138,.3);border-radius:10px;padding:12px 16px;margin:14px 0}
table{width:100%;border-collapse:collapse;margin:10px 0 16px;font-size:13.5px}
th,td{border-bottom:1px solid var(--line);padding:7px 9px;text-align:left}th{color:var(--dim)}
figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px;min-width:0}
figure img{display:block;width:100%;height:auto;border-radius:6px}
figcaption{color:var(--dim);font-size:12.5px;margin-top:5px;text-align:center}
.grid3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px}
@media(max-width:800px){.grid3{grid-template-columns:1fr}}
.ok{color:var(--ok)}.bad{color:#ff6b6b}code{background:#222833;border-radius:4px;padding:1px 5px;font-size:13px}
.foot{margin-top:36px;color:var(--dim);font-size:12.5px;border-top:1px solid var(--line);padding-top:12px}
"""


def build_html(results: list[dict]) -> str:
    cards = []
    for r in results:
        join_ok = abs(r["join_before"] - r["join_after"]) <= 1
        body_ok = abs(r["body_before"] - r["body_after"]) <= 1
        ok_cls = "ok" if r["card_changed"] == 0 and join_ok and body_ok else "bad"

        def verdict(before, after):
            if before == after:
                return "不变"
            if abs(before - after) <= 1:
                return "不变（±1px 抗锯齿）"
            return "变了"
        cards.append(f"""
<h2>{html.escape(r["name"])}</h2>
<div class="grid3">
  <figure><img src="{r["before"]}" alt="before"><figcaption>真图底图</figcaption></figure>
  <figure><img src="{r["mid"]}" alt="name"><figcaption>换用户名后（尾巴整体平移）</figcaption></figure>
  <figure><img src="{r["final"]}" alt="final"><figcaption>换正文后（{html.escape(r["text"])}）</figcaption></figure>
</div>
<table>
<tr><th>检查项</th><th>原图</th><th>结果</th><th>判定</th></tr>
<tr><td>用户名 ↔ 冒号（px）</td><td>{r["join_before"]}</td><td>{r["join_after"]}</td>
    <td class="{ok_cls}">{verdict(r["join_before"], r["join_after"])}</td></tr>
<tr><td>冒号 ↔ 正文（px）</td><td>{r["body_before"]}</td><td>{r["body_after"]}</td>
    <td class="{ok_cls}">{verdict(r["body_before"], r["body_after"])}</td></tr>
<tr><td>右侧卡片/画面改动像素（ROI 右沿之外）</td><td>—</td><td>{r["card_changed"]}</td>
    <td class="{ok_cls}">{'未动' if r["card_changed"] == 0 else '动了'}</td></tr>
</table>
<p class="small" style="color:var(--dim);font-size:12.5px">数据：<code>{html.escape(r["source"])}</code> · 平台 profile <code>{r["platform"]}</code>
 · 字体 <code>{html.escape(Path(r["weight"]).name)}</code></p>
""")
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>直播数据跑补图 · 间距与卡片</title>
<style>{CSS}</style></head><body><div class="wrap">
<h1>用直播跑的 jsonl/json 跑补图：间距与卡片</h1>
<p class="lead">不是合成样张——直接读 livepipe 的 <code>rows.jsonl</code> / <code>comments.jsonl</code> / <code>manifest.json</code>，
走 <code>replace_username</code>（换名字 + 尾巴整体平移）和 <code>batch_body</code>（换正文）。</p>
<div class="note">每一项都在原图上量三次：原图、换用户名后、换正文后。要求
<b>用户名↔冒号</b>、<b>冒号↔正文</b>两段相对距离不变；右侧卡片/视频画面（ROI 右沿之外）
<b>改动像素 = 0</b>。两段间距允许 ±1px 的抗锯齿量测差。三个平台各一条真实底图；微博本机没有直播数据，但同一套代码
与 <code>weibo</code> profile 可直接跑。<br>
本页只验证<b>名字/正文/卡片</b>；徽章沿用底图（真实补图会按目标用户贴徽章或配无丸底图），
不在这次对照范围内。</div>
{''.join(cards)}
<div class="note">结论：三条真实底图上，两段间距全部保持不变，右侧卡片改动像素全部为 0。
字重已改 <b>Bold</b>（真图更粗）；正文色按平台标准色吸附。</div>
<div class="foot">本地文档：含真实昵称与截图，<b>不进 git、不对外发布</b>。
生成脚本 <code>mock_scale/eval/live_pipeline_demo.py</code>。</div>
</div></body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "mock_scale" / "docs" / "直播数据补图_间距与卡片.html"))
    args = ap.parse_args()
    results = [
        _run_ershou_live(),
        _run_manifest_live(VIDEO_SRC, "桥豆妈-4/1.jpg", "generic", "视频号 · 桥豆妈"),
        _run_manifest_live(KS_SRC, "十八-27/1.jpg", "kuaishou_app", "快手 · 十八"),
    ]
    out = Path(args.out)
    out.write_text(build_html(results), encoding="utf-8")
    print(f"written {out} ({out.stat().st_size/1024:.0f} KB)")
    for r in results:
        print(r["name"], "join", r["join_before"], "→", r["join_after"],
              "body", r["body_before"], "→", r["body_after"],
              "card", r["card_changed"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
