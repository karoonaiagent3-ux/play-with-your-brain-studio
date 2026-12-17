"""Brightness / color contrast: two patches that look different but may be the same color.
Subtypes: gradient (simultaneous contrast on a dark-to-light background), stripes (White's
illusion style bars), surround (same color on two different colored backgrounds).
Only the gradient subtype ever has a 'different' answer; its direction is the well known one
(a patch on the dark side looks lighter)."""
from .base import Mechanism, Seg
from ..gfx import ease, lerp

SHAPES = ["square", "circle", "diamond"]
SURROUNDS = {  # name -> (background A, background B, patch color)
    "red_yellow": ((200, 30, 40), (250, 215, 40), (235, 120, 40)),
    "blue_green": ((30, 70, 200), (60, 200, 90), (60, 150, 170)),
    "purple_orange": ((110, 40, 170), (250, 140, 30), (190, 100, 120)),
    "pink_cyan": ((235, 60, 160), (50, 210, 230), (150, 140, 200)),
}
LETTERS = "AB"


def shade(v):
    return (int(v), int(v), int(v))


class SameColor(Mechanism):
    name = "samecolor"
    family = "Brightness / color contrast"

    def design(self, rng, taken):
        def build():
            sub = rng.choice(["gradient", "gradient", "stripes", "surround"])
            s = {"mech": self.name, "subtype": sub, "shape": rng.choice(SHAPES)}
            if sub == "gradient":
                s.update(answer=rng.choice(["equal", "equal", "with", "against"]),
                         orient=rng.choice(["horizontal", "vertical"]))
            elif sub == "stripes":
                s.update(answer="equal", orient=rng.choice(["horizontal", "vertical"]))
            else:
                s.update(answer="equal", palette=rng.choice(sorted(SURROUNDS)))
            return s
        structure, fp = self.pick_unique(rng, taken, build)
        if not structure:
            return None
        sub = structure["subtype"]
        base = rng.uniform(118, 138)
        delta = rng.uniform(26, 34)
        # index 0 = patch on the DARK side (looks lighter), 1 = on the LIGHT side
        vals = [base, base]
        if structure.get("answer") == "with":      # the one that looks lighter really is lighter
            vals[0] = base + delta
        elif structure.get("answer") == "against":  # the one that looks lighter is actually darker
            vals[0] = base - delta
        if sub == "surround":
            patch = SURROUNDS[structure["palette"]][2]
            colors = [patch, patch]
        else:
            colors = [shade(v) for v in vals]
        swap = rng.random() < 0.5  # which letter sits on the dark side
        spec = {"structure": structure, "fingerprint": fp, "colors": colors, "swap": swap,
                "observe": "compare the two patches"}
        spec["truth"] = self._truth(spec)
        spec["solution"] = ("Same color" if spec["truth"] == "equal" else f"{spec['truth']} is lighter")
        return spec

    def _truth(self, spec):
        a = spec["structure"].get("answer", "equal")
        if a == "equal":
            return "equal"
        lighter_idx = 0 if spec["colors"][0][0] > spec["colors"][1][0] else 1
        return self._letter(spec, lighter_idx)

    def _letter(self, spec, idx):
        # idx 0 = dark-side patch
        return LETTERS[idx ^ (1 if spec["swap"] else 0)]

    # ---------- script ----------
    def script(self, spec, rng):
        s = spec["structure"]
        sub = s["subtype"]
        if sub == "surround":
            hook = rng.choice(["Are these two patches the *same* color?",
                               "Same color, or different? A or B?"])
        elif sub == "stripes":
            hook = rng.choice(["Which grey bars are darker? *Left* or *right*?",
                               "Look at the grey bars. Are they the *same* grey?"])
        else:
            hook = rng.choice([f"Which {self._noun(s)} is lighter? *A* or *B*?",
                               f"Is {self._noun(s)} A lighter than B? Or the *same*?"])
        if spec["truth"] == "equal":
            ans = rng.choice(["They are *exactly* the same color.", "Same color. *Identical* pixels."])
        elif s["answer"] == "with":
            ans = f"This time it's real. *{spec['truth']}* is lighter."
        else:
            ans = f"*{spec['truth']}* is lighter. The other one only looked lighter."
        explain = {
            "gradient": "Your brain judges brightness by comparing with the background. On a dark background, grey looks lighter.",
            "stripes": "Your brain groups each bar with the stripes around it, and that changes how light it looks.",
            "surround": "Colors next to each other push each other apart, so the same color looks different on each background.",
        }[sub]
        return [
            Seg("hook", hook, "show", hold=0.9, sfx="pop"),
            Seg("rules", rng.choice(["No zooming. Just trust your eyes.", "Don't tilt your phone. First answer counts."]),
                "show", hold=1.2, stretch=True),
            Seg("think", rng.choice(["Look at the middle of each one. Take your time.",
                                     "Compare them again. Middle only."]), "lock", hold=2.0, stretch=True),
            Seg("lock", "Got your answer? Lock it in.", "lock", hold=1.4, stretch=True, sfx="tick"),
            Seg("event", "Now let's take away the background.", "fade", hold=0.8, min_dur=2.6, sfx="whoosh"),
            Seg("align", "And put them side by side.", "align", hold=0.6, min_dur=2.4),
            Seg("answer", ans, "answer", hold=1.0, sfx="ding"),
            Seg("explain", explain, "answer", hold=0.8),
            Seg("replay", rng.choice(["Watch it again. Can you still see the difference?",
                                      "Replay it. Your eyes will fall for it again."]), "replay", hold=0.6, min_dur=3.2),
        ]

    def _noun(self, s):
        return {"square": "square", "circle": "circle", "diamond": "diamond"}[s["shape"]] if s["subtype"] == "gradient" else "patch"

    # ---------- drawing ----------
    def is_static(self, state):
        return state in ("show", "answer")

    def draw(self, spec, st, state, p, t, T):
        bg_a, k, lab = 1.0, 0.0, 0.0
        if state == "fade":
            bg_a = 1 - ease(p / 0.7)
        elif state == "align":
            bg_a, k = 0.0, ease(p / 0.7)
        elif state == "answer":
            bg_a, k, lab = 0.0, 1.0, 1.0
        elif state == "replay":
            q = ease(p / 0.45)
            bg_a, k = q, 1 - q
        s = spec["structure"]
        st.rect((40, 20, 960, 900), fill=(128, 128, 128), r=24)  # neutral base under everything
        getattr(self, "_bg_" + s["subtype"])(spec, st, bg_a)
        if s["subtype"] == "stripes":
            self._bars(spec, st, k)
        else:
            self._patches(spec, st, k)
        if state == "lock":
            st.arc((930, 860), 26, -90, -90 + 360 * p, 6, "orange")
        if lab > 0:
            a = int(255 * ease(t / 0.4))
            st.rect((250, 30, 750, 104), fill="orange", r=36, a_=a)
            st.text((500, 67), spec["solution"].upper(), 40, "ink", a_=a)

    def _positions(self, spec):
        s = spec["structure"]
        if s["subtype"] == "gradient" and s["orient"] == "vertical":
            return [(500, 250), (500, 670)]
        return [(255, 460), (745, 460)]

    def _bg_gradient(self, spec, st, a):
        if a <= 0.01:
            return
        al = int(255 * a)
        vert = spec["structure"]["orient"] == "vertical"
        n = 90
        for i in range(n):
            v = 15 + 225 * i / (n - 1)
            if vert:
                y0 = 20 + 880 * i / n
                st.rect((40, y0, 960, y0 + 880 / n + 1), fill=shade(v), a_=al)
            else:
                x0 = 40 + 920 * i / n
                st.rect((x0, 20, x0 + 920 / n + 1, 900), fill=shade(v), a_=al)

    def _bg_surround(self, spec, st, a):
        if a <= 0.01:
            return
        al = int(255 * a)
        A, B, _ = SURROUNDS[spec["structure"]["palette"]]
        st.rect((40, 20, 500, 900), fill=A, a_=al)
        st.rect((500, 20, 960, 900), fill=B, a_=al)

    def _bg_stripes(self, spec, st, a):
        if a <= 0.01:
            return
        al = int(255 * a)
        vert = spec["structure"]["orient"] == "vertical"
        n = 16
        for i in range(n):
            c = (10, 10, 10) if i % 2 == 0 else (245, 245, 245)
            if vert:
                x0 = 40 + 920 * i / n
                st.rect((x0, 20, x0 + 920 / n, 900), fill=c, a_=al)
            else:
                y0 = 20 + 880 * i / n
                st.rect((40, y0, 960, y0 + 880 / n), fill=c, a_=al)

    def _shape(self, st, c, size, color):
        x, y = c
        sh = "square"
        if hasattr(self, "_cur_shape"):
            sh = self._cur_shape
        if sh == "circle":
            st.circle(c, size, fill=color)
        elif sh == "diamond":
            st.poly([(x, y - size * 1.2), (x + size * 1.2, y), (x, y + size * 1.2), (x - size * 1.2, y)], fill=color)
        else:
            st.rect((x - size, y - size, x + size, y + size), fill=color)

    def _patches(self, spec, st, k):
        self._cur_shape = spec["structure"]["shape"]
        pos = self._positions(spec)
        tgt = [(395, 460), (605, 460)]
        size = 92
        order = [0, 1]
        for idx in order:  # idx 0 = dark side
            c = (lerp(pos[idx][0], tgt[idx][0], k), lerp(pos[idx][1], tgt[idx][1], k))
            self._shape(st, c, size, spec["colors"][idx])
        if k > 0.99:  # bridge: same color strip touching both patches
            if spec["truth"] == "equal":
                st.rect((395, 440, 605, 480), fill=spec["colors"][0])
        for idx in order:
            c = (lerp(pos[idx][0], tgt[idx][0], k), lerp(pos[idx][1], tgt[idx][1], k))
            lab_y = c[1] + 150
            st.text((c[0], lab_y), self._letter(spec, idx), 56, "ink", stroke=6, stroke_c="bg")

    def _bars(self, spec, st, k):
        vert = spec["structure"]["orient"] == "vertical"
        n = 16
        col = spec["colors"][0]
        # bars sit on the dark stripes on the left half and on the light stripes on the right half
        for i in range(n):
            if vert:
                x0 = 40 + 920 * i / n
                for half, (ya, yb) in enumerate(((150, 400), (520, 770))):
                    if (i % 2 == 0) == (half == 0):
                        st.rect((x0, ya, x0 + 920 / n, yb), fill=col)
            else:
                y0 = 20 + 880 * i / n
                for half, (xa, xb) in enumerate(((120, 440), (560, 880))):
                    if (i % 2 == 0) == (half == 0) and 2 <= i <= n - 3:
                        st.rect((xa, y0, xb, y0 + 880 / n), fill=col)
        labels = ("TOP", "BOTTOM") if vert else ("LEFT", "RIGHT")
        if vert:
            st.text((500, 100), labels[0], 40, "ink", stroke=6, stroke_c="bg")
            st.text((500, 830), labels[1], 40, "ink", stroke=6, stroke_c="bg")
        else:
            st.text((280, 70), labels[0], 40, "ink", stroke=6, stroke_c="bg")
            st.text((720, 70), labels[1], 40, "ink", stroke=6, stroke_c="bg")

    def verify(self, spec):
        probs = []
        a, b = spec["colors"]
        if spec["truth"] == "equal":
            if a != b:
                probs.append("answer says same color but values differ")
        else:
            if abs(a[0] - b[0]) < 20:
                probs.append("difference too small to be a fair answer")
            lighter = 0 if a[0] > b[0] else 1
            if self._letter(spec, lighter) != spec["truth"]:
                probs.append("answer letter does not match the lighter patch")
        return probs

    def meta(self, spec, rng):
        sub = spec["structure"]["subtype"]
        title = rng.choice(["Same color or not? Your eyes will argue with you",
                            "Which one is lighter? Most people get this wrong",
                            "These two are the same color. Or are they?"])
        cap = {"gradient": "Which one is lighter? Comment A, B or same before the reveal.",
               "stripes": "Are the grey bars the same? Comment before the reveal.",
               "surround": "Same color or different? Comment before the reveal."}[sub]
        return {"title": title, "caption": cap + " Your brain judges color by what is around it.",
                "tags": ["color illusion", "brain test", "same color"]}
