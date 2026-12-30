"""Shared studio-grade minimalist HUD & typography helpers for 3D Shorts overlays.

Replaces heavy cartoon solid-color pill badges with crisp editorial typography,
tracked uppercase eyebrows, soft blurred drop shadows, translucent frosted-glass
accent bars, and slim segmented progress indicators that stay inside YouTube
Shorts & TikTok safe zones (1080x1920).
"""
from __future__ import annotations

import functools
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
FONT_BLACK = FONTS_DIR / "InterDisplay-Black.otf"
FONT_EXTRABOLD = FONTS_DIR / "Inter-ExtraBold.otf"
FONT_BOLD = FONTS_DIR / "Inter-Bold.otf"
FONT_SEMIBOLD = FONTS_DIR / "Inter-SemiBold.otf"


@functools.lru_cache(maxsize=64)
def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    path = {
        "black": FONT_BLACK,
        "extrabold": FONT_EXTRABOLD,
        "bold": FONT_BOLD,
        "semibold": FONT_SEMIBOLD,
    }.get(weight, FONT_BOLD)
    return ImageFont.truetype(str(path), size)


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def ease_out_cubic(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return 1.0 - (1.0 - u) ** 3


def tracked_width(draw: ImageDraw.ImageDraw, text: str, fnt, tracking: float) -> float:
    if not text:
        return 0.0
    total = sum(draw.textlength(ch, font=fnt) for ch in text)
    return total + tracking * max(0, len(text) - 1)


def _composite(dst: Image.Image, src: Image.Image, pos: tuple[int, int]):
    """Alpha-composite RGBA `src` onto either RGB or RGBA `dst` at `pos`."""
    if dst.mode == "RGBA":
        dst.alpha_composite(src, pos)
    else:
        dst.paste(src, pos, src)


def draw_tracked_text(
    img: Image.Image,
    cx: float,
    cy: float,
    text: str,
    fnt,
    fill: tuple[int, int, int, int],
    tracking: float = 3.0,
    shadow_alpha: int = 110,
    shadow_blur: float = 5.0,
    shadow_dy: int = 3,
):
    """Draw centered uppercase tracked text with a smooth soft drop shadow."""
    if not text:
        return
    tmp_d = ImageDraw.Draw(img, "RGBA")
    tw = tracked_width(tmp_d, text, fnt, tracking)
    pad = int(shadow_blur * 3 + 24)
    w_box = int(tw + pad * 2)
    h_box = int(fnt.size * 2 + pad * 2)
    x_orig = int(cx - w_box / 2)
    y_orig = int(cy - h_box / 2)

    if shadow_alpha > 0:
        sh = Image.new("RGBA", (w_box, h_box), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh, "RGBA")
        x = pad
        for ch in text:
            sd.text((x, h_box / 2 + shadow_dy), ch, font=fnt, fill=(0, 0, 0, shadow_alpha), anchor="lm")
            x += tmp_d.textlength(ch, font=fnt) + tracking
        sh = sh.filter(ImageFilter.GaussianBlur(radius=shadow_blur))
        _composite(img, sh, (x_orig, y_orig))

    d = ImageDraw.Draw(img, "RGBA")
    x = cx - tw / 2
    for ch in text:
        d.text((x, cy), ch, font=fnt, fill=fill, anchor="lm")
        x += d.textlength(ch, font=fnt) + tracking


def draw_soft_text(
    img: Image.Image,
    cx: float,
    cy: float,
    text: str,
    fnt,
    fill: tuple[int, int, int, int],
    shadow_alpha: int = 125,
    shadow_blur: float = 7.0,
    shadow_dy: int = 5,
    outline: tuple[int, int, int, int] | None = None,
):
    """Draw crisp centered display text with a soft studio drop shadow."""
    if not text:
        return
    tmp_d = ImageDraw.Draw(img, "RGBA")
    tw = tmp_d.textlength(text, font=fnt)
    pad = int(shadow_blur * 3 + 28)
    w_box = int(tw + pad * 2)
    h_box = int(fnt.size * 2 + pad * 2)
    x_orig = int(cx - w_box / 2)
    y_orig = int(cy - h_box / 2)

    if shadow_alpha > 0:
        sh = Image.new("RGBA", (w_box, h_box), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh, "RGBA")
        sd.text((w_box / 2, h_box / 2 + shadow_dy), text, font=fnt, fill=(0, 0, 0, shadow_alpha), anchor="mm")
        sh = sh.filter(ImageFilter.GaussianBlur(radius=shadow_blur))
        _composite(img, sh, (x_orig, y_orig))

    d = ImageDraw.Draw(img, "RGBA")
    if outline:
        d.text((cx, cy), text, font=fnt, fill=fill, anchor="mm", stroke_width=2, stroke_fill=outline)
    else:
        d.text((cx, cy), text, font=fnt, fill=fill, anchor="mm")


def draw_glass_pill(
    img: Image.Image,
    cx: float,
    cy: float,
    text: str,
    fnt,
    accent: tuple[int, int, int] = (56, 189, 248),
    dark_bg: bool = True,
    alpha: float = 1.0,
    dot: bool = True,
    pad_x: int = 32,
    height: int = 56,
    uppercase: bool = False,
    tracking: float = 1.5,
):
    """Sleek frosted-glass pill with a crisp colored accent dot & 1.5px hairline specular border."""
    if not text or alpha <= 0.02:
        return
    txt = text.upper() if uppercase else text
    d0 = ImageDraw.Draw(img, "RGBA")
    tw = tracked_width(d0, txt, fnt, tracking) if tracking > 0 else d0.textlength(txt, font=fnt)
    dot_space = 26 if dot else 0
    pw = int(tw + pad_x * 2 + dot_space)
    ph = int(height)
    rad = ph // 2

    pad = 22
    layer = Image.new("RGBA", (pw + pad * 2, ph + pad * 2), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer, "RGBA")

    # Soft ambient drop shadow
    ld.rounded_rectangle(
        (pad, pad + 6, pad + pw, pad + ph + 6),
        radius=rad,
        fill=(0, 0, 0, int(92 * alpha)),
    )
    layer = layer.filter(ImageFilter.GaussianBlur(radius=7.0))

    # Crisp frosted glass surface
    glass = Image.new("RGBA", (pw + pad * 2, ph + pad * 2), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glass, "RGBA")
    if dark_bg:
        fill_col = (14, 17, 24, int(172 * alpha))
        rim_col = (255, 255, 255, int(62 * alpha))
        txt_col = (248, 250, 255, int(252 * alpha))
    else:
        fill_col = (252, 253, 255, int(196 * alpha))
        rim_col = (20, 24, 34, int(36 * alpha))
        txt_col = (18, 22, 32, int(252 * alpha))

    gd.rounded_rectangle((pad, pad, pad + pw, pad + ph), radius=rad, fill=fill_col, outline=rim_col, width=2)

    # Colored accent dot
    tx_start = pad + pad_x
    if dot:
        r_dot = 7
        dx = pad + pad_x + r_dot
        dy = pad + ph / 2
        gd.ellipse((dx - r_dot - 3, dy - r_dot - 3, dx + r_dot + 3, dy + r_dot + 3),
                   fill=(accent[0], accent[1], accent[2], int(75 * alpha)))
        gd.ellipse((dx - r_dot, dy - r_dot, dx + r_dot, dy + r_dot),
                   fill=(accent[0], accent[1], accent[2], int(255 * alpha)))
        tx_start += dot_space

    if tracking > 0:
        x = tx_start
        for ch in txt:
            gd.text((x, pad + ph / 2), ch, font=fnt, fill=txt_col, anchor="lm")
            x += d0.textlength(ch, font=fnt) + tracking
    else:
        gd.text((tx_start, pad + ph / 2), txt, font=fnt, fill=txt_col, anchor="lm")

    layer.alpha_composite(glass)
    _composite(img, layer, (int(cx - (pw + pad * 2) / 2), int(cy - (ph + pad * 2) / 2)))


def draw_segmented_progress(
    img: Image.Image,
    cx: float,
    cy: float,
    current: int,
    total: int,
    accent: tuple[int, int, int] = (255, 255, 255),
    dark_bg: bool = True,
    width: int = 300,
    height: int = 6,
    gap: int = 10,
    fill_frac: float | None = None,
):
    """Slim editorial segmented progress bar (or continuous bar if total == 1)."""
    if total <= 0:
        return
    d = ImageDraw.Draw(img, "RGBA")
    x0 = cx - width / 2
    y0 = cy - height / 2
    y1 = cy + height / 2
    inactive = (255, 255, 255, 58) if dark_bg else (22, 26, 36, 48)
    done_col = (accent[0], accent[1], accent[2], 235)
    done_past = (255, 255, 255, 185) if dark_bg else (22, 26, 36, 165)

    if total == 1 and fill_frac is not None:
        d.rounded_rectangle((x0, y0, x0 + width, y1), radius=height // 2, fill=inactive)
        fw = max(height, int(width * max(0.0, min(1.0, fill_frac))))
        d.rounded_rectangle((x0, y0, x0 + fw, y1), radius=height // 2, fill=done_col)
        return

    seg_w = (width - gap * (total - 1)) / total
    for k in range(total):
        sx0 = x0 + k * (seg_w + gap)
        sx1 = sx0 + seg_w
        if k < current:
            col = done_past
        elif k == current:
            col = done_col
        else:
            col = inactive
        d.rounded_rectangle((sx0, y0, sx1, y1), radius=height // 2, fill=col)


def draw_studio_header(
    img: Image.Image,
    eyebrow: str,
    title: str,
    meta_text: str = "",
    accent: tuple[int, int, int] = (245, 194, 24),
    light_text: bool = True,
    step: int | None = None,
    total: int | None = None,
    fill_frac: float | None = None,
    y_top: int = 166,
    title_size: int = 86,
):
    """Minimalist top-center editorial header matching top viral 3D simulation channels."""
    W = img.width
    cx = W / 2
    fg_main = (250, 251, 255, 252) if light_text else (20, 23, 32, 250)
    fg_eye = (238, 242, 250, 192) if light_text else (28, 32, 44, 162)
    sh_a = 128 if light_text else 35

    # 1. Tracked subtle eyebrow
    if eyebrow:
        draw_tracked_text(
            img, cx, y_top, eyebrow.upper(),
            font("semibold", 26), fg_eye,
            tracking=5.5, shadow_alpha=sh_a, shadow_blur=4.0, shadow_dy=2,
        )

    # 2. Hero title (auto-shrink slightly if long)
    ts = title_size
    d0 = ImageDraw.Draw(img, "RGBA")
    while ts > 52 and d0.textlength(title, font=font("black", ts)) > W - 140:
        ts -= 4
    draw_soft_text(
        img, cx, y_top + 68, title,
        font("black", ts), fg_main,
        shadow_alpha=145 if light_text else 42, shadow_blur=8.0, shadow_dy=5,
    )

    # 3. Optional frosted glass metadata chip (e.g. "#0025 · ELECTRIC" or "GLASS BRIDGE")
    cur_y = y_top + 142
    if meta_text:
        draw_glass_pill(
            img, cx, cur_y, meta_text,
            font("bold", 26), accent=accent, dark_bg=light_text,
            alpha=1.0, dot=True, pad_x=26, height=48, uppercase=True, tracking=2.0,
        )
        cur_y += 46

    # 4. Slim hairline progress indicator
    if total is not None and total > 1 and step is not None:
        draw_segmented_progress(
            img, cx, cur_y + 4, step, total,
            accent=accent, dark_bg=light_text, width=260, height=5, gap=8,
        )
    elif fill_frac is not None:
        draw_segmented_progress(
            img, cx, cur_y + 4, 0, 1,
            accent=accent, dark_bg=light_text, width=300, height=6, fill_frac=fill_frac,
        )


def draw_verdict_toast(
    img: Image.Image,
    text: str,
    accent: tuple[int, int, int],
    pop: float,
    dark_bg: bool = True,
    y: int = 1585,
):
    """Smooth slide-up frosted glass toast for action/verdict reveals."""
    if not text or pop <= 0.01:
        return
    p = ease_out_cubic(pop)
    dy = int((1.0 - p) * 26)
    draw_glass_pill(
        img, img.width / 2, y + dy, text,
        font("extrabold", 38), accent=accent, dark_bg=dark_bg,
        alpha=p, dot=True, pad_x=38, height=68, uppercase=True, tracking=2.5,
    )


def draw_watermark(img: Image.Image, handle: str = "@Sim-labz", light_text: bool = True, y: int = 1726):
    fg = (255, 255, 255, 118) if light_text else (24, 28, 38, 108)
    draw_tracked_text(
        img, img.width / 2, y, handle,
        font("semibold", 24), fg,
        tracking=2.0, shadow_alpha=70 if light_text else 0, shadow_blur=3.0, shadow_dy=2,
    )
