"""Motion aftereffect: stare at steady motion, then a still picture seems to move."""
import math
import numpy as np
from PIL import Image
from .base import Mechanism, Seg
from ..gfx import ease
from .. import config as cfg

PATTERNS = ["spiral", "rings", "spokes", "waterfall", "checker_tunnel"]
DIRS = ["a", "b"]  # expand/contract, cw/ccw, down/up depending on pattern
TESTS = ["frozen", "hand", "logo"]


class Adaptation(Mechanism):
    name = "adaptation"
    family = "Motion aftereffect"

    def design(self, rng, taken):
        structure, fp = self.pick_unique(rng, taken, lambda: {
            "mech": self.name, "pattern": rng.choice(PATTERNS), "dir": rng.choice(DIRS), "test": rng.choice(TESTS)})
        if not structure:
            return None
        a, b = rng.sample(cfg.NEON, 2)
        p = structure["pattern"]
        move = {"spiral": ("spinning", "spin the other way"), "rings": ("flowing", "flow backwards"),
                "spokes": ("rotating", "rotate backwards"), "waterfall": ("falling", "drift upward"),
                "checker_tunnel": ("zooming", "zoom the other way")}[p]
        return {"structure": structure, "fingerprint": fp, "c1": a, "c2": b, "k": rng.choice([3, 4, 5, 6]),
                "freq": rng.uniform(1.2, 1.8), "move": move, "solution": f"The still picture seems to {move[1]}",
                "observe": "keep eyes on the dot, then look at the still image"}

    def _pattern(self, spec, phase):
        """phase in cycles; temporal frequency is kept < 2 Hz per pixel (no flashing)."""
        h, w = 460, 500  # half-res, upscaled
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        x = (x - w / 2) / (w / 2); y = (y - h / 2) / (w / 2)
        r = np.sqrt(x * x + y * y) + 1e-4; th = np.arctan2(y, x)
        p = spec["structure"]["pattern"]; sgn = 1 if spec["structure"]["dir"] == "a" else -1
        k = spec["k"]
        ph = 2 * np.pi * phase * sgn
        if p == "spiral":
            v = np.sin(k * th + 9 * np.log(r) - ph)
        elif p == "rings":
            v = np.sin(16 * np.log(r) * 1.2 - ph)
        elif p == "spokes":
            v = np.sin(2 * k * th - ph / k * 2)
        elif p == "waterfall":
            v = np.sin(18 * y + 1.2 * np.sin(3 * x) - ph)
        else:
            v = np.sign(np.sin(k * 2 * th)) * np.sin(6 / r - ph)
        v = np.clip(v * 2.2, -1, 1)
        c1 = np.array(cfg.C[spec["c1"]], np.float32); c2 = np.array(cfg.C[spec["c2"]], np.float32)
        t = ((v + 1) / 2)[..., None]
        img = c1 * t + np.array(cfg.C["bg"], np.float32) * (1 - t) * 0.6 + c2 * (1 - t) * 0.4
        vign = np.clip(1.25 - r * 0.55, 0, 1)[..., None]
        img = (img * vign).clip(0, 255).astype(np.uint8)
        return Image.fromarray(img).resize((2000, 1840), Image.BILINEAR).convert("RGBA")

    def draw(self, spec, st, state, p, t, T):
        g = T["t"]
        test = spec["structure"]["test"]
        moving = state in ("stare", "replay")
        if moving:
            # phase is tied to global time; total cycles are whole => seamless loop
            fe = round(T["total"] * spec["freq"]) / T["total"]
            img = self._pattern(spec, g * fe)
        else:
            img = self._pattern(spec, 0.0)
            if test == "logo" and state in ("test", "answer"):
                img = Image.new("RGBA", img.size, (40, 12, 60, 255))
                lg = Image.open(cfg.LOGO).convert("RGBA").resize((1300, 1300))
                img.alpha_composite(lg, (350, 270))
            if test == "hand" and state == "test":
                img = Image.new("RGBA", img.size, (40, 12, 60, 255))
        st.img.alpha_composite(img)
        if test == "hand" and state == "test":
            st.text((500, 420), "LOOK AT", 70, "ink"); st.text((500, 520), "YOUR HAND", 90, "lime")
        else:
            st.circle((500, 460), 16, fill="orange"); st.circle((500, 460), 16, outline=(0, 0, 0), w=3)

    def is_static(self, state):
        return state in ("test", "answer")

    def script(self, spec, rng):
        test = spec["structure"]["test"]
        mv = spec["move"]
        nowline = {"frozen": f"Stop. Now look. Is it still {mv[0]}?",
                   "hand": "Now! Look at your hand.",
                   "logo": "Now look at this. Does it look still to you?"}[test]
        return [
            Seg("hook", rng.choice(["Keep your eyes on the *orange dot*.", "Lock your eyes on the *orange dot* in the middle."]),
                "stare", hold=1.0, sfx="pop"),
            Seg("rules", "Don't follow the motion. Just the dot.", "stare", hold=3.0, stretch=True),
            Seg("hold", "Stay with it. Your brain is getting used to the movement.", "stare", hold=3.0, stretch=True),
            Seg("almost", "A few more seconds.", "stare", hold=3.0, stretch=True),
            Seg("event", nowline, "test", hold=3.8, min_dur=5.5, sfx="whoosh"),
            Seg("answer", f"Nothing is moving. But it seems to *{mv[1]}*.", "answer", hold=1.0, sfx="ding"),
            Seg("explain", "The cells that detect that motion got tired. When it stops, the opposite direction wins for a moment.",
                "answer", hold=0.8),
            Seg("replay", "Watch again, and stare a little longer this time.", "replay", hold=0.6, min_dur=3.0),
        ]

    def meta(self, spec, rng):
        test = spec["structure"]["test"]
        titles = {"hand": ["Stare at the dot, then look at your hand", "Keep your eyes on the dot. Then check your hand"],
                  "frozen": ["Watch the dot. Then watch the still image move", "It stops moving. So why is it still moving?"],
                  "logo": ["Stare at the dot. Then look at the logo", "Keep staring. Then the still logo starts to move"]}[test]
        return {"title": rng.choice(titles),
                "caption": "Keep your eyes on the orange dot, then tell us what you saw. This is the motion aftereffect: tired motion detectors make still things seem to move. Not recommended if moving patterns make you feel unwell.",
                "tags": ["motion aftereffect", "waterfall illusion", "optical illusion"]}
