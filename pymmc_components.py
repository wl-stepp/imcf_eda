
from pymmcore_plus.mda import MDAEngine
from useq import MDAEvent
import time
from pymmcore_plus.core import CMMCorePlus
from typing import (
    TYPE_CHECKING,
    NamedTuple,
)
from numpy.typing import NDArray
    

class IMCFEngine(MDAEngine):
    def __init__(self, mmc: CMMCorePlus):
        super().__init__(mmc=mmc, use_hardware_sequencing=False)
        self.skip = []

    def setup_event(self, event: MDAEvent):
        if event.index.get("g", 0) in self.skip:
            return
        return super().setup_event(event)

    def exec_event(self, event: MDAEvent):
        if event.index.get("g", 0) in self.skip:
            print("SKIPPING ", time.perf_counter())
            return
        return super().exec_event(event)


# Same as in pymmcore_plus.mda._engine but should not depend on that (?)
class ImagePayload(NamedTuple):
    image: NDArray
    event: MDAEvent
    metadata: dict