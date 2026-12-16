"""Small vector-ish drawing layer on top of PIL with 2x supersampling for clean edges."""
from functools import lru_cache
import math
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from . import config as cfg

SS = 2  # supersampling factor for the stage


@lru_cache(maxsize=64)
def font(size, bold=False):
    return ImageFont.truetype(cfg.FONT_B if bold else cfg.FONT_XB, int(size))


def col(c, a=255):
    if isinstance(c, str):
        c = cfg.C[c]
    return tuple(c[:3]) + (a,)


def mix(a, b, t):
    a, b = col(a), col(b)
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(4))


class Stage:
    """Drawing surface in stage units (default 1000 x 920), rendered at SS x."""

    def __init__(self, w=1000, h=920, bg=None):
        self.w, self.h = w, h
        self.img = Image.new("RGBA", (w * SS, h * SS), col(bg) if bg else (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def _p(self, p):
        return (p[0] * SS, p[1] * SS)

    def line(self, a, b, w, c, a_=255, round_caps=True):
        self.d.line([self._p(a), self._p(b)], fill=col(c, a_), width=max(1, int(w * SS)))
        if round_caps:
            for p in (a, b):
                self.circle(p, w / 2, c, a_=a_)

    def polyline(self, pts, w, c, a_=255):
        self.d.line([self._p(p) for p in pts], fill=col(c, a_), width=max(1, int(w * SS)), joint="curve")

    def circle(self, c, r, fill=None, outline=None, w=0, a_=255):
        x, y = c
        box = [(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS]
        self.d.ellipse(box, fill=col(fill, a_) if fill else None,
                       outline=col(outline, a_) if outline else None, width=int(w * SS))

    def rect(self, box, fill=None, outline=None, w=0, r=0, a_=255):
        b = [v * SS for v in box]
        self.d.rounded_rectangle(b, radius=r * SS, fill=col(fill, a_) if fill else None,
                                 outline=col(outline, a_) if outline else None, width=int(w * SS))

    def poly(self, pts, fill=None, outline=None, w=0, a_=255):
        self.d.polygon([self._p(p) for p in pts], fill=col(fill, a_) if fill else None,
                       outline=col(outline, a_) if outline else None, width=int(w * SS))

    def arc(self, c, r, a0, a1, w, color, a_=255):
        x, y = c
        box = [(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS]
        self.d.arc(box, a0, a1, fill=col(color, a_), width=int(w * SS))

    def text(self, xy, s, size, c="ink", anchor="mm", a_=255, stroke=0, stroke_c="bg"):
        self.d.text(self._p(xy), s, font=font(size * SS), fill=col(c, a_), anchor=anchor,
                    stroke_width=int(stroke * SS), stroke_fill=col(stroke_c, a_))

    def paste(self, im, xy):
        self.img.alpha_composite(im, (int(xy[0] * SS), int(xy[1] * SS)))

    def final(self):
        return self.img.resize((self.w, self.h), Image.LANCZOS)


def glow(im, radius=10, strength=1.0):
    """Neon glow: blur the layer and put it under itself."""
    g = im.filter(ImageFilter.GaussianBlur(radius))
    if strength != 1.0:
        a = g.getchannel("A").point(lambda v: min(255, int(v * strength)))
        g.putalpha(a)
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.alpha_composite(g)
    out.alpha_composite(im)
    return out


def wrap(text, size, max_w, bold=False):
    f = font(size, bold)
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if f.getlength(t.replace("*", "")) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def rich_line(draw, xy, line, size, base="ink", hi="lime", anchor_center=True, stroke=0):
    """Draw a line where *words* are highlighted. xy is the line center (x) and middle (y)."""
    f = font(size)
    parts, on = [], False
    for i, chunk in enumerate(line.split("*")):
        if chunk:
            parts.append((chunk, on))
        on = not on
    total = sum(f.getlength(p) for p, _ in parts)
    x = xy[0] - total / 2 if anchor_center else xy[0]
    for p, h in parts:
        draw.text((x, xy[1]), p, font=f, fill=col(hi if h else base), anchor="lm",
                  stroke_width=stroke, stroke_fill=col("bg"))
        x += f.getlength(p)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def rot(p, ang, c=(0, 0)):
    s, co = math.sin(ang), math.cos(ang)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * co - y * s, c[1] + x * s + y * co)
