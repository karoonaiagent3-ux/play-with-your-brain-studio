"""Color afterimage: stare at an inverted-color picture, then see real colors on grey."""
import math
from PIL import Image, ImageOps, ImageFilter
from .base import Mechanism, Seg
from ..gfx import Stage, ease

SUBJECTS = ["heart", "star", "planet", "stripes", "smiley", "rainbow", "jigsaw", "flower", "house", "fish"]
TESTS = ["grey", "outline", "white"]
FRAMES = ["full", "window"]
TRUE = {"red": (230, 40, 40), "yellow": (250, 215, 30), "green": (40, 180, 70), "blue": (40, 110, 230),
        "orange": (250, 140, 20), "pink": (240, 80, 170), "sky": (90, 190, 250), "purple": (140, 70, 220)}
NAMES = {"heart": "heart", "star": "star", "planet": "planet", "stripes": "flag", "smiley": "face",
         "rainbow": "rainbow", "jigsaw": "puzzle", "flower": "flower", "house": "house", "fish": "fish"}


class Afterimage(Mechanism):
    name = "afterimage"
    family = "Color afterimage"

    def design(self, rng, taken):
        structure, fp = self.pick_unique(rng, taken, lambda: {
            "mech": self.name, "subject": rng.choice(SUBJECTS), "test": rng.choice(TESTS),
            "frame": rng.choice(FRAMES)})
        if not structure:
            return None
        pal = rng.sample(list(TRUE), 4)
        return {"structure": structure, "fingerprint": fp, "palette": pal,
                "observe": "colors that appear on the grey picture",
                "solution": f"You see a {', '.join(pal[:2])} {NAMES[structure['subject']]} that is not really there"}

    def script(self, spec, rng):
        subj = NAMES[spec["structure"]["subject"]]
        test = spec["structure"]["test"]
        now = {"grey": "Now! What colors do you see?", "outline": "Now! Color it in with your eyes.",
               "white": "Now! Look. What color is the white?"}[test]
        return [
            Seg("hook", rng.choice(["Keep your eyes on the *orange dot*.", "Stare at the *orange dot*. Don't look away."]),
                "stare", hold=1.0, sfx="pop"),
            Seg("rules", f"These colors look wrong. That's the point. Just keep staring.", "stare", hold=2.5, stretch=True),
            Seg("hold", rng.choice(["Relax your face. Stay on the dot.", "Breathe. Eyes on the dot."]), "stare", hold=3.0,
                stretch=True),
            Seg("almost", "Almost there. Don't move your eyes.", "stare", hold=2.6, stretch=True),
            Seg("event", now, "test", hold=3.2, min_dur=4.5, sfx="whoosh"),
            Seg("answer", f"Your eyes painted the real {subj}. *Nothing* on screen changed color.", "reveal", hold=1.0,
                sfx="ding"),
            Seg("explain", "Staring tires the color sensors in your eyes. When the colors vanish, the opposite colors take over for a moment.",
                "reveal", hold=0.8),
            Seg("replay", rng.choice(["Watch again and stare a little longer. The colors get stronger.",
                                      "Try it again, then look at a white wall."]), "replay", hold=0.4, min_dur=3.0),
        ]

    def is_static(self, state):
        return state in ("stare", "test", "reveal")

    def _subject(self, spec, mode):
        """mode: true | invert | grey | outline | white"""
        pal = [TRUE[n] for n in spec["palette"]]
        st = Stage(1000, 920, bg=(128, 128, 128) if mode in ("grey", "outline") else (255, 255, 255) if mode == "white" else (128, 128, 128))
        if spec["structure"]["frame"] == "window":
            st.rect((60, 40, 940, 880), outline=(60, 60, 60), w=10, r=40)
        s = spec["structure"]["subject"]
        def C(i):
            c = pal[i % len(pal)]
            if mode == "invert":
                return tuple(255 - v for v in c)
            if mode == "grey":
                g = int(0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]) // 3 + 100
                return (g, g, g)
            return c
        fill = mode not in ("outline", "white")
        def F(i):
            return C(i) if fill else None
        ow = 0 if fill else 6
        oc = (235, 235, 235) if mode == "outline" else (200, 200, 200)
        o = oc if not fill else None
        cx, cy = 500, 460
        if s == "heart":
            pts = [(cx + 300 * (16 * math.sin(t) ** 3) / 16, cy - 20 - 300 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 16)
                   for t in [i * 2 * math.pi / 120 for i in range(120)]]
            st.poly(pts, fill=F(0), outline=o, w=ow)
        elif s == "star":
            pts = []
            for i in range(10):
                r = 340 if i % 2 == 0 else 140
                a = -math.pi / 2 + i * math.pi / 5
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
            st.poly(pts, fill=F(1), outline=o, w=ow)
        elif s == "planet":
            st.circle((cx, cy), 230, fill=F(2), outline=o, w=ow)
            st.d.ellipse([(cx - 400) * 2, (cy - 70) * 2, (cx + 400) * 2, (cy + 70) * 2], outline=C(0) if fill else oc, width=40 if fill else 12)
        elif s == "stripes":
            for i in range(3):
                st.rect((120, 180 + i * 190, 880, 180 + (i + 1) * 190), fill=F(i), outline=o, w=ow)
        elif s == "smiley":
            st.circle((cx, cy), 300, fill=F(1), outline=o, w=ow)
            st.circle((cx - 110, cy - 80), 40, fill=F(3) if fill else None, outline=o, w=ow)
            st.circle((cx + 110, cy - 80), 40, fill=F(3) if fill else None, outline=o, w=ow)
            st.arc((cx, cy + 10), 170, 20, 160, 26, C(0) if fill else oc)
        elif s == "rainbow":
            for i in range(4):
                st.arc((cx, cy + 250), 380 - i * 70, 180, 360, 64, C(i) if fill else oc)
        elif s == "jigsaw":
            for i, (dx, dy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
                x0 = cx + (dx - 1) * 160 + dx * 8 if dx < 0 else cx + 8
                y0 = cy + (dy - 1) * 160 + dy * 8 if dy < 0 else cy + 8
                st.rect((x0, y0, x0 + 312, y0 + 312), fill=F(i), outline=o, w=ow, r=60)
            for i, (kx, ky) in enumerate([(cx, cy - 160), (cx + 160, cy), (cx, cy + 160), (cx - 160, cy)]):
                st.circle((kx, ky), 56, fill=F(i), outline=o, w=ow)
        elif s == "flower":
            for i in range(6):
                a = i * math.pi / 3
                st.circle((cx + 190 * math.cos(a), cy + 190 * math.sin(a)), 130, fill=F(i % 2), outline=o, w=ow)
            st.circle((cx, cy), 120, fill=F(2), outline=o, w=ow)
        elif s == "house":
            st.rect((260, 420, 740, 800), fill=F(0), outline=o, w=ow)
            st.poly([(200, 440), (500, 140), (800, 440)], fill=F(1), outline=o, w=ow)
            st.rect((440, 600, 560, 800), fill=F(2), outline=o, w=ow)
        elif s == "fish":
            st.d.ellipse([(cx - 300) * 2, (cy - 170) * 2, (cx + 180) * 2, (cy + 170) * 2], fill=F(0), outline=o, width=ow * 2)
            st.poly([(cx + 150, cy), (cx + 360, cy - 170), (cx + 360, cy + 170)], fill=F(1), outline=o, w=ow)
            st.circle((cx - 180, cy - 40), 34, fill=F(3) if fill else None, outline=o, w=ow)
        if mode in ("invert", "grey", "outline", "white"):
            st.circle((cx, cy), 16, fill="orange")
            st.circle((cx, cy), 16, outline=(0, 0, 0), w=3)
        return st.final()

    def draw(self, spec, st, state, p, t, T):
        test = spec["structure"]["test"]
        if state in ("stare", "replay"):
            img = self._subject(spec, "invert")
        elif state == "test":
            img = self._subject(spec, test)
        else:  # reveal: show real colors small next to the stare version
            img = Image.new("RGBA", (1000, 920), (0, 0, 0, 0))
            a = self._subject(spec, "invert").resize((460, 423))
            b = self._subject(spec, "true").resize((460, 423))
            img.alpha_composite(a, (20, 250)); img.alpha_composite(b, (520, 250))
            s2 = Stage(1000, 920)
            s2.text((250, 200), "ON SCREEN", 40); s2.text((750, 200), "YOU SAW", 40, "lime")
            s2.text((500, 760), "Afterimage!", 64, "orange")
            img.alpha_composite(s2.final())
        st.img.alpha_composite(img.resize((st.w * 2, st.h * 2)))

    def meta(self, spec, rng):
        subj = NAMES[spec["structure"]["subject"]]
        return {"title": rng.choice([f"Stare at the dot. Your eyes will color this {subj}",
                                     f"This {subj} is grey. So why do you see colors?"]),
                "caption": f"Stare at the orange dot until it changes, then tell us what colors you saw. A color afterimage happens when the color sensors in your eyes get tired.",
                "tags": ["afterimage", "optical illusion", "color illusion"]}
