"""Mechanism interface used by the Illusion Designer agent."""
from dataclasses import dataclass, field
import hashlib
import json


@dataclass
class Seg:
    id: str
    say: str = ""            # spoken English line ("" = silence)
    state: str = ""          # visual state key for the mechanism
    hold: float = 0.6        # silence after the voice line (thinking time)
    min_dur: float = 0.0     # minimum segment length
    sub: str | None = None   # subtitle text with *highlights* (defaults to say)
    stretch: bool = False    # may be lengthened to reach the 40-55s window
    sfx: str = ""            # optional sound effect at segment start: pop|whoosh|ding|tick


def fingerprint(structure: dict) -> str:
    """Hash of the puzzle STRUCTURE only. Colors, exact numbers, rotation and small
    offsets are deliberately excluded, so recoloring an old puzzle is not 'new'."""
    blob = json.dumps(structure, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


class Mechanism:
    name = "base"
    family = ""        # human label for the registry/email
    long_cycle = False

    def design(self, rng, taken: set) -> dict:
        raise NotImplementedError

    def script(self, spec: dict, rng) -> list[Seg]:
        raise NotImplementedError

    def draw(self, spec: dict, st, state: str, p: float, t: float, T: dict):
        """Draw onto Stage `st`. p = progress 0..1 inside the segment, t = seconds into
        segment, T = timing info for the whole clip."""
        raise NotImplementedError

    def is_static(self, state: str) -> bool:
        return False

    def verify(self, spec: dict) -> list[str]:
        """QC: return a list of problems with the puzzle's answer/logic (empty = ok)."""
        return []

    def meta(self, spec: dict, rng) -> dict:
        """English titles/captions."""
        raise NotImplementedError

    # helper: choose a structure that is not in `taken`
    @staticmethod
    def pick_unique(rng, taken, builder, tries=400):
        for _ in range(tries):
            structure = builder()
            fp = fingerprint(structure)
            if fp not in taken:
                return structure, fp
        return None, None
