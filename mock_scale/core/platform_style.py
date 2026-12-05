"""平台外观档案：字体（文件 / face / 宽度校准）与名字/正文标准色。

**为什么单独一层。** 定位与几何已经按平台收在 :mod:`platforms`；剩下两件影响观感
的事——**字形宽度**和**颜色**——过去是所有平台共用一套：

* 字体固定 ``NotoSansCJK-Medium.ttc · face 2``（2026-12-05 用户反馈真图更粗后，
  默认字重改为 ``Bold``），同字高下与真实平台字形的宽度比
  因采集设备而异（2026-12-05 实测：抖音 1.128 / 视频号 1.005 / 快手 1.057 /
  微博 1.169）。只缩字号会把字高一起改掉，所以按平台给**字体档案**（优先真实
  平台字体，找不到就回退 Noto 并在报告里说明，不假装）。
* 颜色过去按「墨迹最亮 25% 的均值」取，emoji / 绿框 / JPEG 色偏都会混进来。
  这里放各平台的名字、正文标准色，取色时只做 **ΔE ≤ 6 的吸附**——用户自己的
  等级色 / VIP 色离标准色远，原样保留。

字体文件**不进 git**：有授权的字体放 ``~/.local/share/fonts/platform/``，
配置里写路径；没有就回退 Noto。``WIDTH_SCALE`` 只在启用回退字体时用来做
**横向校准**（保字高、调字宽），不会伪造平台的字形轮廓。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# --------------------------------------------------------------------------
# 标准色（2026-12-05 从四个平台真实交付图量出来的众数）
# --------------------------------------------------------------------------

WHITE = (255, 255, 255)

PLATFORM_COLORS: dict[str, dict[str, tuple[int, int, int]]] = {
    "douyin": {"name": (170, 222, 240), "body": WHITE},
    # 视频号在 batch_body / supplement 里用 generic（网页版）这个 key。
    "wechat_channels": {"name": (137, 140, 145), "body": WHITE},
    "generic": {"name": (137, 140, 145), "body": WHITE},
    "kuaishou_app": {"name": (237, 214, 162), "body": WHITE},
    "weibo": {"name": (188, 188, 188), "body": WHITE},
}

# 吸附阈值（CIE76 ΔE）。只吸「明显是同一个标准色但被压缩噪声带偏」的样本；
# 超过它的当作用户自己的颜色（等级 / VIP / 主题色），原样保留。
SNAP_MAX_DELTA_E: float = 6.0


# --------------------------------------------------------------------------
# 字体档案
# --------------------------------------------------------------------------

FONT_ROOT = Path(os.environ.get("PLATFORM_FONT_DIR", "~/.local/share/fonts/platform")).expanduser()

# 回退字体目录（按 profile.weight 选文件）：2026-12-05 按平台实测——
# 抖音/微博偏粗（Bold），视频号/快手居中（Medium）。
FALLBACK_FONT_DIR = "/usr/share/fonts/opentype/noto"
FALLBACK_FACE = 2


def fallback_font_path(weight: str) -> str:
    return f"{FALLBACK_FONT_DIR}/NotoSansCJK-{weight}.ttc"


@dataclass(frozen=True)
class FontProfile:
    """一个平台的字体档案。

    Attributes:
        key:          平台标识。
        candidates:   候选字体文件，按优先级；都必须是**本机存在**的路径。
        face_index:   ``.ttc`` 里的 face 序号（SC = 2）。
        weight:       **回退 Noto 时**用的字重（Regular / Medium / Bold）。
                      平台字体存在时不改它的字重——真实平台字体本身已经对。
        width_scale:  回退字体下的**横向校准**系数（真实宽度 ÷ Noto 宽度）。
                      1.0 = 不校准；只在回退字体时使用。
        note:         给人看的说明（报告里原样打出来）。
    """

    key: str
    candidates: tuple[str, ...]
    face_index: int = FALLBACK_FACE
    weight: str = "Medium"
    width_scale: float = 1.0
    note: str = ""


FONT_PROFILES: dict[str, FontProfile] = {
    "douyin": FontProfile(
        key="douyin",
        candidates=(
            str(FONT_ROOT / "PingFang.ttc"),
            str(FONT_ROOT / "DouyinSansBold.ttf"),
            str(FONT_ROOT / "DouyinSans.ttf"),
        ),
        face_index=FALLBACK_FACE,
        weight="Bold",
        # 2026-12-05 四个平台同字高实测：抖音 Noto 比真实宽 12.8%。
        width_scale=1.0 / 1.128,
        note="iOS 采集；优先苹方/抖音美好体，缺失时回退 Noto 并横向校准 0.887",
    ),
    "wechat_channels": FontProfile(
        key="wechat_channels",
        candidates=(
            str(FONT_ROOT / "PingFang.ttc"),
            str(FONT_ROOT / "NotoSansSC-Regular.otf"),
        ),
        face_index=FALLBACK_FACE,
        weight="Medium",
        width_scale=1.0 / 1.005,
        note="系统黑体接近 Noto；宽度比 1.005，回退时几乎不用校准",
    ),
    "generic": FontProfile(
        key="generic",
        candidates=(
            str(FONT_ROOT / "PingFang.ttc"),
            str(FONT_ROOT / "NotoSansSC-Regular.otf"),
        ),
        face_index=FALLBACK_FACE,
        weight="Medium",
        width_scale=1.0 / 1.005,
        note="网页版/未知平台，与视频号同档",
    ),
    "kuaishou_app": FontProfile(
        key="kuaishou_app",
        candidates=(
            str(FONT_ROOT / "HarmonyOS_Sans_SC_Regular.ttf"),
            str(FONT_ROOT / "MiSans-Regular.ttf"),
            str(FONT_ROOT / "NotoSansSC-Regular.otf"),
        ),
        face_index=FALLBACK_FACE,
        weight="Medium",
        width_scale=1.0 / 1.057,
        note="Android 采集；优先 HarmonyOS Sans / MiSans，缺失时回退 Noto 并横向校准 0.946",
    ),
    "weibo": FontProfile(
        key="weibo",
        candidates=(
            str(FONT_ROOT / "PingFang.ttc"),
            str(FONT_ROOT / "NotoSansSC-Regular.otf"),
        ),
        face_index=FALLBACK_FACE,
        weight="Bold",
        width_scale=1.0 / 1.169,
        note="iOS 采集；优先苹方，缺失时回退 Noto 并横向校准 0.855",
    ),
}


def font_profile_for(platform: Optional[str]) -> FontProfile:
    """取平台字体档案；认不出时用 Noto 原样（不缩放）。"""
    return FONT_PROFILES.get(str(platform or ""), FontProfile(
        key="unknown",
        candidates=(),
        face_index=FALLBACK_FACE,
        weight="Medium",
        width_scale=1.0,
        note="未配置平台字体，回退 Noto Medium 原样",
    ))


def resolve_font_file(profile: FontProfile) -> tuple[str, int, bool]:
    """挑第一个真实存在的字体文件。

    Returns:
        ``(路径, face 序号, 是否回退到 Noto)``。没有平台字体时按 ``profile.weight``
        返回对应的 Noto 文件并标记回退。
    """
    for path in profile.candidates:
        if Path(path).is_file():
            return path, profile.face_index, False
    return fallback_font_path(profile.weight), FALLBACK_FACE, True


# --------------------------------------------------------------------------
# 颜色：ΔE 吸附
# --------------------------------------------------------------------------


def _srgb_to_lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    """sRGB → CIE L*a*b*（D65）。只用于 ΔE 判断，不追求色彩管理精度。"""
    def lin(c: float) -> float:
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(float(v)) for v in rgb)
    x = r * 0.4124 + g * 0.3576 + b * 0.1805
    y = r * 0.2126 + g * 0.7152 + b * 0.0722
    z = r * 0.0193 + g * 0.1192 + b * 0.9505
    x /= 0.95047
    z /= 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    """CIE76 色差（ΔE*ab）。"""
    la, aa, ba = _srgb_to_lab(a)
    lb, ab, bb = _srgb_to_lab(b)
    return ((la - lb) ** 2 + (aa - ab) ** 2 + (ba - bb) ** 2) ** 0.5


def snap_color(
    color: tuple[int, int, int],
    platform: Optional[str],
    slot: str,
) -> tuple[int, int, int]:
    """把接近平台标准色的测量值吸附到标准值。

    Args:
        color:    量到的 RGB。
        platform: 平台键（``douyin`` / ``generic`` / ``kuaishou_app`` / ``weibo``…）。
        slot:     ``name`` 或 ``body``。

    Returns:
        吸附后的颜色；ΔE > :data:`SNAP_MAX_DELTA_E` 或平台没有标准色时原样返回。
    """
    palette = PLATFORM_COLORS.get(str(platform or ""))
    if not palette:
        return color
    target = palette.get(slot)
    if target is None:
        return color
    if delta_e(color, target) <= SNAP_MAX_DELTA_E:
        return target
    return color


def describe(platform: Optional[str]) -> str:
    """一行说明：用哪个字体、字重、是否回退、宽度校准多少。"""
    profile = font_profile_for(platform)
    path, face, fallback = resolve_font_file(profile)
    scale = profile.width_scale if fallback else 1.0
    return (f"字体档案 {profile.key}：{Path(path).name} · face {face} · 字重 {profile.weight}"
            f"{'（回退 Noto）' if fallback else ''} · 横向校准 {scale:.3f}")
