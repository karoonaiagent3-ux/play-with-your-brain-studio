"""Perceived length / size illusions (Muller-Lyer, Ponzo, Ebbinghaus, Delboeuf,
vertical-horizontal, Jastrow). The true answer is not always 'equal'."""
import math
from .base import Mechanism, Seg
from ..gfx import ease, lerp, mix

SUBTYPES = ["muller_lyer", "ponzo", "ebbinghaus", "delboeuf", "vertical_horizontal", "jastrow"]
ANSWER = ["equal", "against", "with"]  # against = the one that LOOKS bigger is actually smaller
LAYOUTS = {
    "muller_lyer": ["stacked2", "stacked3", "columns2"],
    "ponzo": ["rails", "road"],
    "ebbinghaus": ["side", "stacked"],
    "delboeuf": ["side", "stacked"],
    "vertical_horizontal": ["T", "L"],
    "jastrow": ["stacked", "offset"],
}
EXPLAIN = {
    "muller_lyer": "The fins work like depth cues. Your brain treats one line like a far corner, and stretches it.",
    "ponzo": "The rails look like they run into the distance, so your brain enlarges the bar that seems farther away.",
    "ebbinghaus": "Your brain judges size by comparison. Next to tiny circles, a circle looks big.",
    "delboeuf": "A tight ring makes a dot look bigger. A wide ring makes it look smaller.",
    "vertical_horizontal": "Our eyes overestimate vertical lengths, especially when a vertical line cuts a horizontal one in half.",
    "jastrow": "Your brain compares the short edge of one shape with the long edge of the other.",
}
NOUN = {"muller_lyer": "line", "ponzo": "bar", "ebbinghaus": "orange circle", "delboeuf": "dot",
        "vertical_horizontal": "line", "jastrow": "shape"}
LETTERS = "ABC"


class Length(Mechanism):
    name = "length"
    family = "Perceived length / size"

    def design(self, rng, taken):
        def build():
            sub = rng.choice(SUBTYPES)
            return {"mech": self.name, "subtype": sub, "answer": rng.choice(ANSWER),
                    "layout": rng.choice(LAYOUTS[sub])}
        structure, fp = self.pick_unique(rng, taken, build)
        if not structure:
            return None
        sub = structure["subtype"]
        n = 3 if structure["layout"] == "stacked3" else 2
        # which item LOOKS bigger because of the context
        looks = rng.randrange(n)
        base = {"muller_lyer": 380, "ponzo": 260, "ebbinghaus": 70, "delboeuf": 70,
                "vertical_horizontal": 420, "jastrow": 1.0}[sub]
        delta = rng.uniform(0.07, 0.10)
        sizes = [base] * n
        if structure["answer"] == "against":
            sizes[looks] = base * (1 - delta)
        elif structure["answer"] == "with":
            sizes[looks] = base * (1 + delta)
        if structure["answer"] == "equal":
            truth = "equal"
        else:
            truth = max(range(n), key=lambda i: sizes[i])
        colors = rng.sample(["blue", "pink", "lime", "purple"], n)
        fins = []
        if sub == "muller_lyer":  # 'in' = >--< looks longer, 'out' = <--> looks shorter
            fins = ["out"] * n
            fins[looks] = "in"
            if n == 3:
                fins[(looks + 1) % 3] = "none"
        self._bigger = "longer" if sub in ("muller_lyer", "ponzo", "vertical_horizontal") else "bigger"
        return {"structure": structure, "fingerprint": fp, "n": n, "looks_bigger": looks,
                "sizes": sizes, "truth": truth, "colors": colors, "fins": fins,
                "observe": f"compare the {NOUN[sub]}s", "solution": self._solution_text(structure, truth, n),
                "seed_hint": rng.random()}

    def _solution_text(self, s, truth, n):
        word = "longer" if s["subtype"] in ("muller_lyer", "ponzo", "vertical_horizontal") else "bigger"
        if truth == "equal":
            return ("All the same " if n > 2 else "Same ") + ("length" if word == "longer" else "size")
        return f"{LETTERS[truth]} is {word}"

    # ---------- script ----------
    def script(self, spec, rng):
        s = spec["structure"]
        sub, n = s["subtype"], spec["n"]
        noun = NOUN[sub]
        opts = " or ".join(LETTERS[:n]) if n == 2 else "A, B, or C"
        bigger = "longer" if sub in ("muller_lyer", "ponzo", "vertical_horizontal") else "bigger"
        if sub == "vertical_horizontal":
            hook = rng.choice(["Which line is longer? The *standing* one, or the *lying* one?",
                               "Quick. Is the tall line longer than the flat one?"])
        else:
            hook = rng.choice([f"Pick the {bigger} {noun}. {opts}?",
                               f"Which {noun} is {bigger}? {opts}?",
                               f"Look fast. Which {noun} is {bigger}?"])
        if spec["truth"] == "equal":
            ans = rng.choice([f"They're exactly the *same* size.", f"Same size. *Identical*."])
        else:
            L = LETTERS[spec["truth"]]
            looks = LETTERS[spec["looks_bigger"]]
            if s["answer"] == "against":
                ans = f"*{L}* is actually {bigger}. Not {looks}."
            else:
                ans = f"It really is *{L}*. This time, your eyes were right."
        ctx = {"muller_lyer": "the arrow tips", "ponzo": "the rails", "ebbinghaus": "the other circles",
               "delboeuf": "the rings", "vertical_horizontal": "the layout", "jastrow": "the stacking"}[sub]
        return [
            Seg("hook", hook, "show", hold=0.9, sfx="pop"),
            Seg("rules", rng.choice(["No rulers. Just trust your eyes.", "No measuring. Go with your gut."]),
                "show", hold=1.2, stretch=True),
            Seg("think", rng.choice([f"Look at the edges. Take your time.",
                                     f"Compare them one more time. Edges only."]), "lock", hold=2.0, stretch=True),
            Seg("lock", "Got your answer? Lock it in.", "lock", hold=1.4, stretch=True, sfx="tick"),
            Seg("event", f"Now let's take away {ctx}.", "fade", hold=0.8, min_dur=2.4, sfx="whoosh"),
            Seg("align", "And line them up.", "align", hold=0.6, min_dur=2.4),
            Seg("answer", ans, "answer", hold=1.0, sfx="ding"),
            Seg("explain", EXPLAIN[sub], "answer", hold=0.8),
            Seg("replay", rng.choice([f"Watch again, and look only at the ends. Does it still fool you?",
                                      f"Now replay it. Can you make your eyes see it right?"]),
                "replay", hold=0.6, min_dur=3.2),
        ]

    # ---------- drawing ----------
    def is_static(self, state):
        return state in ("show", "answer")

    def draw(self, spec, st, state, p, t, T):
        ctx_a, k, lab = 1.0, 0.0, 0.0
        if state == "fade":
            ctx_a = 1 - ease(p / 0.6)
        elif state == "align":
            ctx_a, k = 0.0, ease(p / 0.7)
        elif state == "answer":
            ctx_a, k, lab = 0.0, 1.0, 1.0
        elif state == "replay":
            q = ease(p / 0.45)
            ctx_a, k = q, 1 - q
        getattr(self, "_" + spec["structure"]["subtype"])(spec, st, ctx_a, k)
        if state == "lock":
            # thin progress ring = time to decide (no counting voice)
            st.arc((500, 860), 26, -90, -90 + 360 * p, 6, "orange")
        if lab > 0:
            self._answer_badge(spec, st, ease(t / 0.4))

    def _answer_badge(self, spec, st, a):
        txt = spec["solution"].upper()
        st.rect((250, 20, 750, 96), fill="orange", r=38, a_=int(255 * a))
        st.text((500, 58), txt, 40, "ink", a_=int(255 * a))

    def _label(self, st, xy, i, a=1.0):
        st.text(xy, LETTERS[i], 52, "ink", a_=int(255 * a))

    def _muller_lyer(self, spec, st, ca, k):
        n, L = spec["n"], spec["sizes"]
        lay = spec["structure"]["layout"]
        fin = 70
        for i in range(n):
            c = spec["colors"][i]
            if lay.startswith("stacked"):
                y0 = 230 + i * (480 / (n - 1)) if n > 1 else 460
                x0 = 500 - L[i] / 2
                tx = 180  # aligned left edge
                x = lerp(x0, tx, k)
                a, b = (x, y0), (x + L[i], y0)
                st.line(a, b, 14, c)
                self._label(st, (90, y0), i)
                self._fins(st, a, b, spec["fins"][i], fin, c, ca, horizontal=True)
                if k > 0.99:
                    st.line((tx, 120), (tx, 800), 3, "ink", a_=120, round_caps=False)
                    st.line((tx + max(L), 120), (tx + max(L), 800), 3, "ink", a_=120, round_caps=False)
            else:  # columns: vertical shafts
                x0 = 330 + i * 340
                y0 = 460 - L[i] / 2
                y = lerp(y0, 200, k)
                a, b = (x0, y), (x0, y + L[i])
                st.line(a, b, 14, c)
                self._label(st, (x0, 120 if k < 0.5 else 150), i)
                self._fins(st, a, b, spec["fins"][i], fin, c, ca, horizontal=False)
                if k > 0.99:
                    st.line((200, 200), (800, 200), 3, "ink", a_=120, round_caps=False)
                    st.line((200, 200 + max(L)), (800, 200 + max(L)), 3, "ink", a_=120, round_caps=False)

    def _fins(self, st, a, b, kind, f, c, ca, horizontal=True):
        if kind == "none" or ca <= 0.01:
            return
        al = int(255 * ca)
        s = 1 if kind == "in" else -1  # in: >---<  (tips point outward from line ends)
        for end, d in ((a, -1), (b, 1)):
            for side in (-1, 1):
                if horizontal:
                    tip = (end[0] + d * s * f * 0.75, end[1] + side * f * 0.75)
                else:
                    tip = (end[0] + side * f * 0.75, end[1] + d * s * f * 0.75)
                st.line(end, tip, 12, c, a_=al)

    def _ponzo(self, spec, st, ca, k):
        L = spec["sizes"]
        top_is_looks = spec["looks_bigger"] == 0
        al = int(255 * ca)
        road = spec["structure"]["layout"] == "road"
        st.line((300, 880), (470, 60), 12, "purple", a_=al)
        st.line((700, 880), (530, 60), 12, "purple", a_=al)
        if road:
            for j in range(9):
                y = 860 - j * 90 + (j * j) * 2.2
                w = 360 - j * 34
                st.line((500 - w * 0.55, y), (500 + w * 0.55, y), 6, "purple", a_=int(al * 0.55))
        # the bar near the converging end (top) is the one that LOOKS longer
        ys = [250, 700] if top_is_looks else [700, 250]
        for i in (0, 1):
            y = lerp(ys[i], 420 + i * 120, k)
            x0 = lerp(500 - L[i] / 2, 360, k)
            st.line((x0, y), (x0 + L[i], y), 16, spec["colors"][i])
            self._label(st, (x0 - 60, y), i)
        if k > 0.99:
            st.line((360, 330), (360, 640), 3, "ink", a_=120, round_caps=False)
            st.line((360 + max(L), 330), (360 + max(L), 640), 3, "ink", a_=120, round_caps=False)

    def _ring_layout(self, spec):
        side = spec["structure"]["layout"] == "side"
        return [(270, 440), (730, 440)] if side else [(500, 240), (500, 650)]

    def _ebbinghaus(self, spec, st, ca, k):
        R = spec["sizes"]
        cs = self._ring_layout(spec)
        al = int(255 * ca)
        for i, c in enumerate(cs):
            small = (i == spec["looks_bigger"])  # small neighbours => looks bigger
            nn, rr, dist = (8, 24, R[i] + 52) if small else (6, 82, R[i] + 118)
            for j in range(nn):
                ang = 2 * math.pi * j / nn
                st.circle((c[0] + dist * math.cos(ang), c[1] + dist * math.sin(ang)), rr,
                          fill=spec["colors"][i], a_=al)
        tgt = [(390, 440), (610, 440)]
        for i, c in enumerate(cs):
            pos = (lerp(c[0], tgt[i][0], k), lerp(c[1], tgt[i][1], k))
            st.circle(pos, R[i], fill="orange")
            st.text(pos, LETTERS[i], 40, "ink")

    def _delboeuf(self, spec, st, ca, k):
        R = spec["sizes"]
        cs = self._ring_layout(spec)
        al = int(255 * ca)
        tgt = [(390, 440), (610, 440)]
        for i, c in enumerate(cs):
            tight = (i == spec["looks_bigger"])
            ring = R[i] + (14 if tight else 120)
            st.circle(c, ring, outline=spec["colors"][i], w=10, a_=al)
            pos = (lerp(c[0], tgt[i][0], k), lerp(c[1], tgt[i][1], k))
            st.circle(pos, R[i], fill="orange")
            st.text(pos, LETTERS[i], 40, "ink")

    def _vertical_horizontal(self, spec, st, ca, k):
        L = spec["sizes"]
        vi = spec["looks_bigger"]  # the vertical one looks longer
        hi = 1 - vi
        lay = spec["structure"]["layout"]
        y = 720
        hx0 = 500 - L[hi] / 2
        st.line((hx0, y), (hx0 + L[hi], y), 16, spec["colors"][hi])
        st.text((hx0 - 50, y), LETTERS[hi], 52)
        vx = 500 if lay == "T" else hx0
        # rotate the vertical line down onto a row under the horizontal line
        ang = lerp(-math.pi / 2, 0, k)
        base = (lerp(vx, hx0, k), lerp(y - 8, y + 110, k))
        end = (base[0] + L[vi] * math.cos(ang), base[1] + L[vi] * math.sin(ang))
        st.line(base, end, 16, spec["colors"][vi])
        st.text((base[0] + (L[vi] / 2) * math.cos(ang) + 50 * (1 - k), base[1] + (L[vi] / 2) * math.sin(ang) + 50 * k),
                LETTERS[vi], 52)
        if k > 0.99:
            st.line((hx0, 640), (hx0, 880), 3, "ink", a_=120, round_caps=False)
            st.line((hx0 + max(L), 640), (hx0 + max(L), 880), 3, "ink", a_=120, round_caps=False)

    def _jastrow(self, spec, st, ca, k):
        S = spec["sizes"]
        lb = spec["looks_bigger"]  # the lower shape looks bigger
        order = [1 - lb, lb]       # [top item, bottom item]
        offset = 60 if spec["structure"]["layout"] == "offset" else 0
        for row, i in enumerate(order):
            s = S[i]
            cy = 640 + row * 190 + (190 * k if row == 0 else 0)  # top slides onto bottom
            cx = 500 + (offset if row == 0 else -offset) * (1 - k)
            ro, ri = 520 * s, 380 * s
            pts = [(cx + ro * math.cos(math.radians(a - 90)), cy + ro * math.sin(math.radians(a - 90)))
                   for a in range(-30, 31, 2)]
            pts += [(cx + ri * math.cos(math.radians(a - 90)), cy + ri * math.sin(math.radians(a - 90)))
                    for a in range(30, -31, -2)]
            st.poly(pts, fill=spec["colors"][i], a_=170 if (k > 0 and row == 0) else 255)
            st.text((cx + (0 if k < 0.5 else (-260 if row == 0 else 260)), cy - (ro + ri) / 2), LETTERS[i], 48)

    def verify(self, spec):
        probs = []
        S, truth = spec["sizes"], spec["truth"]
        if truth == "equal":
            if max(S) - min(S) > 1e-6:
                probs.append("answer says equal but sizes differ")
        else:
            if S[truth] != max(S) or sorted(S)[-1] - sorted(S)[-2] < 0.05 * max(S):
                probs.append("winner not clearly bigger")
        return probs

    def meta(self, spec, rng):
        sub = spec["structure"]["subtype"]
        noun = NOUN[sub]
        word = "longer" if sub in ("muller_lyer", "ponzo", "vertical_horizontal") else "bigger"
        title = rng.choice([f"Which {noun} is {word}? Your brain may lie to you",
                            f"Trust your eyes? Pick the {word} {noun}",
                            f"This {noun} test plays tricks on your eyes"])
        cap = (f"Which {noun} is {word}? Comment your answer before the reveal. "
               f"{EXPLAIN[sub]}")
        return {"title": title, "caption": cap, "tags": ["optical illusion", "brain test", sub.replace('_', ' ')]}
