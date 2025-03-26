from pathlib import Path

from pymmcore_plus import CMMCorePlus
from pymmcore_plus.mda.handlers import OMEZarrWriter
from pymmcore_plus.mda import mda_listeners_connected
import useq
import json

PFS_OFFSETS = {    
    "6-Plan Apo 100x NA 1.45 Oil":  0,
    "5-Plan Apo 60x NA 1.42 Oil":  9000,
    "4-Apo 40x NA 1.15 Water":     0,
    "3-Plan Apo 25x NA 1.05 Sil":  0,
    "2-Plan Apo 10x NA 0.45":      8520,
    "1-Plan Apo 4x NA 0.2":        7640,
    }

#TODO: get these from cfg file
PX_SIZES = {    
    "6-Plan Apo 100x NA 1.45 Oil":  0.065,
    "5-Plan Apo 60x NA 1.42 Oil":  0.10833,
    "4-Apo 40x NA 1.15 Water":     0.1625,
    "3-Plan Apo 25x NA 1.05 Sil":  0.26,
    "2-Plan Apo 10x NA 0.45":      0.67766,
    "1-Plan Apo 4x NA 0.2":        1.625,
    }


class EDAAcquisition():
    def __init__(self, mmcore: CMMCorePlus, settings: dict):
        super().__init__()
        self._mmc = mmcore
        self.settings = settings

    def objective_switch(self):
        current = self._mmc.getCurrentConfig("4-Objective")
        if current == self.settings.get("objective_1", None):
            self._mmc.setConfig("4-Objective", self.settings["objective_2"])
        else:
            self._mmc.setConfig("4-Objective", self.settings["objective_1"])
            
    def autofocus(self):
        if not self.settings["autofocus"]:
            return
        self._mmc.setPosition("PFSOffset", PFS_OFFSETS.get(self._mmc.getCurrentConfig("4-Objective"), 7000))
        self._mmc.fullFocus()
        self._mmc.setProperty("PFS", "FocusMaintenance", "On")

    def scan_acquisition(self, engine = None):
        # Set starting objective
        self._mmc.setConfig("4-Objective", self.settings["objective_1"])
        self.autofocus() # skipped depending on settings

        orig_pos = self._mmc.getXYPosition()
        position_sequence = useq.MDASequence(stage_positions = [(*orig_pos, self._mmc.getPosition())])
        #Acquisition 1
        writer = OMEZarrWriter(Path(self.settings["save"]) / STORE_NAMES[0], overwrite=True)
        # This takes the sequence out of the settings and updates the position via pydantic "magic"
        mda_sequence = useq.MDASequence().model_validate(position_sequence.model_copy(update=self.settings["sequence"].model_dump(exclude="stage_positions")).model_dump())
        with mda_listeners_connected(writer):
            self._mmc.run_mda(mda_sequence, block=True)

        self.objective_switch()
        self.autofocus() # skipped depending on settings
        if self._mmc.mda.engine:
            self._mmc.mda.engine.skip = [1, 5, 6, 23]
        #Acquisition 2
        writer2 = OMEZarrWriter(Path(self.settings["save"]) / STORE_NAMES[1], overwrite=True)
        position_sequence = useq.MDASequence(stage_positions = [(*orig_pos, self._mmc.getPosition())])
        mda_sequence2 = useq.MDASequence().model_validate(position_sequence.model_copy(update=self.settings["sequence"].model_dump(exclude="stage_positions")).model_dump())
        with mda_listeners_connected(writer2):
            self._mmc.run_mda(mda_sequence2, block=True)
        # We do this after, so that the fov_size is written
        self._mmc.setXYPosition(orig_pos[0], orig_pos[1])


TEST_SETTINGS = {
    "objective_1": "5-Plan Apo 60x NA 1.42 Oil",
    "objective_2": "6-Plan Apo 100x NA 1.45 Oil",
    "sequence": useq.MDASequence(
            stage_positions = [(0, 0)], # This will be overwritten with the current position
            # channels = [useq.Channel(config="1-DAPI", group="3-Channel"), useq.Channel(config="3-Cy3", group="3-Channel")],
            z_plan = {"range": 10, "step": 2},
            grid_plan={"width": 1000, "height": 1000, "mode": "column_wise", "relative_to": "top_left"}

                ),
    "autofocus": False,
    "save": "data/"
}

STORE_NAMES = ["grid5.ome.zarr", "grid6.ome.zarr"]

if __name__ == "__main__":
    import shutil
    try:
        shutil.rmtree(Path(TEST_SETTINGS["save"]) / STORE_NAMES[0])
        shutil.rmtree(Path(TEST_SETTINGS["save"]) / STORE_NAMES[1])
    except FileNotFoundError:
        pass
    from pymmcore_plus import CMMCorePlus
    from pymmc_components import IMCFEngine
    mmc = CMMCorePlus.instance()
    mmc.loadSystemConfiguration("C:/Program Files/Micro-Manager-2.0.3_June24/CSU-W1C_4dualcam_piezo.cfg")
    mmc.setConfig("1-System", "Startup-Confocal")
    mmc.setConfig("2-Camera Mode", "1-Single Camera")
    mmc.setConfig("3-Channel", "3-Cy3")
    mmc.setProperty("NIDAQAO-Dev1/ao4 561", "Voltage", 1)
    mmc.setProperty("NIDAQAO-Dev1/ao0 405", "Voltage", 2)
    mmc.setChannelGroup("3-Channel")
    engine = IMCFEngine(mmc)
    mmc.mda.set_engine(engine)
    acquisition = EDAAcquisition(mmc, TEST_SETTINGS)
    acquisition.scan_acquisition()