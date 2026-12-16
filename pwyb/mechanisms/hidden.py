"""Figure-ground: a symbol hidden by texture (orientation / density / color shade),
or a Rubin vase-faces figure generated from a random profile."""
import math
import numpy as np
from PIL import Image, ImageDraw
from .base import Mechanism, Seg
from ..gfx import Stage, font, ease, col

SYMBOLS = list("2345679") + list("AEHKMRSWXZ") + ["heart", "star", "arrow"]
CUES = ["orientation", "density", "shade"]
TEXTURES = ["dashes", "crosses", "dots"]
PROFILES = ["roman", "button", "long", "pout"]


class Hidden(Mechanism):
    name = "hidden"
    family = "Figure-ground"

    def design(self, rng, taken):
        def build():
            if rng.random() < 0.2:
                return {"mech": self.name, "subtype": "rubin", "profile": rng.choice(PROFILES),
                        "figure_first": rng.choice(["vase", "faces"])}
            tex = rng.choice(TEXTURES)
            cue = rng.choice([c for c in CUES if not (tex == "dots" and c == "orientation")])
            return {"mech": self.name, "subtype": "hidden", "symbol": rng.choice(SYMBOLS), "cue": cue, "texture": tex}
        structure, fp = self.pick_unique(rng, taken, build)
        if not structure:
            return None
        spec = {"structure": structure, "fingerprint": fp, "seed": rng.randrange(1 << 30),
                "colors": rng.sample(["blue", "pink", "lime", "purple"], 2)}
        if structure["subtype"] == "hidden":
            sym = structure["symbol"]
            kind = "number" if sym.isdigit() else "letter" if len(sym) == 1 else "shape"
            spec.update(kind=kind, solution=f"The hidden {kind} is {sym.upper() if kind != 'shape' else 'a ' + sym}",
                        observe=f"find the hidden {kind}")
        else:
            spec.update(kind="figure", solution="Both: a vase and two faces", observe="vase or faces")
        return spec

    # ----- texture field -----
    def _mask(self, spec):
        m = Image.new("L", (1000, 920), 0)
        d = ImageDraw.Draw(m)
        sym = spec["structure"]["symbol"]
        if sym == "heart":
            pts = [(500 + 330 * (16 * math.sin(t) ** 3) / 16, 440 - 330 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 16)
                   for t in [i * 2 * math.pi / 100 for i in range(100)]]
            d.polygon(pts, fill=255)
        elif sym == "star":
            pts = [(500 + (380 if i % 2 == 0 else 160) * math.cos(-math.pi / 2 + i * math.pi / 5),
                    470 + (380 if i % 2 == 0 else 160) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)]
            d.polygon(pts, fill=255)
        elif sym == "arrow":
            d.polygon([(150, 380), (560, 380), (560, 230), (860, 460), (560, 690), (560, 540), (150, 540)], fill=255)
        else:
            d.text((500, 470), sym, font=font(760), fill=255, anchor="mm")
        return np.array(m) > 128

    def _elements(self, spec):
        rng = np.random.default_rng(spec["seed"])
        mask = self._mask(spec)
        s = spec["structure"]
        els = []
        step = 30
        for y in range(25, 900, step):
            for x in range(25, 980, step):
                jx, jy = rng.uniform(-6, 6, 2)
                px, py = x + jx, y + jy
                inside = bool(mask[min(919, int(py)), min(999, int(px))])
                base = rng.uniform(0, math.pi)
                if s["cue"] == "orientation":
                    ang = (math.pi / 4 if inside else -math.pi / 4) + rng.uniform(-0.25, 0.25)
                else:
                    ang = base
                keep = True
                if s["cue"] == "density":
                    keep = rng.random() < (0.95 if inside else 0.62)
                if keep:
                    els.append((px, py, ang, inside, rng.uniform(0, 2 * math.pi)))
        return els

    def _draw_field(self, spec, st, dim_out=0.0, jiggle=0.0, t=0.0):
        s = spec["structure"]
        c1, c2 = spec["colors"]
        for (x, y, ang, inside, ph) in spec.setdefault("_els", self._elements(spec)):
            a = 255 if inside else int(255 * (1 - 0.82 * dim_out))
            color = c1
            if s["cue"] == "shade" and inside:
                color = tuple(min(255, int(v * 0.72 + 70)) for v in col(c1)[:3])
            if jiggle and inside:
                x += 5 * jiggle * math.sin(2 * math.pi * 1.2 * t)
            if s["texture"] == "dots":
                st.circle((x, y), 7, fill=color, a_=a)
            else:
                dx, dy = 11 * math.cos(ang), 11 * math.sin(ang)
                st.line((x - dx, y - dy), (x + dx, y + dy), 5, color, a_=a, round_caps=False)
                if s["texture"] == "crosses":
                    st.line((x + dy * 0.6, y - dx * 0.6), (x - dy * 0.6, y + dx * 0.6), 4, color, a_=a, round_caps=False)

    # ----- rubin -----
    def _profile_pts(self, spec):
        p = spec["structure"]["profile"]
        # x offset of the face edge from the centre line as a function of y (0..1)
        nose = {"roman": 0.16, "button": 0.10, "long": 0.2, "pout": 0.12}[p]
        lip = {"roman": 0.07, "button": 0.08, "long": 0.06, "pout": 0.12}[p]
        def edge(v):
            w = 0.30
            w -= nose * math.exp(-((v - 0.42) / 0.06) ** 2)
            w -= lip * math.exp(-((v - 0.62) / 0.03) ** 2)
            w -= 0.05 * math.exp(-((v - 0.69) / 0.025) ** 2)
            w += 0.06 * math.exp(-((v - 0.24) / 0.05) ** 2)  # brow
            w -= 0.05 * (v - 0.8) * (v > 0.8)
            return w
        return [(500 - edge(i / 100) * 1000 * 0.9, 40 + i * 8.4) for i in range(101)]

    def _draw_rubin(self, spec, st, swap=0.0):
        left = self._profile_pts(spec)
        right = [(1000 - x, y) for x, y in left]
        vase = left + right[::-1]
        fg, bg = spec["colors"]
        if spec["structure"]["figure_first"] == "faces":
            fg, bg = bg, fg
        st.rect((40, 40, 960, 880), fill=bg)
        st.poly(vase, fill=fg)

    # ----- script -----
    def script(self, spec, rng):
        s = spec["structure"]
        if s["subtype"] == "rubin":
            first = s["figure_first"]
            other = "two faces" if first == "vase" else "a vase"
            return [
                Seg("hook", "What do you see first? A *vase*, or *two faces*?", "show", hold=1.2, sfx="pop"),
                Seg("rules", "Say it out loud. Your first answer counts.", "show", hold=2.0, stretch=True),
                Seg("think", f"Now try to see {other}. Look at the edges, not the middle.", "show", hold=2.5, stretch=True),
                Seg("event", "Watch. I'll swap the colors.", "swap", hold=1.5, min_dur=3.0, sfx="whoosh"),
                Seg("answer", "It's *both*. Same outline, two pictures.", "outline", hold=1.0, sfx="ding"),
                Seg("explain", "Your brain decides what is the object and what is the background. It can only hold one at a time.", "outline", hold=0.8),
                Seg("replay", "Watch again and try to see both at once. Can you?", "replay", hold=0.4, min_dur=3.0),
            ]
        kind = spec["kind"]
        hint = {"orientation": "Look at which way the little lines point.",
                "density": "Look for the area where it's more crowded.",
                "shade": "Look for a slightly different shade."}[s["cue"]]
        return [
            Seg("hook", rng.choice([f"There's a hidden *{kind}* in here. Can you find it?",
                                    f"Find the hidden *{kind}*. It's right in front of you."]), "show", hold=1.2, sfx="pop"),
            Seg("rules", "Don't zoom in. Just look.", "show", hold=2.2, stretch=True),
            Seg("hint", f"Hint. {hint}", "show", hold=2.6, stretch=True),
            Seg("lock", "Got it? Comment before the reveal.", "show", hold=1.4, stretch=True, sfx="tick"),
            Seg("event", "Now watch. Only the hidden part will move.", "jiggle", hold=2.0, min_dur=3.5, sfx="whoosh"),
            Seg("answer", f"It's {'the letter ' if kind == 'letter' else 'the number ' if kind == 'number' else 'a '}*{s['symbol'].upper() if kind != 'shape' else s['symbol']}*.",
                "reveal", hold=1.0, sfx="ding"),
            Seg("explain", "Your brain groups things that look alike, or move together. That's how a shape pops out from the background.",
                "reveal", hold=0.8),
            Seg("replay", "Replay it. Now you can't unsee it.", "replay", hold=0.6, min_dur=3.0),
        ]

    def is_static(self, state):
        return state in ("show", "reveal", "outline")

    def draw(self, spec, st, state, p, t, T):
        s = spec["structure"]
        if s["subtype"] == "rubin":
            if state == "swap":
                if p > 0.35:
                    spec2 = dict(spec, colors=spec["colors"][::-1])
                    self._draw_rubin(spec2, st)
                else:
                    self._draw_rubin(spec, st)
            elif state == "outline":
                st.rect((40, 40, 960, 880), fill=(20, 20, 30))
                left = self._profile_pts(spec)
                st.polyline(left, 10, "ink"); st.polyline([(1000 - x, y) for x, y in left], 10, "ink")
                st.text((500, 460), "VASE", 64, "lime"); st.text((150, 460), "FACE", 44, "pink"); st.text((850, 460), "FACE", 44, "pink")
            else:
                self._draw_rubin(spec, st)
            return
        if state == "jiggle":
            self._draw_field(spec, st, jiggle=ease(p / 0.2), t=t)
        elif state == "reveal":
            self._draw_field(spec, st, dim_out=1.0)
        elif state == "replay":
            self._draw_field(spec, st, dim_out=1 - ease(p / 0.4))
        else:
            self._draw_field(spec, st)

    def verify(self, spec):
        if spec["structure"]["subtype"] != "hidden":
            return []
        m = self._mask(spec)
        frac = m.mean()
        return [] if 0.06 < frac < 0.6 else [f"hidden symbol coverage {frac:.2f} out of range"]

    def meta(self, spec, rng):
        if spec["structure"]["subtype"] == "rubin":
            return {"title": "Vase or two faces? What you see first says nothing bad about you",
                    "caption": "Vase or faces? Tell us what you saw first. This is a figure-ground illusion: your brain picks one part as the object and the rest as background.",
                    "tags": ["rubin vase", "figure ground", "optical illusion"]}
        k = spec["kind"]
        return {"title": rng.choice([f"Can you find the hidden {k}?", f"There's a {k} hiding here. Spot it?"]),
                "caption": f"Find the hidden {k} and comment it before the reveal. Your brain groups similar or moving pieces into one shape.",
                "tags": ["hidden image", "brain test", "optical illusion"]}
