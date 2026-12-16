"""Odd one out: visual search for one item that differs (mirror, rotation, missing part, shade)."""
import math
from .base import Mechanism, Seg
from ..gfx import ease, col

ICONS = ["eye", "arrow", "clock", "key", "bd", "69", "pq", "jigsaw", "bulb", "moon"]
DIFFS = ["mirror", "rotate", "missing", "shade"]
GRIDS = ["6x7", "7x9", "8x10"]
HINTS = ["half", "quadrant", "row"]
VALID = {  # which differences make sense for each icon
    "eye": ["mirror", "missing", "shade"], "arrow": ["rotate", "missing", "shade"],
    "clock": ["mirror", "rotate", "missing"], "key": ["mirror", "missing", "shade"],
    "bd": ["mirror"], "69": ["rotate"], "pq": ["mirror"], "jigsaw": ["mirror", "rotate", "shade"],
    "bulb": ["missing", "shade", "rotate"], "moon": ["mirror", "shade", "missing"],
}


class OddOne(Mechanism):
    name = "oddone"
    family = "Odd one out"

    def design(self, rng, taken):
        def build():
            icon = rng.choice(ICONS)
            return {"mech": self.name, "icon": icon, "diff": rng.choice(VALID[icon]),
                    "grid": rng.choice(GRIDS), "hint": rng.choice(HINTS)}
        structure, fp = self.pick_unique(rng, taken, build)
        if not structure:
            return None
        cols, rows = map(int, structure["grid"].split("x"))
        odd = (rng.randrange(rows), rng.randrange(cols))
        return {"structure": structure, "fingerprint": fp, "rows": rows, "cols": cols, "odd": list(odd),
                "color": rng.choice(["blue", "pink", "lime", "purple"]),
                "solution": f"Row {odd[0] + 1}, column {odd[1] + 1}", "observe": "find the odd one out"}

    def _cell(self, spec, r, c):
        cols, rows = spec["cols"], spec["rows"]
        cw, ch = 900 / cols, 820 / rows
        return 50 + cw * (c + 0.5), 50 + ch * (r + 0.5), min(cw, ch) * 0.42

    def _icon(self, st, spec, x, y, s, odd, a=255):
        icon, diff = spec["structure"]["icon"], spec["structure"]["diff"]
        color = spec["color"]
        if odd and diff == "shade":
            cc = col(color)[:3]
            color = tuple(min(255, int(v * 0.7 + 75)) for v in cc)
        flip = -1 if (odd and diff == "mirror") else 1
        rotd = math.radians(25) if (odd and diff == "rotate") else 0
        miss = odd and diff == "missing"
        def P(px, py):  # local coords -1..1 -> stage
            px *= flip
            rx = px * math.cos(rotd) - py * math.sin(rotd)
            ry = px * math.sin(rotd) + py * math.cos(rotd)
            return (x + rx * s, y + ry * s)
        w = max(3, s * 0.13)
        if icon == "eye":
            pts = [P(-1 + 2 * i / 20, -0.55 * math.sin(math.pi * i / 20)) for i in range(21)] + \
                  [P(1 - 2 * i / 20, 0.55 * math.sin(math.pi * i / 20)) for i in range(21)]
            st.poly(pts, fill="ink", a_=a)
            st.circle(P(0.15, 0), s * 0.35, fill=color, a_=a)
            if not miss:
                st.circle(P(0.3, -0.12), s * 0.1, fill="ink", a_=a)
        elif icon == "arrow":
            st.line(P(-0.9, 0), P(0.6, 0), w * 1.2, color, a_=a)
            st.poly([P(0.95, 0), P(0.35, -0.5), P(0.35, 0.5)], fill=color, a_=a)
            if not miss:
                st.line(P(-0.9, 0), P(-1.0, -0.4), w, color, a_=a); st.line(P(-0.9, 0), P(-1.0, 0.4), w, color, a_=a)
        elif icon == "clock":
            st.circle((x, y), s, outline=color, w=w, a_=a)
            st.line((x, y), P(0, -0.7), w, color, a_=a)
            if not miss:
                st.line((x, y), P(0.5, 0.1), w, color, a_=a)
        elif icon == "key":
            st.circle(P(-0.55, 0), s * 0.38, outline=color, w=w, a_=a)
            st.line(P(-0.18, 0), P(0.95, 0), w, color, a_=a)
            st.line(P(0.6, 0), P(0.6, 0.35), w, color, a_=a)
            if not miss:
                st.line(P(0.85, 0), P(0.85, 0.35), w, color, a_=a)
        elif icon in ("bd", "69", "pq"):
            ch = {"bd": ("b", "d"), "69": ("6", "9"), "pq": ("p", "q")}[icon]
            st.text((x, y), ch[1] if odd else ch[0], s * 2.0, color, a_=a)
        elif icon == "jigsaw":
            st.rect((x - s * 0.7, y - s * 0.6, x + s * 0.7, y + s * 0.8), fill=color, r=s * 0.15, a_=a)
            st.circle(P(0, -0.75), s * 0.3, fill=color, a_=a)
            st.circle(P(0.85, 0.1), s * 0.28, fill=color, a_=a)
        elif icon == "bulb":
            st.circle(P(0, -0.25), s * 0.6, fill=color, a_=a)
            st.rect((x - s * 0.3, y + s * 0.3, x + s * 0.3, y + s * 0.8), fill="grey", a_=a) if not rotd else \
                st.poly([P(-0.3, 0.3), P(0.3, 0.3), P(0.3, 0.8), P(-0.3, 0.8)], fill="grey", a_=a)
            if not miss:
                st.line(P(-0.15, -0.3), P(0.15, -0.3), w * 0.7, "ink", a_=a)
        elif icon == "moon":
            st.circle(P(0, 0), s * 0.85, fill=color, a_=a)
            st.circle(P(0.4, -0.2), s * 0.7, fill="bg", a_=a)
            if not miss:
                st.circle(P(-0.75, -0.75), s * 0.15, fill="ink", a_=a)

    def _hint_region(self, spec):
        r0, c0 = spec["odd"]
        h = spec["structure"]["hint"]
        R, Cn = spec["rows"], spec["cols"]
        if h == "half":
            return (0, R // 2, 0, Cn) if r0 < R // 2 else (R // 2, R, 0, Cn)
        if h == "quadrant":
            rr = (0, R // 2) if r0 < R // 2 else (R // 2, R)
            cc = (0, Cn // 2) if c0 < Cn // 2 else (Cn // 2, Cn)
            return (rr[0], rr[1], cc[0], cc[1])
        return (r0, r0 + 1, 0, Cn)

    def draw(self, spec, st, state, p, t, T):
        R, Cn = spec["rows"], spec["cols"]
        reg = self._hint_region(spec)
        hint_a = {"hint": ease(p / 0.3)}.get(state, 0.0)
        rev = {"answer": 1.0, "replay": 1 - ease(p / 0.4)}.get(state, 0.0)
        for r in range(R):
            for c in range(Cn):
                x, y, s = self._cell(spec, r, c)
                odd = [r, c] == spec["odd"]
                inside = reg[0] <= r < reg[1] and reg[2] <= c < reg[3]
                a = 255
                if not inside:
                    a = int(255 * (1 - 0.75 * hint_a))
                if rev and not odd:
                    a = int(a * (1 - 0.8 * rev))
                self._icon(st, spec, x, y, s, odd, a)
        if state == "search":
            st.rect((100, 890, 100 + 800 * (1 - p), 904), fill="orange", r=7)
        if rev:
            x, y, s = self._cell(spec, *spec["odd"])
            st.circle((x, y), s * 1.55, outline="orange", w=8, a_=int(255 * rev))

    def is_static(self, state):
        return state in ("show", "answer")

    def script(self, spec, rng):
        s = spec["structure"]
        dname = {"mirror": "flipped", "rotate": "turned", "missing": "missing a piece", "shade": "a slightly different color"}[s["diff"]]
        hint = {"half": "Hint. It's in this half.", "quadrant": "Hint. It's in this corner.", "row": "Big hint. It's in this row."}[s["hint"]]
        return [
            Seg("hook", rng.choice(["Find the *odd one out*.", "One of these is *different*. Find it."]), "show", hold=0.8, sfx="pop"),
            Seg("rules", "You've got until the bar runs out.", "search", hold=7.5, min_dur=9.0, stretch=True),
            Seg("hint", hint, "hint", hold=3.5, stretch=True, sfx="tick"),
            Seg("answer", f"*There* it is. Row {spec['odd'][0] + 1}, column {spec['odd'][1] + 1}. It's {dname}.", "answer", hold=1.2, sfx="ding"),
            Seg("explain", "When things look almost the same, your brain groups them together, and the odd one hides in the crowd.", "answer", hold=0.8),
            Seg("time", "Did you find it before the hint? Tell me your time.", "answer", hold=1.0),
            Seg("replay", "Replay it and see how fast your eyes jump to it now.", "replay", hold=0.6, min_dur=3.0),
        ]

    def verify(self, spec):
        r, c = spec["odd"]
        ok = 0 <= r < spec["rows"] and 0 <= c < spec["cols"]
        return [] if ok else ["odd position out of grid"]

    def meta(self, spec, rng):
        return {"title": rng.choice(["Find the odd one out before the timer ends", "Only sharp eyes find the odd one here"]),
                "caption": "Find the odd one out before the bar runs out, and comment your time. When items look almost the same, the different one hides in the crowd.",
                "tags": ["odd one out", "spot the difference", "brain test"]}
