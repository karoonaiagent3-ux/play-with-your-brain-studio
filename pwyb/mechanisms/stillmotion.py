"""Illusory motion in a still image (peripheral drift). Every frame of the puzzle part is
the SAME picture: repeating black -> dark -> white -> light steps make it seem to turn or
slide. No flashing: the image never changes until the reveal fades its contrast away."""
import math
from .base import Mechanism, Seg
from ..gfx import ease

PALETTES = {  # name -> (dark tone, light tone)
    "blue_yellow": ((20, 70, 200), (250, 215, 40)),
    "purple_lime": ((100, 40, 170), (184, 250, 0)),
    "red_cyan": ((190, 30, 50), (80, 220, 235)),
    "pink_green": ((210, 40, 140), (120, 230, 120)),
}
GREY = (128, 128, 128)


def blend(c, t):
    """Move color c toward mid grey by t (0 = original, 1 = grey)."""
    return tuple(int(c[i] + (GREY[i] - c[i]) * t) for i in range(3))


class StillMotion(Mechanism):
    name = "stillmotion"
    family = "Illusory motion (still image)"

    def design(self, rng, taken):
        def build():
            sub = rng.choice(["rings", "discs", "waves"])
            s = {"mech": self.name, "subtype": sub, "palette": rng.choice(sorted(PALETTES)),
                 "dir": rng.choice(["cw", "ccw"])}
            if sub == "rings":
                s["rings"] = rng.choice([4, 5, 6])
            elif sub == "discs":
                s["grid"] = rng.choice(["2x2", "2x3"])
            else:
                s["rows"] = rng.choice([6, 8])
            return s
        structure, fp = self.pick_unique(rng, taken, build)
        if not structure:
            return None
        return {"structure": structure, "fingerprint": fp, "truth": "still",
                "solution": "It is not moving", "observe": "whether the picture moves"}

    # ---------- script ----------
    def script(self, spec, rng):
        sub = spec["structure"]["subtype"]
        thing = {"rings": "the rings", "discs": "the wheels", "waves": "the waves"}[sub]
        hook = rng.choice([f"Is this picture *moving*? Yes or no?",
                           f"Look at {thing}. Are they *turning*?" if sub != "waves" else "Look at the waves. Are they *sliding*?"])
        return [
            Seg("hook", hook, "show", hold=1.0, sfx="pop"),
            Seg("rules", "Let your eyes wander around the picture.", "show", hold=1.6, stretch=True),
            Seg("think", "Now stare at the center dot. Hold your eyes still.", "show", hold=2.2, stretch=True),
            Seg("lock", "Moving, or not moving? Lock it in.", "lock", hold=1.4, stretch=True, sfx="tick"),
            Seg("event", "Now let's drain the contrast.", "fade", hold=0.8, min_dur=3.0, sfx="whoosh"),
            Seg("answer", rng.choice(["It never moved. *Not one pixel.* Every frame is the same picture.",
                                      "It's *completely still*. The motion was made by your brain."]),
                "answer", hold=1.0, sfx="ding"),
            Seg("explain", "Your eyes read dark and light edges at slightly different speeds. "
                           "Each tiny eye movement turns that delay into motion.", "answer", hold=0.8),
            Seg("replay", rng.choice(["Watch again. Stare at the dot, and the motion stops.",
                                      "Replay it. Look around, and it starts moving again."]),
                "replay", hold=0.6, min_dur=3.2),
        ]

    # ---------- drawing ----------
    def is_static(self, state):
        return state in ("show", "answer")

    def draw(self, spec, st, state, p, t, T):
        g = 0.0
        if state == "fade":
            g = ease(p / 0.75) * 0.85
        elif state == "answer":
            g = 0.85
        elif state == "replay":
            g = 0.85 * (1 - ease(p / 0.45))
        s = spec["structure"]
        dark, light = PALETTES[s["palette"]]
        tones = [blend((0, 0, 0), g), blend(dark, g), blend((255, 255, 255), g), blend(light, g)]
        st.rect((40, 20, 960, 900), fill=blend((235, 230, 215), g * 0.5), r=24)
        getattr(self, "_" + s["subtype"])(spec, st, tones)
        if state == "lock":
            st.arc((930, 860), 26, -90, -90 + 360 * p, 6, "orange")
        if state == "answer":
            a = int(255 * ease(t / 0.4))
            st.rect((230, 30, 770, 104), fill="orange", r=36, a_=a)
            st.text((500, 67), "IT'S NOT MOVING", 40, "ink", a_=a)

    def _ring(self, st, c, r0, r1, segs, tones, rev):
        """Annulus split into `segs` cells, each with the 4-step luminance sequence."""
        order = tones if not rev else [tones[0], tones[3], tones[2], tones[1]]
        widths = [0.16, 0.34, 0.16, 0.34]  # thin black, wide dark, thin white, wide light
        step = 2 * math.pi / segs
        for k in range(segs):
            a = k * step
            for j in range(4):
                b = a + step * widths[j]
                pts = []
                n = 4
                for q in range(n + 1):
                    ang = a + (b - a) * q / n
                    pts.append((c[0] + r1 * math.cos(ang), c[1] + r1 * math.sin(ang)))
                for q in range(n, -1, -1):
                    ang = a + (b - a) * q / n
                    pts.append((c[0] + r0 * math.cos(ang), c[1] + r0 * math.sin(ang)))
                st.poly(pts, fill=order[j])
                a = b

    def _disc(self, st, c, R, rings, tones, rev0):
        w = R / (rings + 0.6)
        for i in range(rings):
            r1 = R - i * w
            r0 = r1 - w * 0.92
            segs = max(10, int(2 * math.pi * r1 / 70))
            self._ring(st, c, max(r0, 6), r1, segs, tones, rev0 ^ (i % 2 == 1))
        st.circle(c, max(10, R * 0.07), fill=(250, 140, 30))
        st.circle(c, max(4, R * 0.03), fill=(20, 20, 20))

    def _rings(self, spec, st, tones):
        s = spec["structure"]
        self._disc(st, (500, 460), 420, s["rings"], tones, s["dir"] == "ccw")

    def _discs(self, spec, st, tones):
        s = spec["structure"]
        if s["grid"] == "2x2":
            cs, R = [(280, 250), (720, 250), (280, 670), (720, 670)], 200
        else:
            cs, R = [(195, 290), (500, 290), (805, 290), (195, 630), (500, 630), (805, 630)], 140
        for i, c in enumerate(cs):
            self._disc(st, c, R, 3, tones, (i % 2 == 1) ^ (s["dir"] == "ccw"))

    def _waves(self, spec, st, tones):
        s = spec["structure"]
        rows = s["rows"]
        h = 840 / rows
        cell = 120
        widths = [0.16, 0.34, 0.16, 0.34]
        for r in range(rows):
            y0 = 40 + r * h
            rev = (r % 2 == 1) ^ (s["dir"] == "ccw")
            order = tones if not rev else [tones[0], tones[3], tones[2], tones[1]]
            x = 40 - (r * 37) % cell
            while x < 960:
                a = x
                for j in range(4):
                    b = a + cell * widths[j]
                    xa, xb = max(40, a), min(960, b)
                    if xb > xa:
                        amp = 10
                        st.poly([(xa, y0 + amp * math.sin(xa / 90)), (xb, y0 + amp * math.sin(xb / 90)),
                                 (xb, y0 + h - 4 + amp * math.sin(xb / 90)), (xa, y0 + h - 4 + amp * math.sin(xa / 90))],
                                fill=order[j])
                    a = b
                x += cell
        st.circle((500, 460), 16, fill=(250, 140, 30))
        st.circle((500, 460), 6, fill=(20, 20, 20))

    def verify(self, spec):
        return [] if spec.get("truth") == "still" else ["unknown answer"]

    def meta(self, spec, rng):
        title = rng.choice(["This picture is not moving. So why does it move?",
                            "Stare at the dot. The motion stops",
                            "Zero animation. Your brain adds the motion"])
        cap = ("Is it moving? Comment yes or no before the reveal. "
               "This is a still image: your brain creates the motion from dark and light edges.")
        return {"title": title, "caption": cap, "tags": ["moving illusion", "still image", "brain test"]}
