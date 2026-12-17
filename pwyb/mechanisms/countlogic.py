"""Visual logic puzzles with one checkable answer: count the squares in a grid, count the
triangles in a split triangle, or say which way the last gear turns."""
import math
from .base import Mechanism, Seg
from ..gfx import ease, lerp, mix

GRIDS = [(2, 2), (2, 3), (3, 3), (2, 4), (3, 4), (4, 4)]


def count_squares(n, m):
    return sum((n - k + 1) * (m - k + 1) for k in range(1, min(n, m) + 1))


def count_triangles(base_pts, cross):
    # lines from the apex to `base_pts` points on the base (corners included), plus `cross`
    # lines parallel to the base: every strip holds C(base_pts, 2) triangles
    return base_pts * (base_pts - 1) // 2 * (cross + 1)


class CountLogic(Mechanism):
    name = "countlogic"
    family = "Visual logic / counting"

    def design(self, rng, taken):
        def build():
            sub = rng.choice(["squares", "triangles", "gears"])
            s = {"mech": self.name, "subtype": sub}
            if sub == "squares":
                s["grid"] = list(rng.choice(GRIDS))
            elif sub == "triangles":
                s.update(base=rng.choice([3, 4, 5, 6]), cross=rng.choice([0, 1, 2]))
            else:
                s.update(gears=rng.choice([3, 4, 5, 6, 7]), layout=rng.choice(["row", "zigzag"]),
                         first=rng.choice(["cw", "ccw"]))
            return s
        structure, fp = self.pick_unique(rng, taken, build)
        if not structure:
            return None
        s = structure
        if s["subtype"] == "squares":
            ans = count_squares(*s["grid"])
            sol = f"{ans} squares"
        elif s["subtype"] == "triangles":
            ans = count_triangles(s["base"], s["cross"])
            sol = f"{ans} triangles"
        else:
            same = s["gears"] % 2 == 1
            ans = s["first"] if same else ("ccw" if s["first"] == "cw" else "cw")
            sol = "Clockwise" if ans == "cw" else "Counterclockwise"
        return {"structure": s, "fingerprint": fp, "truth": ans, "solution": sol,
                "observe": {"squares": "count the squares", "triangles": "count the triangles",
                            "gears": "which way the last gear turns"}[s["subtype"]]}

    # ---------- script ----------
    def script(self, spec, rng):
        s = spec["structure"]
        sub = s["subtype"]
        if sub == "squares":
            hook = rng.choice(["How many *squares* can you see?", "Count the squares. Most people say the wrong number."])
            rules = "Big ones count too."
            think = "Look for squares made of smaller squares."
            event = "Let's count them by size."
            ans = f"The answer is *{spec['truth']}*."
            explain = "Every size hides more squares. Small, medium and the big one around everything."
        elif sub == "triangles":
            hook = rng.choice(["How many *triangles* are in this picture?", "Count the triangles. Take your time."])
            rules = "Triangles can overlap. Big ones count."
            think = "Check the thin ones and the big outer one."
            event = "Let's count them by size."
            ans = f"There are *{spec['truth']}* triangles."
            explain = "Count by size: one slice, two slices, and so on. Every strip repeats the pattern."
        else:
            first = "clockwise" if s["first"] == "cw" else "counterclockwise"
            hook = rng.choice([f"The first gear turns *{first}*. Which way does the *last* one turn?",
                               f"Gear one spins {first}. What about the last gear?"])
            rules = "Every gear touches the next one."
            think = "Follow the chain, one gear at a time."
            event = "Let's turn them on."
            ans = f"The last gear turns *{spec['solution'].lower()}*."
            explain = "Touching gears always turn in opposite directions. So they flip, one by one."
        return [
            Seg("hook", hook, "show", hold=0.9, sfx="pop"),
            Seg("rules", rules, "show", hold=1.4, stretch=True),
            Seg("think", think, "lock", hold=2.2, stretch=True),
            Seg("lock", "Got your answer? Lock it in.", "lock", hold=1.4, stretch=True, sfx="tick"),
            Seg("event", event, "reveal", hold=0.8, min_dur=4.5, sfx="whoosh"),
            Seg("answer", ans, "answer", hold=1.0, sfx="ding"),
            Seg("explain", explain, "answer", hold=0.8),
            Seg("replay", rng.choice(["Try it on a friend. What number do they say?",
                                      "Watch again. Did you get it on the first try?"]), "replay", hold=0.6, min_dur=3.2),
        ]

    # ---------- drawing ----------
    def is_static(self, state):
        return state in ("show", "answer")

    def draw(self, spec, st, state, p, t, T):
        sub = spec["structure"]["subtype"]
        r = {"show": 0.0, "lock": 0.0, "reveal": p, "answer": 1.0, "replay": 1 - ease(p / 0.45)}.get(state, 0.0)
        getattr(self, "_" + sub)(spec, st, r, state, t)
        if state == "lock":
            st.arc((500, 870), 26, -90, -90 + 360 * p, 6, "orange")
        if state == "answer":
            a = int(255 * ease(t / 0.4))
            st.rect((230, 20, 770, 94), fill="orange", r=36, a_=a)
            st.text((500, 57), spec["solution"].upper(), 40, "ink", a_=a)

    # squares --------------------------------------------------------------
    def _squares(self, spec, st, r, state, t):
        n, m = spec["structure"]["grid"]
        cell = min(680 / m, 620 / n)
        x0, y0 = 500 - cell * m / 2, 480 - cell * n / 2
        for i in range(n + 1):
            st.line((x0, y0 + i * cell), (x0 + m * cell, y0 + i * cell), 10, "blue")
        for j in range(m + 1):
            st.line((x0 + j * cell, y0), (x0 + j * cell, y0 + n * cell), 10, "blue")
        if r <= 0:
            return
        sizes = list(range(1, min(n, m) + 1))
        stage_f = r * len(sizes)
        tally = []
        cols = ["pink", "lime", "orange", "purple"]
        for si, k in enumerate(sizes):
            cnt = (n - k + 1) * (m - k + 1)
            if stage_f < si:
                break
            tally.append(f"{cnt}")
            show = min(cnt, int((stage_f - si) * cnt) + 1) if stage_f < si + 1 else cnt
            idx = 0
            for a in range(n - k + 1):
                for b in range(m - k + 1):
                    if idx >= show:
                        break
                    if si == int(min(stage_f, len(sizes) - 1)) or state == "answer":
                        inset = 8 + si * 6
                        st.rect((x0 + b * cell + inset, y0 + a * cell + inset,
                                 x0 + (b + k) * cell - inset, y0 + (a + k) * cell - inset),
                                outline=cols[si % 4], w=7, r=6)
                    idx += 1
        st.text((500, 860), " + ".join(tally) + (f" = {spec['truth']}" if len(tally) == len(sizes) else ""), 44, "ink",
                stroke=6, stroke_c="bg")

    # triangles ------------------------------------------------------------
    def _tri_geom(self, spec):
        s = spec["structure"]
        apex, bl, br = (500, 130), (150, 800), (850, 800)
        base_pts = [(lerp(bl[0], br[0], i / (s["base"] - 1)), 800) for i in range(s["base"])]
        cross_y = [lerp(130, 800, (c + 1) / (s["cross"] + 1)) for c in range(s["cross"])]
        return apex, base_pts, cross_y

    def _x_on(self, apex, bp, y):
        return lerp(apex[0], bp[0], (y - apex[1]) / (bp[1] - apex[1]))

    def _tri_steps(self, spec):
        s = spec["structure"]
        return [(lv, k) for lv in range(s["cross"] + 1) for k in range(1, s["base"])]

    def _triangles(self, spec, st, r, state, t):
        s = spec["structure"]
        apex, bps, cys = self._tri_geom(spec)
        levels = cys + [800]                      # each level line closes one family of triangles
        steps = self._tri_steps(spec)
        cur = None
        if state == "reveal":
            cur = min(len(steps) - 1, int(r * len(steps)))
        cols = ["pink", "orange", "blue", "purple", "lime"]
        if cur is not None:
            lv, k = steps[cur]
            y = levels[lv]
            xs = [self._x_on(apex, bp, y) for bp in bps]
            n = len(xs) - k
            j = int((r * len(steps) - cur) * n) % max(1, n)   # walk through the triangles of this size
            for i in range(n):
                st.poly([apex, (xs[i], y), (xs[i + k], y)], fill=mix("bg", cols[k % 5], 0.22))
            st.poly([apex, (xs[j], y), (xs[j + k], y)], fill=mix("bg", cols[k % 5], 0.9))
        st.poly([apex, bps[0], bps[-1]], outline="lime", w=10)
        for bp in bps[1:-1]:
            st.line(apex, bp, 9, "lime")
        for y in cys:
            st.line((self._x_on(apex, bps[0], y), y), (self._x_on(apex, bps[-1], y), y), 9, "lime")
        if state not in ("reveal", "answer"):
            return
        per = s["base"] * (s["base"] - 1) // 2
        done = len(steps) if state == "answer" else cur + 1
        if s["cross"] == 0:
            parts = [str(s["base"] - k) for k in range(1, s["base"])][:done]
            txt = " + ".join(parts) + (f" = {per}" if done == len(steps) else "")
        else:
            lv_done = done // (s["base"] - 1)
            inner = done % (s["base"] - 1)
            parts = [str(per)] * lv_done
            if inner:
                parts.append("+".join(str(s["base"] - k) for k in range(1, inner + 1)) + "...")
            txt = " + ".join(parts) + (f" = {spec['truth']}" if done == len(steps) else "")
        st.text((500, 870), txt, 44, "ink", stroke=6, stroke_c="bg")

    # gears ----------------------------------------------------------------
    def _gear_centers(self, spec):
        s = spec["structure"]
        g = s["gears"]
        R = min(150, 820 / (1.86 * (g - 1) + 2)) if s["layout"] == "row" else min(150, 1000 / (1.55 * (g - 1) + 2.4))
        pitch = 2 * R * 0.93
        if s["layout"] == "row":
            x0 = 500 - pitch * (g - 1) / 2
            return [(x0 + i * pitch, 470) for i in range(g)], R
        cs, x, y = [], 0.0, 0.0
        for i in range(g):
            cs.append((x, y))
            ang = math.radians(35 if i % 2 == 0 else -35)
            x, y = x + pitch * math.cos(ang), y + pitch * math.sin(ang)
        mx = sum(c[0] for c in cs) / g
        my = sum(c[1] for c in cs) / g
        return [(c[0] - mx + 500, c[1] - my + 470) for c in cs], R

    def _gear(self, st, c, R, ang, color, teeth=10):
        pts = []
        for k in range(teeth * 4):
            a = ang + 2 * math.pi * k / (teeth * 4)
            rr = R if (k % 4) in (1, 2) else R * 0.82
            pts.append((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a)))
        st.poly(pts, fill=color)
        st.circle(c, R * 0.32, fill=(24, 6, 36))
        st.circle(c, R * 0.12, fill=(250, 245, 226))

    def _gears(self, spec, st, r, state, t):
        s = spec["structure"]
        cs, R = self._gear_centers(spec)
        spin = 0.0
        if state in ("reveal", "answer"):
            spin = (t if state == "reveal" else 4.5 + t) * 0.6  # slow: about 6 s per turn
        sign0 = 1 if s["first"] == "cw" else -1
        cols = ["pink", "blue", "lime", "purple", "orange"]
        for i, c in enumerate(cs):
            sign = sign0 if i % 2 == 0 else -sign0
            offset = (math.pi / 10) * (i % 2) * 0.5
            self._gear(st, c, R, offset + sign * spin, cols[i % 5])
        # arrows: first gear always, last gear only after the reveal
        self._arrow(st, cs[0], R, sign0, "ink")
        st.text((cs[0][0], cs[0][1] - R - 46), "1", 44, "ink", stroke=6, stroke_c="bg")
        st.text((cs[-1][0], cs[-1][1] - R - 46), "?" if state not in ("reveal", "answer") else "LAST", 44, "ink",
                stroke=6, stroke_c="bg")
        if state in ("reveal", "answer"):
            last_sign = sign0 if (len(cs) - 1) % 2 == 0 else -sign0
            self._arrow(st, cs[-1], R, last_sign, "ink")

    def _arrow(self, st, c, R, sign, color):
        r = R + 22
        a0, a1 = (-150, -40) if sign > 0 else (-40, -150)
        st.arc(c, r, min(a0, a1), max(a0, a1), 8, color)
        tip_ang = math.radians(a1)
        tip = (c[0] + r * math.cos(tip_ang), c[1] + r * math.sin(tip_ang))
        d = sign  # tangent direction
        tx, ty = -math.sin(tip_ang) * d, math.cos(tip_ang) * d
        nx, ny = math.cos(tip_ang), math.sin(tip_ang)
        st.poly([(tip[0] + tx * 26, tip[1] + ty * 26), (tip[0] + nx * 16, tip[1] + ny * 16),
                 (tip[0] - nx * 16, tip[1] - ny * 16)], fill=color)

    def verify(self, spec):
        s = spec["structure"]
        if s["subtype"] == "squares":
            n, m = s["grid"]
            brute = sum(1 for k in range(1, 9) for a in range(n) for b in range(m) if a + k <= n and b + k <= m)
            return [] if brute == spec["truth"] else ["square count mismatch"]
        if s["subtype"] == "triangles":
            from itertools import combinations
            lines = s["base"]
            strips = s["cross"] + 1
            brute = len(list(combinations(range(lines), 2))) * strips
            return [] if brute == spec["truth"] else ["triangle count mismatch"]
        d = s["first"]
        for _ in range(s["gears"] - 1):
            d = "ccw" if d == "cw" else "cw"
        return [] if d == spec["truth"] else ["gear direction mismatch"]

    def meta(self, spec, rng):
        sub = spec["structure"]["subtype"]
        title = {"squares": rng.choice(["How many squares? Most people miss some", "Count the squares. Be honest"]),
                 "triangles": rng.choice(["How many triangles do you see?", "Only sharp eyes count every triangle"]),
                 "gears": rng.choice(["Which way does the last gear turn?", "Gear puzzle: clockwise or not?"])}[sub]
        cap = {"squares": "How many squares did you count? Comment your number before the reveal.",
               "triangles": "How many triangles? Comment your number before the reveal.",
               "gears": "Clockwise or counterclockwise? Comment before the reveal."}[sub]
        return {"title": title, "caption": cap, "tags": ["brain teaser", "logic puzzle", "visual puzzle"]}
