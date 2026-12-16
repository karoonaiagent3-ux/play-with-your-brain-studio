"""Bistable motion: dot shapes rotating with no depth cue (can be seen spinning either
way), and the barber-pole aperture illusion."""
import math
import numpy as np
from .base import Mechanism, Seg
from ..gfx import ease, lerp

SHAPES = ["sphere", "cylinder", "torus", "helix"]
AXES = ["vertical", "horizontal"]
REVEAL = ["front_first", "back_first"]
APERTURES = ["tall", "wide", "circle"]


class Bistable(Mechanism):
    name = "bistable"
    family = "Ambiguous motion direction"

    def design(self, rng, taken):
        def build():
            if rng.random() < 0.3:
                return {"mech": self.name, "subtype": "barber", "aperture": rng.choice(APERTURES),
                        "stripe": rng.choice(["thin", "thick"])}
            return {"mech": self.name, "subtype": "sfm", "shape": rng.choice(SHAPES),
                    "axis": rng.choice(AXES), "reveal": rng.choice(REVEAL)}
        structure, fp = self.pick_unique(rng, taken, build)
        if not structure:
            return None
        spec = {"structure": structure, "fingerprint": fp, "seed": rng.randrange(1 << 30),
                "colors": rng.sample(["blue", "pink", "lime", "purple"], 2), "period": 4.0}
        if structure["subtype"] == "sfm":
            spec.update(solution="Both directions are correct: there is no depth information",
                        observe="which way it spins")
        else:
            truth = {"tall": "sideways (they really move diagonally)", "wide": "sideways (they really move diagonally)",
                     "circle": "diagonally"}[structure["aperture"]]
            spec.update(solution=f"The stripes move diagonally; the window shape changes what you see",
                        observe="which way the stripes move")
        return spec

    def _points(self, spec):
        rng = np.random.default_rng(spec["seed"])
        s = spec["structure"]["shape"]
        n = 420
        if s == "sphere":
            v = rng.normal(size=(n, 3)); v /= np.linalg.norm(v, axis=1, keepdims=True)
        elif s == "cylinder":
            a = rng.uniform(0, 2 * np.pi, n); v = np.stack([np.cos(a), rng.uniform(-1.1, 1.1, n), np.sin(a)], 1)
        elif s == "torus":
            a, b = rng.uniform(0, 2 * np.pi, (2, n))
            v = np.stack([(0.8 + 0.3 * np.cos(b)) * np.cos(a), 0.3 * np.sin(b), (0.8 + 0.3 * np.cos(b)) * np.sin(a)], 1)
            v = v[:, [0, 1, 2]]
            v[:, 1] *= 1.0
            # tilt so the ring is seen at an angle
            c, s_ = math.cos(0.5), math.sin(0.5)
            y, z = v[:, 1] * c - v[:, 2] * s_, v[:, 1] * s_ + v[:, 2] * c
            v[:, 1], v[:, 2] = y, z
        elif s == "helix":
            tt = np.linspace(0, 6 * np.pi, n)
            v = np.stack([np.cos(tt), np.linspace(-1.1, 1.1, n), np.sin(tt)], 1)
        else:  # cube edges
            pts = []
            for _ in range(n):
                e = rng.integers(0, 12); u = rng.uniform(-1, 1)
                a, b = [(-1, -1), (-1, 1), (1, -1), (1, 1)][e % 4]
                p = [a, b]; p.insert(e // 4, u); pts.append(p)
            v = np.array(pts, float) * 0.75
        return v

    def _draw_sfm(self, spec, st, t, depth=0):
        v = spec.setdefault("_pts", self._points(spec))
        ang = 2 * math.pi * t / spec["period"]
        c, s = math.cos(ang), math.sin(ang)
        vertical = spec["structure"]["axis"] == "vertical"
        if vertical:
            x = v[:, 0] * c + v[:, 2] * s; z = -v[:, 0] * s + v[:, 2] * c; y = v[:, 1]
        else:
            y = v[:, 1] * c + v[:, 2] * s; z = -v[:, 1] * s + v[:, 2] * c; x = v[:, 0]
        R = 330
        order = np.argsort(z * (depth or 1))
        for i in order:
            px, py = 500 + R * x[i], 460 + R * y[i]
            if depth:
                near = (z[i] * depth + 1) / 2   # 0 far .. 1 near
                r = 5 + 8 * near; a = int(70 + 185 * near)
                color = spec["colors"][0] if near > 0.5 else spec["colors"][1]
            else:
                r, a, color = 8, 255, spec["colors"][0]
            st.circle((px, py), r, fill=color, a_=a)
        st.circle((500, 460), 12, fill="orange")

    def _draw_barber(self, spec, st, t, open_=0.0):
        ap = spec["structure"]["aperture"]
        w = 34 if spec["structure"]["stripe"] == "thin" else 60
        # stripes at 45 degrees moving to the right (true motion = horizontal)
        speed = 2 * w / spec["period"] * 2
        off = (t * speed) % (2 * w)
        if ap == "tall":
            box = (lerp(380, 120, open_), 60, lerp(620, 880, open_), 860)
        elif ap == "wide":
            box = (100, lerp(360, 100, open_), 900, lerp(560, 820, open_))
        else:
            box = (lerp(330, 120, open_), lerp(290, 60, open_), lerp(670, 880, open_), lerp(630, 860, open_))
        x0, y0, x1, y1 = box
        for k in range(-30, 40):
            xs = x0 - (y1 - y0) + k * 2 * w + off
            pts = [(xs, y1), (xs + w, y1), (xs + w + (y1 - y0), y0), (xs + (y1 - y0), y0)]
            if xs > x1 + 10 or xs + w + (y1 - y0) < x0 - 10:
                continue
            st.poly(pts, fill=spec["colors"][0])
        # mask outside aperture with stage background color panels
        bg = (24, 6, 36)
        st.rect((0, 0, 1000, y0), fill=bg); st.rect((0, y1, 1000, 920), fill=bg)
        st.rect((0, y0, x0, y1), fill=bg); st.rect((x1, y0, 1000, y1), fill=bg)
        if ap == "circle":
            # cut circle: draw thick ring of bg color around the inscribed circle
            cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2
            st.circle((cx, cy), r + 200, outline=bg, w=400)
        st.rect((x0, y0, x1, y1), outline="ink", w=4, r=0 if ap != "circle" else 0) if ap != "circle" else st.circle(((x0 + x1) / 2, (y0 + y1) / 2), (x1 - x0) / 2, outline="ink", w=4)

    def script(self, spec, rng):
        s = spec["structure"]
        if s["subtype"] == "sfm":
            lr = "left or right" if s["axis"] == "vertical" else "toward you or away"
            first, second = ("front", "back") if s["reveal"] == "front_first" else ("back", "front")
            return [
                Seg("hook", f"Which way is it spinning? *{lr.split(' or ')[0].capitalize()}*, or *{lr.split(' or ')[1]}*?", "spin", hold=1.4, sfx="pop"),
                Seg("rules", "Keep your eyes on the orange dot.", "spin", hold=2.4, stretch=True),
                Seg("think", "Keep watching. It might suddenly flip.", "spin", hold=3.0, stretch=True),
                Seg("lock", "Which way is it going for you right now?", "spin", hold=2.0, stretch=True, sfx="tick"),
                Seg("event", f"Now I'll make the {first} dots big and bright.", "depthA", hold=2.2, min_dur=4.0, sfx="whoosh"),
                Seg("flip", f"And now the {second} dots.", "depthB", hold=2.2, min_dur=4.0),
                Seg("answer", "Same dots. Opposite spin. *Both* answers are right.", "flat", hold=1.0, sfx="ding"),
                Seg("explain", "With no depth clues, your brain has to guess what's in front. And it can change its guess.", "flat", hold=0.6),
                Seg("replay", "Watch again and try to flip it on purpose.", "spin", hold=0.6, min_dur=3.0),
            ]
        ap = s["aperture"]
        guess = {"tall": "up or down", "wide": "left or right", "circle": "which way"}[ap]
        return [
            Seg("hook", "Which way are the stripes moving?", "show", hold=1.4, sfx="pop"),
            Seg("rules", f"Up, down, left, right? Pick one.", "show", hold=2.4, stretch=True),
            Seg("think", "Look at the middle, not the edges.", "show", hold=3.0, stretch=True),
            Seg("lock", "Lock in your answer.", "show", hold=1.8, stretch=True, sfx="tick"),
            Seg("event", "Now I'll open the window.", "open", hold=2.0, min_dur=4.0, sfx="whoosh"),
            Seg("answer", "They were moving *diagonally* the whole time.", "opened", hold=1.0, sfx="ding"),
            Seg("explain", "Inside a window, your brain can't see the stripe ends, so it guesses the motion from the window's shape.", "opened", hold=0.6),
            Seg("replay", "Replay it and watch the stripes change direction in your head.", "close", hold=0.6, min_dur=3.0),
        ]

    def draw(self, spec, st, state, p, t, T):
        g = T["t"]
        s = spec["structure"]
        if s["subtype"] == "sfm":
            sign = 1 if s["reveal"] == "front_first" else -1
            d = {"depthA": sign, "depthB": -sign}.get(state, 0)
            self._draw_sfm(spec, st, g, depth=d)
        else:
            o = {"open": ease(p / 0.5), "opened": 1.0, "close": 1 - ease(p / 0.45)}.get(state, 0.0)
            self._draw_barber(spec, st, g, open_=o)

    def meta(self, spec, rng):
        if spec["structure"]["subtype"] == "sfm":
            return {"title": "Which way is it spinning? Both answers are right",
                    "caption": "Left or right? Tell us which way you saw it spin first. With no depth clues, your brain has to guess, and it can flip.",
                    "tags": ["spinning illusion", "bistable", "optical illusion"]}
        return {"title": "Which way are these stripes moving? Wrong, probably",
                "caption": "Up, down or sideways? Comment before the window opens. This is the barber-pole illusion.",
                "tags": ["barber pole illusion", "motion illusion", "optical illusion"]}
