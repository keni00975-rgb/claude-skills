#!/usr/bin/env python3
"""reels-studio renderer: turns a scene spec (JSON) into a vertical 1080x1920 MP4.

Usage:
  python render.py spec.json out.mp4            # full render (video + audio)
  python render.py spec.json out.png --still 2.5 # one frame at t=2.5s (fast preview)
  python render.py spec.json sheet.png --sheet   # contact sheet: one frame per scene
  python render.py spec.json out.mp4 --fps 15    # quicker draft

Needs: Python 3.9+, Pillow, numpy, ffmpeg/ffprobe on PATH. No network needed
(fonts are fetched from the Google Fonts GitHub repo once if available; system
fonts are used otherwise). See references/spec.md for the spec format.
"""
import argparse, json, math, os, random, re, shutil, subprocess, sys, urllib.request
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
CAPTION_Y = 1470          # caption line centre (stays above the Reels/TikTok bottom UI)
CONTENT_TOP, CONTENT_BOTTOM = 250, 1330

# ---------------------------------------------------------------- themes
THEMES = {
    # paper / cut-out looks
    "kraft":  dict(bg="#E8D9BE", bg2="#DCC9A6", ink="#2A2420", surface="#FBF6EA",
                   accents=["#D9573B", "#2F6F73", "#D4901C", "#6C5B9E"], cap_fg="#FFFFFF", cap_hl="#F2C14E", cap_stroke="#2A2420"),
    "ivory":  dict(bg="#F4EEE2", bg2="#E9DFCC", ink="#3A3129", surface="#FFFDF7",
                   accents=["#B5835A", "#7A8B6F", "#C9A66B", "#8C6F5E"], cap_fg="#FFFFFF", cap_hl="#E8C68E", cap_stroke="#3A3129"),
    "pastel": dict(bg="#F7E6E1", bg2="#EED5CF", ink="#2D2A3A", surface="#FFFFFF",
                   accents=["#F28C8C", "#7CC6B8", "#E0A93A", "#9A8CF2"], cap_fg="#FFFFFF", cap_hl="#F6C667", cap_stroke="#2D2A3A"),
    # 3D looks
    "candy":    dict(bg="#FFD6E4", bg2="#C9D7FF", ink="#1F1D3A", surface="#FFFFFF",
                     accents=["#FF5C8A", "#5B7CFF", "#F29A1F", "#2EC4A6"], cap_fg="#FFFFFF", cap_hl="#FFE14D", cap_stroke="#1F1D3A"),
    "midnight": dict(bg="#151A3A", bg2="#2C2F7A", ink="#FFFFFF", surface="#262B5E",
                     accents=["#7C5CFF", "#22D3EE", "#FF6FB5", "#FACC15"], cap_fg="#FFFFFF", cap_hl="#22D3EE", cap_stroke="#0B0E24"),
    "mint":     dict(bg="#DDF5EC", bg2="#BDE8F2", ink="#163B3A", surface="#FFFFFF",
                     accents=["#18A999", "#3D7DD8", "#FF8A5B", "#E0A800"], cap_fg="#FFFFFF", cap_hl="#FF8A5B", cap_stroke="#163B3A"),
}
DEFAULT_THEME = {"paper": "kraft", "3d": "candy", "presenter": "candy"}

# ---------------------------------------------------------------- fonts
FONT_CACHE = os.path.expanduser("~/.cache/reels-studio/fonts")
GF = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FONT_FILES = {
    "black": ("Poppins-Black.ttf", GF + "poppins/Poppins-Black.ttf"),
    "bold": ("Poppins-ExtraBold.ttf", GF + "poppins/Poppins-ExtraBold.ttf"),
    "semi": ("Poppins-SemiBold.ttf", GF + "poppins/Poppins-SemiBold.ttf"),
    "serif": ("DMSerifDisplay-Regular.ttf", GF + "dmserifdisplay/DMSerifDisplay-Regular.ttf"),
}
FALLBACKS = {
    "black": ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "Arial Bold.ttf"],
    "bold": ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "Arial Bold.ttf"],
    "semi": ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "Arial.ttf"],
    "serif": ["DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf", "Georgia Bold.ttf"],
}


def _find_system_font(names):
    roots = ["/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts"),
             "/Library/Fonts", "/System/Library/Fonts", "C:/Windows/Fonts"]
    for root in roots:
        for d, _, files in os.walk(root):
            for n in names:
                if n in files:
                    return os.path.join(d, n)
    return None


@lru_cache(None)
def font_path(kind):
    fname, url = FONT_FILES[kind]
    local = os.path.join(FONT_CACHE, fname)
    if not os.path.exists(local):
        try:  # HTTPS, fixed URL, 20 s timeout, only kept if it really is a font file
            os.makedirs(FONT_CACHE, exist_ok=True)
            data = urllib.request.urlopen(url, timeout=20).read()
            if data[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true") and len(data) < 5_000_000:
                with open(local, "wb") as fh:
                    fh.write(data)
        except Exception:
            if os.path.exists(local):
                os.remove(local)
    if os.path.exists(local):
        return local
    p = _find_system_font(FALLBACKS[kind])
    if not p:
        sys.exit("No usable font found. Install DejaVu fonts or allow access to raw.githubusercontent.com.")
    return p


@lru_cache(None)
def font(kind, size):
    return ImageFont.truetype(font_path(kind), int(size))

# ---------------------------------------------------------------- helpers
def rgb(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def shade(h, f):
    """f<1 darker, f>1 lighter (towards white)."""
    r, g, b, _ = rgb(h)
    if f <= 1:
        return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))
    f -= 1
    return "#%02x%02x%02x" % (int(r + (255 - r) * f), int(g + (255 - g) * f), int(b + (255 - b) * f))


def luminance(h):
    r, g, b, _ = rgb(h)
    return 0.299 * r + 0.587 * g + 0.114 * b


def contrast(a, b):
    def rl(h):
        c = [v / 255 for v in rgb(h)[:3]]
        c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    l1, l2 = sorted((rl(a), rl(b)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


THEME_KEYS = ["bg", "bg2", "ink", "surface", "accents", "cap_fg", "cap_hl", "cap_stroke"]


def resolve_theme(spec, style):
    """Preset name, full custom dict, or preset + partial `colors` overrides. Checks readability."""
    tname = spec.get("theme", DEFAULT_THEME.get(style, "kraft"))
    if isinstance(tname, str):
        if tname not in THEMES:
            warn(f'unknown theme "{tname}", using {DEFAULT_THEME.get(style, "kraft")}')
            tname = DEFAULT_THEME.get(style, "kraft")
        th = dict(THEMES[tname])
    else:
        th = dict(THEMES[DEFAULT_THEME.get(style, "kraft")]); th.update(tname); tname = "custom"
    th.update(spec.get("colors", {}))
    th.setdefault("bg2", th["bg"])
    if len(th["accents"]) < 2:
        th["accents"] = list(th["accents"]) * 2
    checks = [("ink", "surface", 4.5, "text on cards"), ("cap_fg", "cap_stroke", 4.5, "captions"),
              ("cap_hl", "cap_stroke", 3.0, "highlighted caption word")]
    for a, b, need, what in checks:
        c = contrast(th[a], th[b])
        if c < need:
            warn(f"palette: low contrast for {what} ({c:.1f}:1, need {need}:1) - change {a} or {b}")
    for acc in th["accents"]:
        if contrast(acc, th["surface"]) < 2.0:
            warn(f"palette: accent {acc} barely visible on cards ({contrast(acc, th['surface']):.1f}:1)")
    return th, tname


def on_color(h, theme):
    return "#FFFFFF" if luminance(h) < 150 else theme["ink"]


def ease_out_cubic(x):
    return 1 - (1 - x) ** 3


def ease_out_back(x, s=1.70158):
    x -= 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def ease_in_out(x):
    return 3 * x * x - 2 * x * x * x


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def wrap(text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if fnt.getlength(t) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


WARNINGS = []
CTX = {"scene": None}


def warn(msg):
    tag = f"scene {CTX['scene'] + 1}: " if CTX["scene"] is not None else ""
    if tag + msg not in WARNINGS:
        WARNINGS.append(tag + msg)


def fit_text(text, kind, max_w, max_lines, size, min_size=40):
    orig = size
    while size > min_size:
        f = font(kind, size)
        lines = wrap(text, f, max_w)
        if len(lines) <= max_lines and all(f.getlength(l) <= max_w for l in lines):
            if size < orig * 0.6:
                warn(f'text shrunk a lot to fit: "{text[:40]}" (shorter text reads better on phones)')
            return f, lines
        size -= 4
    f = font(kind, min_size)
    warn(f'text too long, shrunk to minimum size: "{text[:40]}" (shorten it)')
    return f, wrap(text, f, max_w)


def text_mask(lines, fnt, align="center", spacing=1.08):
    asc, desc = fnt.getmetrics()
    lh = int((asc + desc) * spacing)
    w = int(max(fnt.getlength(l) for l in lines)) + 8
    h = lh * len(lines) + 8
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    for i, l in enumerate(lines):
        lw = fnt.getlength(l)
        x = {"center": (w - lw) / 2, "left": 4, "right": w - lw - 4}[align]
        d.text((x, 4 + i * lh), l, font=fnt, fill=255)
    return m


def pad(mask, p):
    out = Image.new("L", (mask.width + 2 * p, mask.height + 2 * p), 0)
    out.paste(mask, (p, p))
    return out


_GRAIN = {}


def grain(size, strength=18, seed=7):
    key = (size, strength, seed)
    if key not in _GRAIN:
        rng = np.random.default_rng(seed)
        n = rng.normal(0, strength, (size[1], size[0])).astype(np.float32)
        img = Image.fromarray(np.clip(128 + n, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(0.6))
        _GRAIN[key] = img
    return _GRAIN[key]


def apply_grain(img, strength=14):
    """Multiply-ish paper grain on an RGBA image, keeps alpha."""
    arr = np.asarray(img).astype(np.float32)
    g = np.asarray(grain((img.width, img.height), strength, seed=img.width * 31 + img.height)).astype(np.float32)
    arr[..., :3] = np.clip(arr[..., :3] * (0.9 + 0.2 * (g[..., None] / 255.0)), 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def rough_rect_mask(w, h, r, seed, jitter=5):
    """Rounded rectangle with slightly irregular, hand-cut edges."""
    rng = random.Random(seed)
    s = 2
    m = Image.new("L", (w * s, h * s), 0)
    d = ImageDraw.Draw(m)
    pts = []
    steps = 14
    for i in range(steps):
        pts.append((i * w / steps, rng.uniform(-1, 1) * jitter))
    for i in range(steps):
        pts.append((w + rng.uniform(-1, 1) * jitter, i * h / steps))
    for i in range(steps):
        pts.append((w - i * w / steps, h + rng.uniform(-1, 1) * jitter))
    for i in range(steps):
        pts.append((rng.uniform(-1, 1) * jitter, h - i * h / steps))
    d.polygon([((x + jitter) * s, (y + jitter) * s) for x, y in pts], fill=255)
    m = m.resize((w + 2 * jitter, h + 2 * jitter), Image.LANCZOS)
    # soften corners a little
    if r:
        rr = Image.new("L", m.size, 0)
        ImageDraw.Draw(rr).rounded_rectangle([0, 0, m.width - 1, m.height - 1], r, fill=255)
        m = Image.fromarray(np.minimum(np.asarray(m), np.asarray(rr)))
    return m


def round_rect_mask(w, h, r):
    s = 3
    m = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * s - 1, h * s - 1], r * s, fill=255)
    return m.resize((w, h), Image.LANCZOS)

# ---------------------------------------------------------------- icons (vector, drawn as masks)
def icon_mask(name, s):
    S = s * 4
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    u = S / 100.0
    def P(*xy):
        return [(x * u, y * u) for x, y in zip(xy[0::2], xy[1::2])]
    def line(pts, w, fill=0):
        d.line(P(*pts), fill=fill, width=int(w * u), joint="curve")
        for x, y in zip(pts[0::2], pts[1::2]):
            r = w * u / 2
            d.ellipse([x * u - r, y * u - r, x * u + r, y * u + r], fill=fill)
    def circle(cx, cy, r, fill=255):
        d.ellipse([(cx - r) * u, (cy - r) * u, (cx + r) * u, (cy + r) * u], fill=fill)
    def glyph(ch, size=60, kind="black", dy=0):
        f = font(kind, size * u)
        bb = d.textbbox((0, 0), ch, font=f)
        d.text(((S - (bb[2] - bb[0])) / 2 - bb[0], (S - (bb[3] - bb[1])) / 2 - bb[1] + dy * u), ch, font=f, fill=0)

    if name == "check":
        circle(50, 50, 48); line([28, 52, 44, 67, 73, 35], 11)
    elif name == "x":
        circle(50, 50, 48); line([32, 32, 68, 68], 11); line([68, 32, 32, 68], 11)
    elif name == "arrow":
        d.polygon(P(6, 38, 56, 38, 56, 14, 96, 50, 56, 86, 56, 62, 6, 62), fill=255)
    elif name == "star":
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            r = 48 if i % 2 == 0 else 20
            pts += [50 + r * math.cos(a), 53 + r * math.sin(a)]
        d.polygon(P(*pts), fill=255)
    elif name == "heart":
        circle(30, 36, 24); circle(70, 36, 24)
        d.polygon(P(7, 44, 93, 44, 50, 92), fill=255)
    elif name == "coin":
        circle(50, 50, 48); circle(50, 50, 38, 0); circle(50, 50, 32); glyph("$", 48)
    elif name == "clock":
        circle(50, 50, 48); line([50, 50, 50, 22], 9); line([50, 50, 70, 60], 9)
    elif name == "bulb":
        circle(50, 40, 34); d.polygon(P(30, 58, 70, 58, 64, 78, 36, 78), fill=255)
        d.rounded_rectangle([38 * u, 81 * u, 62 * u, 95 * u], 5 * u, fill=255)
        line([40, 42, 50, 54, 60, 42], 6)
    elif name == "chart":
        for x, h in ((10, 40), (39, 64), (68, 90)):
            d.rounded_rectangle([x * u, (98 - h) * u, (x + 22) * u, 98 * u], 5 * u, fill=255)
    elif name == "user":
        circle(50, 30, 22); d.pieslice([12 * u, 56 * u, 88 * u, 132 * u], 180, 360, fill=255)
    elif name == "alert":
        d.polygon(P(50, 4, 97, 92, 3, 92), fill=255); line([50, 36, 50, 62], 10); circle(50, 77, 6, 0)
    elif name == "play":
        circle(50, 50, 48); d.polygon(P(40, 30, 72, 50, 40, 70), fill=0)
    elif name == "target":
        circle(50, 50, 48); circle(50, 50, 37, 0); circle(50, 50, 26); circle(50, 50, 15, 0); circle(50, 50, 7)
    elif name == "chat":
        d.rounded_rectangle([4 * u, 8 * u, 96 * u, 74 * u], 18 * u, fill=255)
        d.polygon(P(22, 70, 44, 70, 18, 94), fill=255)
        for x in (30, 50, 70):
            circle(x, 41, 6, 0)
    elif name == "calendar":
        d.rounded_rectangle([6 * u, 14 * u, 94 * u, 94 * u], 12 * u, fill=255)
        d.rectangle([6 * u, 34 * u, 94 * u, 38 * u], fill=0)
        for x in (28, 72):
            d.rounded_rectangle([(x - 5) * u, 4 * u, (x + 5) * u, 24 * u], 4 * u, fill=255)
        for r in range(2):
            for c in range(3):
                d.rounded_rectangle([(20 + c * 22) * u, (48 + r * 20) * u, (34 + c * 22) * u, (60 + r * 20) * u], 3 * u, fill=0)
    elif name == "lock":
        d.rounded_rectangle([12 * u, 44 * u, 88 * u, 96 * u], 12 * u, fill=255)
        d.arc([26 * u, 6 * u, 74 * u, 60 * u], 180, 360, fill=255, width=int(11 * u))
        d.rectangle([26 * u, 32 * u, 37 * u, 46 * u], fill=255); d.rectangle([63 * u, 32 * u, 74 * u, 46 * u], fill=255)
        circle(50, 66, 8, 0); d.rectangle([46 * u, 66 * u, 54 * u, 82 * u], fill=0)
    elif name == "search":
        circle(42, 42, 36); circle(42, 42, 24, 0); line([66, 66, 90, 90], 15, fill=255)
    elif name == "home":
        d.polygon(P(50, 6, 96, 48, 84, 48, 84, 94, 16, 94, 16, 48, 4, 48), fill=255)
        d.rounded_rectangle([40 * u, 62 * u, 60 * u, 94 * u], 4 * u, fill=0)
    elif name == "plus":
        circle(50, 50, 48); line([50, 28, 50, 72], 11); line([28, 50, 72, 50], 11)
    elif name == "quote":
        for x in (8, 54):
            circle(x + 18, 60, 18); d.polygon(P(x, 60, x + 36, 60, x + 30, 14, x + 22, 14), fill=255)
    elif name.startswith("num:"):
        circle(50, 50, 48); glyph(name[4:], 54, "black", dy=2)
    else:  # unknown -> plain dot so a typo never crashes a render
        circle(50, 50, 48)
    return m.resize((s, s), Image.LANCZOS)

ICONS = ["check", "x", "arrow", "star", "heart", "coin", "clock", "bulb", "chart", "user", "alert",
         "play", "target", "chat", "calendar", "lock", "search", "home", "plus", "quote"]

# ---------------------------------------------------------------- materials
class Material:
    """Turns a flat mask + colour into a styled sprite (paper cut-out or 3D)."""
    def __init__(self, style, theme):
        self.style = "3d" if style in ("3d", "presenter") else "paper"
        self.theme = theme

    def make(self, mask, color, border=True, seed=0, depth=None):
        return self.paper(mask, color, border, seed) if self.style == "paper" else self.clay(mask, color, depth, border)

    def paper(self, mask, color, border, seed):
        b = 9 if border else 0
        P = 40
        m = pad(mask, P)
        cut = m.filter(ImageFilter.MaxFilter(2 * b + 1)) if b else m
        if b:  # hand-cut wobble on the white border
            cut = cut.filter(ImageFilter.GaussianBlur(1.2)).point(lambda v: 255 if v > 110 else 0)
        out = Image.new("RGBA", m.size, (0, 0, 0, 0))
        sh = cut.filter(ImageFilter.GaussianBlur(6))
        shadow = Image.new("RGBA", m.size, (40, 25, 10, 0))
        shadow.putalpha(sh.point(lambda v: int(v * 0.42)))
        out.alpha_composite(shadow, (7, 11))
        if b:
            white = Image.new("RGBA", m.size, rgb(self.theme["surface"]))
            white.putalpha(cut)
            out.alpha_composite(white)
        col = Image.new("RGBA", m.size, rgb(color))
        col.putalpha(m)
        out.alpha_composite(col)
        return apply_grain(out, 16)

    def clay(self, mask, color, depth=None, border=False):
        dep = depth if depth is not None else max(6, min(22, mask.height // 14))
        P = 50
        m = pad(mask, P)
        if border:  # white rim around the face, like a 3D sticker
            m = m.filter(ImageFilter.MaxFilter(9))
            inner = pad(mask, P)
        out = Image.new("RGBA", (m.width, m.height + dep), (0, 0, 0, 0))
        sh = m.filter(ImageFilter.GaussianBlur(22))
        shadow = Image.new("RGBA", m.size, (20, 20, 60, 0))
        shadow.putalpha(sh.point(lambda v: int(v * 0.35)))
        out.alpha_composite(shadow, (0, dep + 18))
        side = Image.new("RGBA", m.size, rgb(shade(color, 0.62)))
        side.putalpha(m)
        for i in range(dep, 0, -1):
            out.alpha_composite(side, (0, i))
        # face with vertical light gradient
        grad = np.linspace(1.18, 0.92, m.height)[:, None]
        base = np.array(rgb(color)[:3], dtype=np.float32)
        face = np.clip(base[None, None, :] * grad[..., None] + (grad[..., None] - 1) * 60, 0, 255)
        face = np.broadcast_to(face, (m.height, m.width, 3)).astype(np.uint8)
        f = Image.fromarray(face, "RGB").convert("RGBA")
        if border:
            rim = Image.new("RGBA", m.size, rgb(self.theme["surface"]))
            rim.putalpha(m)
            out.alpha_composite(rim)
            f.putalpha(inner)
        else:
            f.putalpha(m)
        out.alpha_composite(f)
        # thin top highlight (bevel)
        hl = Image.fromarray(np.clip(np.asarray(m).astype(np.int16) - np.roll(np.asarray(m), 4, axis=0), 0, 255).astype(np.uint8))
        hlimg = Image.new("RGBA", m.size, (255, 255, 255, 0))
        hlimg.putalpha(hl.point(lambda v: int(v * 0.5)))
        out.alpha_composite(hlimg)
        return out

def torn_edge(n, rng, amp=26):
    """Irregular torn-paper profile: slow wander + fine ragged teeth."""
    y, v, out = 0.0, 0.0, []
    for _ in range(n):
        v = 0.85 * v + rng.uniform(-1, 1) * 1.4
        y = max(-amp, min(amp, y + v))
        out.append(y + rng.uniform(-3.5, 3.5))
    return out


def torn_sheet(w, h, color, fringe_color, seed=0):
    """A sheet of coloured paper torn along its top and bottom edges: ragged outline, a white
    fibrous fringe where the paper core shows through, soft shadow and grain."""
    rng = random.Random(seed)
    P, step = 60, 6
    n = w // step + 2
    top, bot = torn_edge(n, rng), torn_edge(n, rng)
    ftop = [max(5, 13 + rng.uniform(-6, 9)) for _ in range(n)]
    fbot = [max(5, 13 + rng.uniform(-6, 9)) for _ in range(n)]
    def poly(t_off, b_off):
        pts = [(P + k * step, P + 40 + top[k] - t_off[k]) for k in range(n)]
        pts += [(P + k * step, P + h - 40 + bot[k] + b_off[k]) for k in reversed(range(n))]
        return pts
    size = (w + 2 * P, h + 2 * P)
    m_col = Image.new("L", size, 0); ImageDraw.Draw(m_col).polygon(poly([0] * n, [0] * n), fill=255)
    m_fr = Image.new("L", size, 0); ImageDraw.Draw(m_fr).polygon(poly(ftop, fbot), fill=255)
    m_fr = m_fr.filter(ImageFilter.GaussianBlur(0.8))
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    sh = Image.new("RGBA", size, (40, 25, 10, 0)); sh.putalpha(m_fr.filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.5)))
    out.alpha_composite(sh, (0, 18))
    fr = Image.new("RGBA", size, rgb(fringe_color)); fr.putalpha(m_fr); out.alpha_composite(fr)
    col = Image.new("RGBA", size, rgb(color)); col.putalpha(m_col); out.alpha_composite(col)
    return apply_grain(out, 18)


# ---------------------------------------------------------------- elements
class El:
    def __init__(self, sprite, cx, cy, at=0.0, anim="pop", dur=0.45, dynamic=None, float_amp=1.0, z=0, sway=True):
        self.sprite, self.cx, self.cy, self.at, self.anim, self.dur = sprite, cx, cy, at, anim, dur
        self.dynamic, self.float_amp, self.z, self.sway = dynamic, float_amp, z, sway
        self.phase = random.random() * 6.28


def transform(el, t, scene_dur, style, is_last):
    """Returns (sx, sy, angle, dx, dy, alpha) or None if not visible."""
    lt = t - el.at
    if lt < 0:
        return None
    p = clamp(lt / el.dur)
    sx = sy = 1.0; ang = dx = dy = 0.0; alpha = 1.0
    a = el.anim
    if a == "pop":
        sx = sy = max(0.01, 0.25 + 0.75 * ease_out_back(p)); alpha = clamp(lt / 0.12)
    elif a == "up":
        dy = 140 * (1 - ease_out_cubic(p)); alpha = clamp(lt / 0.2)
    elif a == "down":
        dy = -220 * (1 - ease_out_back(p)); alpha = clamp(lt / 0.15)
    elif a in ("left", "right"):
        dx = (-1 if a == "left" else 1) * 760 * (1 - ease_out_cubic(p))
    elif a == "growy":
        sy = max(0.01, ease_out_cubic(p))
    elif a == "growx":
        sx = max(0.01, ease_out_cubic(p))
    elif a == "fade":
        alpha = ease_in_out(p)
    elif a == "pulse":
        sx = sy = max(0.01, 0.25 + 0.75 * ease_out_back(p)) * (1 + 0.04 * math.sin(lt * 6) * (p >= 1))
        alpha = clamp(lt / 0.12)
    # idle motion
    if style == "paper" and el.sway:
        k = int(t * 8)  # changes 8x per second -> stop-motion "boil"
        rng = random.Random(k * 977 + int(el.phase * 1000))
        ang += rng.uniform(-1.1, 1.1); dx += rng.uniform(-2, 2); dy += rng.uniform(-2, 2)
    elif style != "paper" and el.float_amp:
        dy += 7 * el.float_amp * math.sin(t * 2.2 + el.phase)
        ang += 0.8 * el.float_amp * math.sin(t * 1.3 + el.phase)
    # exit
    if not is_last:
        out = clamp((t - (scene_dur - 0.22)) / 0.22)
        if out > 0:
            alpha *= 1 - out; sx *= 1 - 0.12 * out; sy *= 1 - 0.12 * out
    return sx, sy, ang, dx, dy, alpha


def draw_el(frame, el, t, scene_dur, style, is_last):
    tr = transform(el, t, scene_dur, style, is_last)
    if not tr:
        return
    sx, sy, ang, dx, dy, alpha = tr
    if alpha <= 0.01:
        return
    spr = el.dynamic(t - el.at) if el.dynamic else el.sprite
    if el.anim == "growy":  # anchored at bottom
        nw, nh = spr.width, max(1, int(spr.height * sy))
        spr = spr.resize((nw, nh), Image.BILINEAR)
        x = int(el.cx - nw / 2 + dx); y = int(el.cy + spr.height / (sy or 1) / 2 - nh + dy)
        y = int(el.cy + el.sprite.height / 2 - nh + dy)
    elif el.anim == "growx":  # anchored at left
        nw = max(1, int(spr.width * sx))
        spr = spr.crop((0, 0, nw, spr.height))
        x = int(el.cx - el.sprite.width / 2 + dx); y = int(el.cy - spr.height / 2 + dy)
    else:
        if abs(sx - 1) > 0.003 or abs(sy - 1) > 0.003:
            spr = spr.resize((max(1, int(spr.width * sx)), max(1, int(spr.height * sy))), Image.BILINEAR)
        if abs(ang) > 0.05:
            spr = spr.rotate(ang, resample=Image.BILINEAR, expand=True)
        x = int(el.cx - spr.width / 2 + dx); y = int(el.cy - spr.height / 2 + dy)
    if alpha < 0.999:
        a = spr.getchannel("A").point(lambda v: int(v * alpha))
        spr = spr.copy(); spr.putalpha(a)
    frame.alpha_composite(spr, (x, y)) if 0 <= x and 0 <= y and x + spr.width <= W and y + spr.height <= H else paste_clip(frame, spr, x, y)


def paste_clip(frame, spr, x, y):
    l, t_ = max(0, -x), max(0, -y)
    r, b = min(spr.width, W - x), min(spr.height, H - y)
    if r <= l or b <= t_:
        return
    frame.alpha_composite(spr.crop((l, t_, r, b)), (x + l, y + t_))

# ---------------------------------------------------------------- building blocks
class Kit:
    def __init__(self, style, theme, title_font):
        self.style, self.th = style, theme
        self.mat = Material(style, theme)
        self.tf = title_font  # "black" or "serif"

    def acc(self, i):
        a = self.th["accents"]
        return a[i % len(a)]

    def title(self, text, max_w=900, max_lines=3, size=120, color=None):
        f, lines = fit_text(text, self.tf, max_w, max_lines, size)
        m = text_mask(lines, f, "center", 1.02 if self.tf == "black" else 1.1)
        col = color or (self.th["ink"] if self.mat.style == "paper" else "#FFFFFF")
        if self.mat.style == "3d" and color is None and luminance(self.th["bg"]) > 150:
            col = self.acc(0)
        return self.mat.make(m, col, border=True, depth=max(6, f.size // 9))

    def title_lines(self, text, max_w=900, max_lines=3, size=120, color=None):
        f, lines = fit_text(text, self.tf, max_w, max_lines, size)
        col = color or (self.th["ink"] if self.mat.style == "paper" else "#FFFFFF")
        if self.mat.style == "3d" and color is None and luminance(self.th["bg"]) > 150:
            col = self.acc(0)
        return [self.mat.make(text_mask([l], f), col, border=True, seed=i, depth=max(6, f.size // 9)) for i, l in enumerate(lines)], f

    def plain_text(self, text, kind, size, color, max_w, max_lines=3, align="center"):
        f, lines = fit_text(text, kind, max_w, max_lines, size, min_size=30)
        m = text_mask(lines, f, align)
        img = Image.new("RGBA", m.size, rgb(color)); img.putalpha(m)
        return img

    def card(self, w, h, color=None, seed=0, radius=36):
        color = color or self.th["surface"]
        m = rough_rect_mask(w, h, radius, seed) if self.mat.style == "paper" else round_rect_mask(w, h, radius)
        return self.mat.make(m, color, border=False, seed=seed, depth=14)

    def on_card(self, card, content, x=None, y=None):
        c = card.copy()
        x = (c.width - content.width) // 2 if x is None else x
        y = (c.height - content.height) // 2 if y is None else y
        c.alpha_composite(content, (int(x), int(y)))
        return c

    def icon(self, name, size, color):
        return self.mat.make(icon_mask(name, size), color, border=True, depth=max(6, size // 12))

    def pill(self, text, color, size=52, kind="semi"):
        f = font(kind, size)
        tw = int(f.getlength(text))
        w, h = tw + 2 * int(size * 0.9), int(size * 1.9)
        c = self.card(w, h, color, radius=h // 2)
        t = self.plain_text(text, kind, size, on_color(color, self.th), w, 1)
        return self.on_card(c, t)


def card_offset(kit):
    """Material padding: paper adds 40px, clay adds 50px (+depth at bottom)."""
    return 40 if kit.mat.style == "paper" else 50


def resolve_at(item, words, default):
    """Item appears when its cue word is spoken (if word timings exist), else at default."""
    if isinstance(item, dict):
        if "at" in item:
            return float(item["at"])
        cue = item.get("cue")
        if cue and words:
            c = cue.lower().strip(".,!?:;")
            for w in words:
                if w["w"].lower().strip(".,!?:;\"'") .startswith(c):
                    return max(0.0, w["start"] - 0.1)
    return default

# ---------------------------------------------------------------- layouts
def L_hook(k, d, dur, words):
    els = []
    y = 760
    if d.get("kicker"):
        els.append(El(k.pill(d["kicker"].upper(), k.acc(1), 44), W / 2, 430, 0.0, "down"))
    lines, f = k.title_lines(d.get("title", ""), 920, 4, d.get("size", 130))
    lh = f.size * 1.12
    ic = 230 if len(lines) <= 3 else 180
    block = len(lines) * lh + ((ic + 40) if d.get("icon") else 0)
    top = max(520, min(y - block / 2, CONTENT_BOTTOM - 40 - block))
    y0 = top + lh / 2
    for i, s in enumerate(lines):
        els.append(El(s, W / 2, y0 + i * lh, 0.08 + 0.14 * i, "pop"))
    if d.get("icon"):
        els.append(El(k.icon(d["icon"], ic, k.acc(2)), W / 2, top + len(lines) * lh + 40 + ic / 2, 0.35 + 0.14 * len(lines), "pop"))
    return els


def L_bullets(k, d, dur, words):
    els = [El(k.title(d.get("title", ""), 900, 2, 96), W / 2, 380, 0.0, "down")]
    items = d.get("items", [])[:5]
    n = max(1, len(items))
    gap = min(190, 820 / n)
    y0 = 600 if n > 3 else 640
    for i, it in enumerate(items):
        text = it["text"] if isinstance(it, dict) else str(it)
        icon = it.get("icon") if isinstance(it, dict) else None
        at = resolve_at(it, words, 0.35 + i * max(0.35, (dur * 0.65) / n))
        card = k.card(900, int(gap - 30), seed=i)
        o = card_offset(k)
        ic = icon_mask(icon or f"num:{i + 1}", int((gap - 30) * 0.62))
        ic_img = Image.new("RGBA", ic.size, rgb(k.acc(i))); ic_img.putalpha(ic)
        t = k.plain_text(text, "semi", 50, k.th["ink"], 900 - ic.width - 110, 2, "left")
        c = k.on_card(card, ic_img, o + 34, None)
        c = k.on_card(c, t, o + 34 + ic.width + 34, None)
        els.append(El(c, W / 2, y0 + i * gap, at, "left" if i % 2 == 0 else "right", 0.5, float_amp=0.4))
    return els


def L_stat(k, d, dur, words):
    els = []
    if d.get("icon"):
        els.append(El(k.icon(d["icon"], 200, k.acc(1)), W / 2, 450, 0.0, "pop"))
    v_from, v_to = float(d.get("from", 0)), float(d.get("value", 100))
    dec = int(d.get("decimals", 0))
    pre, suf = d.get("prefix", ""), d.get("suffix", "")
    col = k.acc(0)
    cache = {}
    def dyn(lt):
        p = ease_out_cubic(clamp(lt / float(d.get("count_time", 1.3))))
        v = v_from + (v_to - v_from) * p
        s = f"{pre}{v:,.{dec}f}{suf}".replace(",", "X").replace(".", d.get("decimal_sep", ",")).replace("X", d.get("thousand_sep", "."))
        if s not in cache:
            f, lines = fit_text(s, k.tf, 940, 1, d.get("size", 260))
            cache[s] = k.mat.make(text_mask(lines, f), col, border=True, depth=18)
        return cache[s]
    first = dyn(99)
    els.append(El(first, W / 2, 760, 0.1, "pop", dynamic=dyn))
    if d.get("label"):
        els.append(El(k.title(d["label"], 880, 3, 74, color=k.th["ink"] if k.mat.style == "paper" else None), W / 2, 1060, 0.5, "up"))
    return els


def L_compare(k, d, dur, words):
    els = []
    if d.get("title"):
        els.append(El(k.title(d["title"], 900, 2, 86), W / 2, 360, 0.0, "down"))
    for side, (cx, key, anim, ic, col) in enumerate(((290, "left", "left", "x", k.acc(0)), (790, "right", "right", "check", k.acc(3)))):
        sd = d.get(key, {})
        cw = 470
        head = k.pill(sd.get("title", ""), sd.get("color", col), 48)
        rows = []
        for it in sd.get("items", [])[:5]:
            icm = icon_mask(sd.get("icon", ic), 64)
            im = Image.new("RGBA", icm.size, rgb(sd.get("color", col))); im.putalpha(icm)
            rows.append((im, k.plain_text(it, "semi", 46, k.th["ink"], cw - 140, 3, "left")))
        ch = 120 + sum(max(110, t.height + 44) for _, t in rows) + 30
        c = k.card(cw, ch, seed=side + 3)
        o = card_offset(k)
        yy = o + 110
        for im, t in rows:
            c = k.on_card(c, im, o + 26, yy)
            c = k.on_card(c, t, o + 106, yy + 32 - t.height // 2 if t.height < 90 else yy)
            yy += max(110, t.height + 44)
        at = resolve_at(sd, words, 0.25 + side * dur * 0.4)
        cy = 560 + ch / 2
        els.append(El(c, cx, cy, at, anim, 0.55, float_amp=0.5))
        els.append(El(head, cx, 560 + 20, at + 0.2, "pop"))
    return els


def L_steps(k, d, dur, words):
    els = []
    if d.get("title"):
        els.append(El(k.title(d["title"], 900, 2, 90), W / 2, 360, 0.0, "down"))
    steps = d.get("steps", [])[:5]
    n = max(1, len(steps))
    gap = min(210, 820 / n)
    y0 = 560
    line = Image.new("RGBA", (14, int(gap * (n - 1)) + 2), rgb(shade(k.th["ink"], 1.6) if k.mat.style == "paper" else k.th["surface"], 200))
    if n > 1:
        els.append(El(line, 190, y0 + gap * (n - 1) / 2, 0.2, "growy", dur * 0.6, sway=False, float_amp=0))
    for i, st in enumerate(steps):
        text = st["text"] if isinstance(st, dict) else str(st)
        at = resolve_at(st, words, 0.3 + i * max(0.35, dur * 0.6 / n))
        els.append(El(k.icon(f"num:{i + 1}", 120, k.acc(i)), 190, y0 + i * gap, at, "pop"))
        card = k.card(680, int(gap - 40), seed=i + 9)
        t = k.plain_text(text, "semi", 46, k.th["ink"], 600, 2, "left")
        c = k.on_card(card, t, card_offset(k) + 36, None)
        els.append(El(c, 290 + c.width / 2 - card_offset(k), y0 + i * gap, at + 0.12, "right", 0.5, float_amp=0.4))
    return els


def L_bars(k, d, dur, words):
    els = []
    if d.get("title"):
        els.append(El(k.title(d["title"], 900, 2, 86), W / 2, 360, 0.0, "down"))
    bars = d.get("bars", [])[:5]
    n = max(1, len(bars))
    mx = max([float(b["value"]) for b in bars] or [1])
    slot = 900 / n
    bw = int(min(170, slot * 0.68))
    base = 1210
    for i, b in enumerate(bars):
        cx = 90 + slot * (i + 0.5)
        h = int(110 + 450 * float(b["value"]) / mx)
        at = resolve_at(b, words, 0.3 + i * 0.25)
        bar = k.card(bw, h, b.get("color", k.acc(i)), seed=i, radius=24)
        o = card_offset(k)
        els.append(El(bar, cx, base - h / 2 - o / 2, at, "growy", 0.8, sway=False, float_amp=0))
        lab = k.plain_text(b.get("label", ""), "semi", 40, k.th["ink"], slot - 10, 2)
        els.append(El(lab, cx, base + 60, at, "fade", 0.3, sway=False, float_amp=0))
        val = k.title(b.get("display", str(b["value"])), slot, 1, 64, color=k.th["ink"] if k.mat.style == "paper" else None)
        els.append(El(val, cx, base - h - 50, at + 0.6, "pop"))
    return els


def L_icon(k, d, dur, words):
    els = [El(k.icon(d.get("icon", "bulb"), 380, d.get("color", k.acc(0))), W / 2, 620, 0.05, "pop", 0.55)]
    if d.get("title"):
        els.append(El(k.title(d["title"], 900, 2, 104), W / 2, 960, 0.3, "up"))
    if d.get("text"):
        els.append(El(k.plain_text(d["text"], "semi", 50, k.th["ink"] if luminance(k.th["bg"]) > 120 else "#FFFFFF", 860, 3), W / 2, 1150, 0.55, "fade"))
    return els


def L_quote(k, d, dur, words):
    els = [El(k.icon("quote", 170, k.acc(0)), 230, 420, 0.0, "pop")]
    card = k.card(900, 600, seed=4)
    f_kind = "serif" if k.tf == "serif" else "bold"
    t = k.plain_text(d.get("text", ""), f_kind, 70, k.th["ink"], 780, 5)
    els.append(El(k.on_card(card, t), W / 2, 780, 0.15, "up", 0.5, float_amp=0.4))
    if d.get("author"):
        els.append(El(k.pill(d["author"], k.acc(1), 44), W / 2, 1150, 0.5, "pop"))
    return els


def L_cta(k, d, dur, words):
    els = []
    if d.get("icon"):
        els.append(El(k.icon(d["icon"], 220, k.acc(2)), W / 2, 450, 0.0, "pop"))
    els.append(El(k.title(d.get("title", ""), 920, 3, 116), W / 2, 760, 0.12, "pop"))
    if d.get("button"):
        els.append(El(k.pill(d["button"], k.acc(0), 64, "bold"), W / 2, 1060, 0.45, "pulse"))
    return els


def L_image(k, d, dur, words):
    els = []
    src = d.get("src")
    try:
        img = Image.open(src).convert("RGBA")
    except Exception:
        img = Image.new("RGBA", (800, 800), rgb(k.acc(1)))
    img.thumbnail((780, 820))
    fr = 26
    frame = Image.new("RGBA", (img.width + 2 * fr, img.height + 2 * fr + (70 if k.mat.style == "paper" else 0)), rgb(k.th["surface"]))
    frame.alpha_composite(img, (fr, fr))
    m = round_rect_mask(frame.width, frame.height, 8 if k.mat.style == "paper" else 40)
    spr = k.mat.make(m, k.th["surface"], border=False, depth=14)
    o = card_offset(k)
    spr.alpha_composite(frame, (o, o)) if k.mat.style == "paper" else None
    if k.mat.style != "paper":
        fr2 = frame.copy(); fr2.putalpha(m); spr.alpha_composite(fr2, (o, o))
    if k.mat.style == "paper":
        spr = spr.rotate(-3, resample=Image.BICUBIC, expand=True)
    els.append(El(spr, W / 2, 740, 0.05, "pop", 0.5, float_amp=0.5))
    if d.get("caption"):
        els.append(El(k.title(d["caption"], 900, 2, 80), W / 2, 1220, 0.4, "up"))
    return els


def L_title(k, d, dur, words):  # presenter overlay: short headline pill at the top
    return [El(k.pill(d.get("title", ""), d.get("color", k.acc(0)), d.get("size", 56), "bold"), W / 2, 330, 0.0, "down")]


def L_lower_third(k, d, dur, words):  # presenter overlay above the captions
    els = [El(k.pill(d.get("title", ""), k.acc(0), 54, "bold"), W / 2, 1220, 0.0, "left")]
    if d.get("subtitle"):
        els.append(El(k.pill(d["subtitle"], k.th["surface"], 40), W / 2, 1320, 0.15, "right"))
    return els


def L_badge(k, d, dur, words):  # presenter overlay: icon + short text near the top
    els = [El(k.icon(d.get("icon", "star"), 170, k.acc(1)), W / 2, 380, 0.0, "pop")]
    if d.get("title"):
        els.append(El(k.pill(d["title"], k.acc(0), 50, "bold"), W / 2, 540, 0.15, "up"))
    return els


def L_none(k, d, dur, words):
    return []


LAYOUTS = {"hook": L_hook, "bullets": L_bullets, "stat": L_stat, "compare": L_compare, "steps": L_steps,
           "bars": L_bars, "icon": L_icon, "quote": L_quote, "cta": L_cta, "image": L_image,
           "title": L_title, "lower_third": L_lower_third, "badge": L_badge, "none": L_none}
OVERLAY_LAYOUTS = {"title", "lower_third", "badge", "none"}

# ---------------------------------------------------------------- backgrounds
class Background:
    def __init__(self, style, theme, video=None, fps=30):
        self.style, self.th, self.fps = style, theme, fps
        self.video, self.proc, self.vframe, self.vidx = video, None, None, -1
        if style == "paper":
            base = Image.new("RGBA", (W, H), rgb(theme["bg"]))
            self.base = apply_grain(base, 22)
        else:
            top, bot = np.array(rgb(theme["bg"])[:3]), np.array(rgb(theme["bg2"])[:3])
            g = np.linspace(0, 1, H)[:, None, None]
            arr = (top * (1 - g) + bot * g).astype(np.uint8)
            self.base = Image.fromarray(np.broadcast_to(arr, (H, W, 3)).copy(), "RGB").convert("RGBA")
            self.blobs = []
            rng = random.Random(3)
            for i in range(4):
                r = rng.randint(260, 420)
                b = Image.new("RGBA", (2 * r + 160, 2 * r + 160), (0, 0, 0, 0))
                ImageDraw.Draw(b).ellipse([80, 80, 80 + 2 * r, 80 + 2 * r], fill=rgb(theme["accents"][i % len(theme["accents"])], 45))
                self.blobs.append((b.filter(ImageFilter.GaussianBlur(60)), rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0, 6.28)))
        self._decor = {}

    def decor(self, idx):
        """Paper style: a couple of torn-paper shapes per scene for depth."""
        if idx in self._decor:
            return self._decor[idx]
        rng = random.Random(idx * 13 + 5)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        mat = Material("paper", self.th)
        for j in range(2):
            w, h = rng.randint(420, 700), rng.randint(300, 520)
            m = rough_rect_mask(w, h, rng.choice([0, 60, 200]), rng.randint(0, 999), jitter=9)
            col = shade(self.th["accents"][(idx + j) % len(self.th["accents"])], 1.55)
            spr = mat.make(m, col, border=False).rotate(rng.uniform(-14, 14), expand=True, resample=Image.BICUBIC)
            x = rng.choice([-spr.width // 3, W - spr.width * 2 // 3])
            y = rng.randint(-100, H - 300) if j == 0 else rng.randint(H // 2, H - 200)
            paste_clip(layer, spr, x, y)
        self._decor[idx] = layer
        return layer

    def video_frame(self, i):
        if self.proc is None:
            vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={self.fps}"
            self.proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", self.video, "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        while self.vidx < i:
            buf = self.proc.stdout.read(W * H * 3)
            if len(buf) < W * H * 3:
                break  # video ended: hold last frame
            self.vframe = Image.frombuffer("RGB", (W, H), buf, "raw", "RGB", 0, 1).convert("RGBA")
            self.vidx += 1
        return self.vframe or self.base

    def frame(self, t, i, scene_idx, cutaway, zoom):
        if self.video and not cutaway:
            f = self.video_frame(i)
            if zoom > 1.001:
                cw, ch = int(W / zoom), int(H / zoom)
                x, y = (W - cw) // 2, int((H - ch) * 0.35)
                f = f.crop((x, y, x + cw, y + ch)).resize((W, H), Image.BILINEAR)
            return f.copy()
        if self.video:
            self.video_frame(i)  # keep the video clock running under cutaways
        f = self.base.copy()
        if self.style == "paper":
            f.alpha_composite(self.decor(scene_idx))
        else:
            for b, x, y, ph in self.blobs:
                paste_clip(f, b, int(x - b.width / 2 + 60 * math.sin(t * 0.4 + ph)), int(y - b.height / 2 + 80 * math.cos(t * 0.3 + ph)))
        return f

# ---------------------------------------------------------------- captions
def chunk_words(words, max_words=3, max_chars=20, fits=None):
    chunks, cur = [], []
    for w in words:
        if cur and fits and not fits(" ".join(x["w"] for x in cur + [w])):
            chunks.append(cur); cur = []
        cur.append(w)
        txt = " ".join(x["w"] for x in cur)
        if len(cur) >= max_words or len(txt) >= max_chars or w["w"][-1:] in ".,!?:;":
            chunks.append(cur); cur = []
    if cur:
        chunks.append(cur)
    return chunks


class Captions:
    def __init__(self, words, theme, cfg, style):
        self.cfg, self.th, self.style = cfg, theme, style
        self.mode = cfg.get("mode", "karaoke")
        self.upper = cfg.get("uppercase", True)
        self.size = cfg.get("size", 78)
        self.y = cfg.get("y", CAPTION_Y)
        self.f = font(cfg.get("font", "black"), self.size)
        def fits(txt):
            txt = txt.upper() if self.upper else txt
            return self.f.getlength(txt) + self.size * 0.6 * (len(txt.split()) + 1) <= W - 120
        self.chunks = chunk_words(words, cfg.get("max_words", 3), 22, fits)
        self.cache = {}

    def word_img(self, text, color, scale=1.0):
        key = (text, color, round(scale, 2))
        if key not in self.cache:
            f = font(self.cfg.get("font", "black"), int(self.size * scale))
            sw = max(6, int(f.size * 0.13))
            bb = f.getbbox(text, stroke_width=sw)
            img = Image.new("RGBA", (bb[2] - bb[0] + 20, bb[3] - bb[1] + 20), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            d.text((10 - bb[0] + 4, 10 - bb[1] + 6), text, font=f, fill=(0, 0, 0, 90), stroke_width=sw, stroke_fill=(0, 0, 0, 90))
            d.text((10 - bb[0], 10 - bb[1]), text, font=f, fill=rgb(color), stroke_width=sw, stroke_fill=rgb(self.th["cap_stroke"]))
            self.cache[key] = img
        return self.cache[key]

    def draw(self, frame, t):
        cur = None
        for ch in self.chunks:
            if ch[0]["start"] - 0.05 <= t <= ch[-1]["end"] + 0.12:
                cur = ch
        if not cur:
            return
        imgs = []
        for w in cur:
            txt = w["w"].upper() if self.upper else w["w"]
            active = w["start"] <= t <= w["end"] + 0.05
            spoken = t >= w["start"]
            if self.mode == "pop" and not spoken:
                continue
            if self.mode == "block":
                imgs.append(self.word_img(txt, self.th["cap_fg"]))
            else:
                pop = 1.0
                if active:
                    pop = 1.0 + 0.12 * ease_out_back(clamp((t - w["start"]) / 0.12))
                imgs.append(self.word_img(txt, self.th["cap_hl"] if active else self.th["cap_fg"], pop))
        if not imgs:
            return
        gap = int(self.size * 0.22)
        total = sum(i.width for i in imgs) + gap * (len(imgs) - 1)
        if total > W - 100:  # shrink very long chunks
            s = (W - 100) / total
            imgs = [i.resize((int(i.width * s), int(i.height * s)), Image.BILINEAR) for i in imgs]
            total = sum(i.width for i in imgs) + gap * (len(imgs) - 1)
        if self.mode == "block":
            bh = max(i.height for i in imgs) + 30
            box = Image.new("RGBA", (total + 60, bh), (0, 0, 0, 0))
            ImageDraw.Draw(box).rounded_rectangle([0, 0, box.width - 1, bh - 1], 24, fill=rgb(self.th["cap_stroke"], 200))
            paste_clip(frame, box, int(W / 2 - box.width / 2), int(self.y - bh / 2))
        x = W / 2 - total / 2
        for im in imgs:
            paste_clip(frame, im, int(x), int(self.y - im.height / 2))
            x += im.width + gap

# ---------------------------------------------------------------- timeline
def probe_duration(path):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                             capture_output=True, text=True, check=True).stdout.strip()
        return float(out)
    except Exception:
        return None


def estimate_words(text, start, end):
    """Spread words over [start,end] proportionally to their length (used when no real timings exist)."""
    ws = text.split()
    if not ws:
        return []
    weights = [len(w) + 2 + (4 if w[-1] in ".,!?:;" else 0) for w in ws]
    tot = sum(weights)
    span = max(0.3, end - start)
    out, t = [], start
    for w, wt in zip(ws, weights):
        d = span * wt / tot
        out.append({"w": w, "start": round(t, 3), "end": round(t + d * 0.92, 3)})
        t += d
    return out


def build_timeline(spec, base_dir):
    """Works out each scene's start/duration and the caption word timings.

    Three cases: per-scene TTS audio (+ optional word timings), one global narration
    or presenter video with a global transcript (spec["words"]), or no audio at all."""
    g_words = spec.get("words")
    scenes = spec["scenes"]
    if g_words and any(not sc.get("duration") for sc in scenes):
        counts = [max(1, len(sc.get("text", "").split())) for sc in scenes]
        tot, n, cum = sum(counts), len(g_words), 0
        starts = []
        for c in counts:
            starts.append(0.0 if not starts else g_words[min(n - 1, round(cum * n / tot))]["start"] - 0.05)
            cum += c
        ends = starts[1:] + [g_words[-1]["end"] + float(spec.get("tail", 0.8))]
        for sc, s0, e0 in zip(scenes, starts, ends):
            sc.setdefault("duration", round(max(0.8, e0 - s0), 3))
    t = 0.0
    all_words = []
    for sc in scenes:
        audio = sc.get("audio")
        if audio and not os.path.isabs(audio):
            audio = os.path.join(base_dir, audio)
            sc["audio"] = audio
        ad = probe_duration(audio) if audio and os.path.exists(audio) else None
        if sc.get("duration"):
            dur = float(sc["duration"])
        elif ad:
            dur = ad + float(spec.get("scene_gap", 0.25))
        else:
            n = len(sc.get("text", "").split())
            dur = max(2.0, n / float(spec.get("words_per_second", 2.6)) + 0.6)
        sc["_start"], sc["_dur"] = t, dur
        if g_words:
            ws = [w for w in g_words if t <= w["start"] < t + dur]
        elif sc.get("words"):
            ws = [{"w": w["w"], "start": w["start"] + t, "end": w["end"] + t} for w in sc["words"]]
        else:
            ws = estimate_words(sc.get("text", ""), t + 0.1, t + (ad or dur - 0.35))
        sc["_words_local"] = [{"w": w["w"], "start": w["start"] - t, "end": w["end"] - t} for w in ws]
        all_words += ws
        t += dur
    return t, all_words


def has_audio(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return r.returncode == 0 and bool(r.stdout.strip())


TARGET_LUFS, TARGET_TP = -14.0, -1.5


def build_audio(spec, total, base_dir, out_wav, info):
    """Voice bus (video audio + narration + scene clips) and music bus; music is ducked under the voice
    with a sidechain compressor, then the mix is padded/trimmed to the video length."""
    inputs, voice, idx = [], [], 0
    vid = spec.get("background_video")
    if vid:
        if has_audio(vid):
            inputs += ["-i", vid]; voice.append(f"[{idx}:a]aresample=48000,atrim=0:{total:.3f},asetpts=PTS-STARTPTS"); idx += 1
        else:
            info["notes"].append("background video has no audio track: rendered without it")
    texts = []  # what the narration should say, so check.py can confirm it is really audible in the file
    narr = spec.get("narration")
    if narr:
        narr = narr if os.path.isabs(narr) else os.path.join(base_dir, narr)
        if os.path.exists(narr) and has_audio(narr):
            inputs += ["-i", narr]; voice.append(f"[{idx}:a]aresample=48000"); idx += 1
            texts.extend(sc.get("spoken_text") or sc.get("say") or sc.get("text", "") for sc in spec["scenes"])
        else:
            warn(f"narration file missing or without audio: {narr}")
    for sc in spec["scenes"]:
        a = sc.get("audio")
        if a and os.path.exists(a) and has_audio(a):
            ms = int(sc["_start"] * 1000)
            inputs += ["-i", a]; voice.append(f"[{idx}:a]aresample=48000,adelay={ms}|{ms}"); idx += 1
            if not narr:
                texts.append(sc.get("spoken_text") or sc.get("say") or sc.get("text", ""))
        elif a:
            warn(f"scene audio missing or unreadable: {a}")
    music = spec.get("music")
    mus = None
    if music:
        music = music if os.path.isabs(music) else os.path.join(base_dir, music)
        if os.path.exists(music) and has_audio(music):
            inputs += ["-stream_loop", "-1", "-i", music]
            vol = float(spec.get("music_volume", 0.22))
            mus = (f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume={vol},afade=t=in:d=0.6,"
                   f"afade=t=out:st={max(0, total - 1.5):.2f}:d=1.5"); idx += 1
        else:
            warn(f"music file missing or without audio: {music}")
    info["has_voice"], info["has_music"] = bool(voice), bool(mus)
    # what the voice should say: the scripts of the narrated scenes, plus, for a presenter's own recording,
    # its transcript (spec "words"); without a transcript only signal checks are possible
    if spec.get("background_video") and any("aresample=48000,atrim" in v for v in voice):
        texts.insert(0, " ".join(w["w"] for w in spec.get("words", [])) if spec.get("words") else None)
    info["narration_text"] = None if None in texts else (" ".join(t for t in texts if t).strip() or None)
    for src in [inputs[k + 1] for k, x in enumerate(inputs) if x == "-i"]:
        if source_clipped(src):
            warn(f"source audio is clipped/distorted: {os.path.basename(src)} - normalising can't repair it; "
                 "re-record or regenerate it at a lower level")
    if not voice and not mus:
        return None
    parts = []
    if voice:
        for j, v in enumerate(voice):
            parts.append(f"{v},aformat=channel_layouts=stereo[v{j}]")
        parts.append("".join(f"[v{j}]" for j in range(len(voice))) + f"amix=inputs={len(voice)}:normalize=0:duration=longest[voice]")
    if voice and mus:
        duck = spec.get("ducking", True)
        parts.append(f"{mus}[mus]")
        if duck:  # music drops ~10-12 dB while someone speaks, comes back in the pauses
            parts.append("[voice]asplit=2[vmix][vkey]")
            parts.append("[mus][vkey]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=500:knee=4[mduck]")
            parts.append("[vmix][mduck]amix=inputs=2:normalize=0:duration=first[mix]")
        else:
            parts.append("[voice][mus]amix=inputs=2:normalize=0:duration=first[mix]")
        last = "mix"
    elif voice:
        last = "voice"
    else:
        parts.append(f"{mus}[mus]"); last = "mus"
    parts.append(f"[{last}]apad,atrim=0:{total:.3f},asetpts=PTS-STARTPTS[out]")
    raw = out_wav + ".raw.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error"] + inputs + ["-filter_complex", ";".join(parts), "-map", "[out]",
                    "-ac", "2", "-ar", "48000", raw], check=True)
    # two-pass loudness normalisation: measure, then apply the measured values (linear, no pumping)
    m = loudnorm_measure(raw)
    if m and float(m["input_i"]) > -70:
        af = (f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
              f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", af, "-ar", "48000", "-ac", "2", out_wav], check=True)
        os.remove(raw)
    else:
        info["notes"].append("audio mix is silent: loudness normalisation skipped")
        os.replace(raw, out_wav)
    return out_wav


def source_clipped(path):
    """Many consecutive samples at full scale = the file was already distorted before mixing."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af",
                        "astats=measure_overall=Peak_level+Peak_count:measure_perchannel=none", "-f", "null", "-"],
                       capture_output=True, text=True)
    import re
    pk = re.findall(r"Peak level dB:\s+(-?[\d.]+)", r.stderr)
    pc = re.findall(r"Peak count:\s+([\d.]+)", r.stderr)
    # Peak count = samples sitting at the peak value. Normalised speech (e.g. a TTS engine that scales each
    # sentence to 0 dBFS) has a handful; clipped audio has dozens to thousands. The flat factor alone gave
    # false alarms on normalised, undistorted voices, so it no longer decides on its own.
    return bool(pk) and float(pk[-1]) > -0.1 and bool(pc) and float(pc[-1]) > 20


def loudnorm_measure(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af",
                        f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    txt = r.stderr
    try:
        return json.loads(txt[txt.rindex("{"):txt.rindex("}") + 1])
    except ValueError:
        return None


def measure_output(path):
    """Integrated loudness and true peak of the FINAL file (what the viewer hears)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    import re
    i = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", r.stderr)
    tp = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r.stderr)
    f = lambda v: float("-inf") if v == "-inf" else float(v)
    return (f(i[-1]) if i else None), (f(tp[-1]) if tp else None)


def speech_windows(words, gap=0.7):
    win = []
    for w in sorted(words, key=lambda x: x["start"]):
        if win and w["start"] - win[-1][1] <= gap:
            win[-1][1] = max(win[-1][1], w["end"])
        else:
            win.append([w["start"], w["end"]])
    return [[round(a, 2), round(b, 2)] for a, b in win]


# ---------------------------------------------------------------- main render
class Renderer:
    def __init__(self, spec, base_dir, fps=None):
        self.spec = spec
        self.style = spec.get("style", "paper")
        self.theme, tname = resolve_theme(spec, self.style)
        self.fps = int(fps or spec.get("fps", 30))
        title_font = spec.get("title_font", "serif" if (self.style == "paper" and tname == "ivory") else "black")
        self.mat_style = spec.get("cutaway_style", "3d") if self.style == "presenter" else self.style
        self.kit = Kit(self.mat_style, self.theme, title_font)
        vid = spec.get("background_video")
        if vid and not os.path.isabs(vid):
            vid = os.path.join(base_dir, vid); spec["background_video"] = vid
        self.total, self.words = build_timeline(spec, base_dir)
        if vid:
            vd = probe_duration(vid)
            if vd is None:
                sys.exit(f"cannot read background video: {vid}")
            if self.total > vd + 0.3:
                warn(f"narration/captions run {self.total - vd:.1f}s past the end of the video: last frame is held "
                     "(trim the script or record a longer take)")
        bg_style = self.mat_style if self.style == "presenter" else self.style
        self.bg = Background(bg_style, self.theme, vid, self.fps)
        cap = spec.get("captions", {"enabled": True})
        self.captions = Captions(self.words, self.theme, cap, self.style) if cap.get("enabled", True) else None
        self.scene_els = {}

    def els(self, i):
        if i not in self.scene_els:
            sc = self.spec["scenes"][i]
            random.seed(i * 101)
            prev_ctx, CTX["scene"] = CTX["scene"], i
            lay = LAYOUTS.get(sc.get("layout", "hook"), L_hook)
            if sc.get("layout", "hook") not in LAYOUTS:
                warn(f'unknown layout "{sc.get("layout")}", using hook')
            self.scene_els[i] = lay(self.kit, sc.get("data", {}), sc["_dur"], sc["_words_local"])
            CTX["scene"] = prev_ctx
        return self.scene_els[i]

    def lint(self):
        """Pre-render quality checks: layout, pacing, safe zones, palette. Returns the warning list."""
        sc_list = self.spec["scenes"]
        pad_px = card_offset(self.kit)
        for i, sc in enumerate(sc_list):
            CTX["scene"] = i
            els = self.els(i)
            lay = sc.get("layout", "hook")
            if i and lay == sc_list[i - 1].get("layout", "hook") and lay not in OVERLAY_LAYOUTS:
                warn(f'same layout "{lay}" as the previous scene - vary it')
            if lay not in ("title", "lower_third", "badge", "none"):
                for el in els:
                    top = el.cy - el.sprite.height / 2 + pad_px
                    bot = el.cy + el.sprite.height / 2 - pad_px
                    if top < 180:
                        warn("an element reaches the top edge (app UI zone) - shorten the title")
                    if bot > CAPTION_Y - 70 and self.captions:
                        warn("an element overlaps the caption zone - fewer items or shorter text")
            times = sorted({round(e.at, 1) for e in els})
            if sc["_dur"] > 5 and (len(times) < 2 or times[-1] < sc["_dur"] - 3.5):
                warn(f"{sc['_dur']:.1f}s with nothing new appearing in the second half - split the scene or add cued items")
            if i == 0 and sc["_dur"] > 4 and self.style != "presenter":
                warn("hook scene longer than 4s - make the opening punchier")
        CTX["scene"] = None
        tgt = self.spec.get("target_seconds")
        if tgt and abs(self.total - float(tgt)) > 5:
            warn(f"total length {self.total:.1f}s is far from the target {tgt}s")
        if sc_list and sc_list[-1].get("layout") not in ("cta", "lower_third") and self.style != "presenter":
            warn("last scene is not a call to action")
        if self.captions:
            for ch in self.captions.chunks:
                txt = " ".join(w["w"] for w in ch)
                if self.captions.f.getlength(txt.upper() if self.captions.upper else txt) > W - 100:
                    warn(f'caption chunk too wide, will be shrunk: "{txt}"')
        return WARNINGS

    def scene_at(self, t):
        for i, sc in enumerate(self.spec["scenes"]):
            if sc["_start"] <= t < sc["_start"] + sc["_dur"]:
                return i
        return len(self.spec["scenes"]) - 1

    def raw_frame(self, fi):
        t = fi / self.fps
        i = self.scene_at(t)
        sc = self.spec["scenes"][i]
        lt = t - sc["_start"]
        if self.style == "paper":  # stop-motion feel: animate "on twos" at 15 fps max
            step = 1 / 15
            lt = math.floor(lt / step) * step
        layout = sc.get("layout", "hook")
        cutaway = self.style == "presenter" and layout not in OVERLAY_LAYOUTS
        zoom = 1.0
        if self.style == "presenter" and not cutaway:
            zoom = float(sc.get("zoom", 1.12 if i % 2 else 1.0))
        f = self.bg.frame(t, fi, i, cutaway, zoom)
        is_last = i == len(self.spec["scenes"]) - 1
        if self.style == "3d" and self.spec.get("transitions", True):
            is_last = True  # no fade-out: the zoom-through transition carries the old scene away
        for el in sorted(self.els(i), key=lambda e: e.z):
            draw_el(f, el, lt, sc["_dur"], self.mat_style, is_last)
        return f, i, cutaway

    def swipe_sprite(self, i):
        key = ("swipe", i)
        if key not in self.scene_els:
            self.scene_els[key] = torn_sheet(W + 360, 2050, self.kit.acc(i), self.theme["surface"], seed=77 + i).rotate(
                -6, expand=True, resample=Image.BICUBIC)
        return self.scene_els[key]

    def frame(self, fi):
        """Scene frame + style transition + captions.

        paper: a torn-paper sheet sweeps up across the cut (0.4s, hides the hard cut)
        3d / cutaways: zoom-through crossfade from the previous scene (0.25s)
        presenter: hard cut with alternating punch-in zoom (the standard talking-head cut)"""
        t = fi / self.fps
        f, i, cutaway = self.raw_frame(fi)
        trans = self.spec.get("transitions", True)
        if trans and len(self.spec["scenes"]) > 1:
            starts = [sc["_start"] for sc in self.spec["scenes"][1:]]
            c = min(starts, key=lambda x: abs(x - t))
            d = t - c
            ci = self.scene_at(c + 1e-6)
            prev_cut = self.spec["scenes"][ci - 1].get("layout") not in OVERLAY_LAYOUTS if self.style == "presenter" else True
            this_cut = self.spec["scenes"][ci].get("layout") not in OVERLAY_LAYOUTS if self.style == "presenter" else True
            if self.mat_style == "paper" and self.style == "paper" and abs(d) < 0.24:
                sp = self.swipe_sprite(ci)  # taller than the frame: fully covers it at the cut
                p = ease_in_out((d + 0.24) / 0.48)
                y = int(H + 80 - p * (H + sp.height + 160))
                paste_clip(f, sp, (W - sp.width) // 2, y)
            elif (self.mat_style != "paper" or self.style == "presenter") and 0 <= d < 0.25 and (prev_cut or this_cut):
                p = ease_in_out(d / 0.25)
                prev, _, _ = self.raw_frame(max(0, int(round(c * self.fps)) - 1))
                z = 1 + 0.18 * p
                pw, ph = int(W / z), int(H / z)
                prev = prev.crop(((W - pw) // 2, (H - ph) // 2, (W + pw) // 2, (H + ph) // 2)).resize((W, H), Image.BILINEAR)
                z2 = 1.10 - 0.10 * p
                nw, nh = int(W / z2), int(H / z2)
                cur = f.crop(((W - nw) // 2, (H - nh) // 2, (W + nw) // 2, (H + nh) // 2)).resize((W, H), Image.BILINEAR)
                f = Image.blend(prev, cur, p)
        if self.captions:
            self.captions.draw(f, t)
        return f.convert("RGB")


def print_report(out_path):
    if WARNINGS:
        print("QUALITY WARNINGS (fix before delivering):")
        for w in WARNINGS:
            print("  - " + w)
    else:
        print("quality lint: no warnings")
    if out_path:
        with open(out_path + ".report.json", "w", encoding="utf-8") as fh:
            json.dump({"warnings": WARNINGS}, fh, ensure_ascii=False, indent=1)


# Export standard for Reels / TikTok / Shorts
EXPORT = dict(vcodec=["-c:v", "libx264", "-profile:v", "high", "-level:v", "4.2", "-pix_fmt", "yuv420p", "-preset", "medium"],
              acodec=["-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2"],
              )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec"); ap.add_argument("out", nargs="?")
    ap.add_argument("--still", type=float, help="render a single frame at this time (seconds)")
    ap.add_argument("--sheet", action="store_true", help="contact sheet with one frame per scene")
    ap.add_argument("--lint", action="store_true", help="only run the quality checks (no rendering)")
    ap.add_argument("--fps", type=int)
    ap.add_argument("--crf", type=int, default=18)
    a = ap.parse_args()
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} not found. Install ffmpeg (or `pip install imageio-ffmpeg` and put its binary on PATH).")
    with open(a.spec, encoding="utf-8") as fh:
        spec = json.load(fh)
    left = sorted(set(re.findall(r"\[(?:X|amount|group|short label|fact from your source)\]", json.dumps(spec, ensure_ascii=False))))
    if left:  # template placeholders from the guides must never reach a video as if they were data
        sys.exit(f"spec still contains placeholders {left}: replace them with real, sourced values (or remove the scene)")
    base = os.path.dirname(os.path.abspath(a.spec))
    r = Renderer(spec, base, a.fps)
    r.lint()
    if a.lint or not a.out:
        print_report(None); return
    if a.still is not None:
        r.frame(int(a.still * r.fps)).save(a.out); print(a.out); print_report(None); return
    if a.sheet:
        thumbs = []
        for sc in spec["scenes"]:
            tt = sc["_start"] + min(sc["_dur"] - 0.3, max(1.2, sc["_dur"] * 0.75))
            thumbs.append(r.frame(int(tt * r.fps)).resize((270, 480)))
        cols = min(4, len(thumbs)); rows = math.ceil(len(thumbs) / cols)
        sheet = Image.new("RGB", (cols * 280 + 10, rows * 490 + 10), (30, 30, 30))
        for j, th in enumerate(thumbs):
            sheet.paste(th, (10 + (j % cols) * 280, 10 + (j // cols) * 490))
        sheet.save(a.out); print(a.out); print_report(None); return
    n = int(math.ceil(r.total * r.fps))
    tmp_v = a.out + ".video.mp4"
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(r.fps),
                            "-i", "-"] + EXPORT["vcodec"] + ["-crf", str(a.crf), "-r", str(r.fps), "-g", str(r.fps * 2), tmp_v],
                           stdin=subprocess.PIPE)
    for fi in range(n):
        enc.stdin.write(r.frame(fi).tobytes())
        if fi % (r.fps * 5) == 0:
            print(f"  frame {fi}/{n}", flush=True)
    enc.stdin.close(); enc.wait()
    info = {"notes": []}
    wav = build_audio(spec, r.total, base, a.out + ".audio.wav", info)
    if wav:
        audio_in = ["-i", wav]
    else:    # always ship an AAC track: some apps reject or mute video-only files
        audio_in = ["-f", "lavfi", "-t", f"{r.total:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    mux = lambda src_audio, extra=[]: subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp_v] + src_audio +
                                                     ["-map", "0:v", "-map", "1:a", "-c:v", "copy"] + extra + EXPORT["acodec"] +
                                                     ["-shortest", "-movflags", "+faststart", a.out], check=True)
    mux(audio_in)
    lufs, tp = measure_output(a.out) if wav else (None, None)
    # loudness is verified on the exported file; one corrective pass if AAC encoding moved it
    if wav and lufs is not None and lufs > -70 and (abs(lufs - TARGET_LUFS) > 1.0 or (tp is not None and tp > -1.0)):
        gain = TARGET_LUFS - lufs
        if tp is not None and tp + gain > -1.0:
            gain = -1.0 - tp
        mux(["-i", wav], ["-af", f"volume={gain:.2f}dB,alimiter=limit=0.85:level=false"])
        info["notes"].append(f"loudness corrected after export by {gain:+.1f} dB")
        lufs, tp = measure_output(a.out)
    if wav:
        os.remove(wav)
    os.remove(tmp_v)
    side = {"file": os.path.basename(a.out), "fps": r.fps, "width": W, "height": H, "duration": round(r.total, 3),
            "style": r.style, "dark_theme": luminance(r.theme["bg"]) < 70 and not spec.get("background_video"),
            "has_voice": info.get("has_voice", False), "has_music": info.get("has_music", False),
            "speech_windows": speech_windows(r.words) if info.get("has_voice") else [],
            "intended_pauses": spec.get("intended_pauses", []),
            "narration_text": info.get("narration_text"),
            "language": spec.get("language") or (spec.get("voice") or {}).get("language"),
            "audio_bitrate_target": 256000,
            "loudness": {"integrated_lufs": lufs, "true_peak_dbtp": tp, "target_lufs": TARGET_LUFS},
            "notes": info["notes"], "warnings": WARNINGS}
    with open(a.out + ".render.json", "w", encoding="utf-8") as fh:
        json.dump(side, fh, ensure_ascii=False, indent=1)
    print(f"done: {a.out} ({r.total:.1f}s, {n} frames, 1080x1920 H.264 + AAC 48 kHz)"
          + (f", {lufs:.1f} LUFS / {tp:.1f} dBTP measured" if lufs is not None and lufs > -70 else ""))
    for nt in info["notes"]:
        print("  note: " + nt)
    print_report(None)


if __name__ == "__main__":
    main()
