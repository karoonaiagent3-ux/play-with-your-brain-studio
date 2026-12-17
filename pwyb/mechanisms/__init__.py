from .length import Length
from .afterimage import Afterimage
from .hidden import Hidden
from .bistable import Bistable
from .oddone import OddOne
from .adaptation import Adaptation
from .samecolor import SameColor
from .stillmotion import StillMotion
from .countlogic import CountLogic

# Owner, 17 Dec 2026: no more spot-the-difference / odd-one-out clips. Kept in code, out of rotation.
RETIRED = {"oddone"}
EVERY = {m.name: m for m in (Length(), Afterimage(), Hidden(), Bistable(), OddOne(), Adaptation(),
                                  SameColor(), StillMotion(), CountLogic())}
ALL = {k: v for k, v in EVERY.items() if k not in RETIRED}
