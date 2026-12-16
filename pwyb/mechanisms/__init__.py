from .length import Length
from .afterimage import Afterimage
from .hidden import Hidden
from .bistable import Bistable
from .oddone import OddOne
from .adaptation import Adaptation

ALL = {m.name: m for m in (Length(), Afterimage(), Hidden(), Bistable(), OddOne(), Adaptation())}
