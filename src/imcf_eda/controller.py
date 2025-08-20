from typing import TYPE_CHECKING

from qtpy.QtCore import Signal, QObject, QThread
if TYPE_CHECKING:
    from pymmcore_plus import CMMCorePlus
    from imcf_eda.gui.eda import EDAGUI
    from imcf_eda.model import EDASettings
    from typing import List
from imcf_eda.gui.eda import QOverview
from imcf_eda.gui.progress import MDAProgress
import numpy as np
from threading import Thread, Lock
from pathlib import Path
import json
import yaml

from imcf_eda.actuator import SpatialActuator
from imcf_eda.analyser import MIPAnalyser
from imcf_eda.interpreter import PositionInterpreter
from imcf_eda.writer import IMCFWriter
import time
from imcf_eda.events import EventHub

from pymmcore_plus.mda import handlers
from useq import MDASequence, Position

from imcf_eda.gui._preview import Preview
from imcf_eda.gui._qt_classes import PromptWindow
from imcf_eda.logger import setup_logging

class Controller(QObject):
    scan_finished = Signal()
    analysis_finished = Signal()

    def __init__(self, model: 'EDASettings', view: 'EDAGUI',
                 mmc: 'CMMCorePlus', event_hub: 'EventHub', main_overview: 'Preview' = None
                 ):
        super().__init__()
        self.model = model
        self.view = view
        self.mmc = mmc
        self.event_hub = event_hub
        self.is_acquiring = False
        self.prompt = None
        self.main_overview = main_overview
        self.actuator = None
        self.analyser = None
        self.interpreter = None
        self.n_positions = None
        self.lock = Lock()

        self.fov_select = QOverview(
            fov_size=self.model.overview.parameters.fov_size, 
            ov_size=self.mmc.getImageWidth()*self.mmc.getPixelSizeUm())
        self.fov_select.new_fovs.connect(self.rcv_fovs)
        self.mmc.events.XYStagePositionChanged.connect(
            self.fov_select.overview.update_position)
        # self.mmc.events.propertyChanged.connect(self.report_change)
        self.mmc.events.devicePropertyChanged('Nosepiece', 'Label').connect(
            self.update_fov_size)

        settings = {"rot": 0, "mirror_x": True, "mirror_y": False}
        self.preview = Preview(mmcore=self.mmc, acq=True, settings=settings, name="prev_2")
        self.preview.show()
        # self.preview_2 = Preview(mmcore=self.mmc, acq=True, view_channel=1)
        
        self.logger = None

        self.view.overview.button.pressed.connect(self.run_overview)
        self.view.scan.oil_btn.pressed.connect(self.add_oil)
        self.view.start_btn.pressed.connect(self.start)
        self.view.cancel_btn.pressed.connect(self.mmc.mda.cancel)
        self.view.load_btn.pressed.connect(self._load_pos)
        self.analysis_finished.connect(self._load_pos)
        self.mmc.mda.events.sequenceCanceled.connect(self.cancel_mda)

    # def report_change(self, name, prop, value):
    #     print(name, prop, value)

    def update_fov_size(self, obj):
        pix = self.mmc.getImageWidth()
        um = self.mmc.getPixelSizeUm()
        print('Changed OBJ', pix, um)
        self.fov_select.overview.update_fov_size(pix*um)


    def run_overview(self):
        self.mmc.stopSequenceAcquisition()
        overview_mda = self.model.overview.mda
        current_pos = self.mmc.getXYPosition()
        overview_mda = overview_mda.replace(stage_positions=[(current_pos[0], current_pos[1])])
        self.mmc.setConfig(self.model.config.objective_group,
                           self.model.overview.parameters.objective)
        self.path = Path(self.view.save_info.save_dir.text()) / \
            self.view.save_info.save_name.text().split(".")[0]
        self.path = self.increment_path(self.path, 'overview.ome.zarr')
        self.writer = IMCFWriter(self.path / "overview.ome.zarr")
        print(overview_mda)
        self.mmc.run_mda(overview_mda, block=True, output=self.writer)
        self.fov_select.setWindowTitle("Overview")
        self.fov_select.load_data(
            self.path/"overview.ome.zarr",
            settings=self.model.overview.parameters)
        self.fov_select.show()

    def rcv_fovs(self, fovs: 'List[List[np.ndarray]]'):
        print("FOVs received in EDA GUI", len(fovs))
        scan_mda = self.model.scan.mda
        all_fovs = [item for sublist in fovs for item in sublist]
        all_fovs = [Position(x=item[1], y=item[0], name=f"FOV_{i:03d}") for i, item in enumerate(all_fovs)]
        scan_mda = scan_mda.replace(stage_positions=all_fovs)
        self.view.scan.mda.setValue(scan_mda)
        self.model.scan.mda = scan_mda
        path = Path(self.view.save_info.save_dir.text()) / \
            self.view.save_info.save_name.text().split(".")[0]
        with open(path / "scan_seq.json", "w") as file:
            json.dump(self.model.scan.mda.model_dump(), file)
        self.view.tabs.setCurrentIndex(1)

    def start(self):
        path = Path(self.view.save_info.save_dir.text()) / \
            self.view.save_info.save_name.text().split(".")[0]
        self.logger = setup_logging(path/'output.log', force_reconfigure=True)
        if self.view.do_analyse.isChecked():
            self.scan_finished.connect(self.analyse_thr)
        if self.view.do_acquire.isChecked():
            self.analysis_finished.connect(self.acquire_thr)
        if not self.view.do_scan.isChecked():
            self.analyse_thr()
        else:
            self.scan_thr()

    def scan(self):
        self.mmc.stopSequenceAcquisition()
        path = Path(self.view.save_info.save_dir.text()) / \
            self.view.save_info.save_name.text().split(".")[0]
        self._save_settings(self.model, path/'settings.yaml')
        self.analyser = MIPAnalyser(self.mmc, self.event_hub,
                                    self.model.analyser, path)
        self.interpreter = PositionInterpreter(self.mmc, self.event_hub,
                                               acq_settings=self.model.acquisition,  path=path)
        self.actuator = SpatialActuator(
            self.mmc, self.event_hub, self.model, self.analyser,
            self.interpreter, path)
        self.actuator.save_cam_exposures()
        if self.view.do_scan.isChecked():
            self.mmc.mda.events.sequenceFinished.connect(self.scan_cleanup)
            self.actuator.scan()

    def scan_cleanup(self, _):
        self.mmc.mda.events.sequenceFinished.disconnect(self.scan_cleanup)
        self.lock.release()
        time.sleep(1)
        self.prog.deleteLater()
        self.actuator.reset_cam_exposures()
        self.scan_finished.emit()

    def cancel_mda(self):
        try:
            self.scan_finished.disconnect(self.analyse_thr)
        except:
            print('Analysis was not scheduled')

    def analyse(self):
        path = Path(self.view.save_info.save_dir.text()) / \
            self.view.save_info.save_name.text().split(".")[0]
        if not self.analyser:
            self.analyser = MIPAnalyser(self.mmc, self.event_hub,
                                        self.model.analyser, path)
        if not self.interpreter:
            self.interpreter = PositionInterpreter(self.mmc, self.event_hub,
                                                   acq_settings=self.model.acquisition, path=path)
        else:
            self.interpreter.reset()
        self.analyser.analyse()
        self.acq_seq, self.n_positions = self.interpreter.interpret()
        self.model.acquisition.mda = self.acq_seq
        self.analysis_finished.emit()
        self.view.tabs.setCurrentIndex(3)
        self.lock.release()

    def acquire(self):
        print("ACQUIRE")
        self.mmc.stopSequenceAcquisition()
        path = Path(self.view.save_info.save_dir.text()) / \
            self.view.save_info.save_name.text().split(".")[0]
        if not self.actuator:
            self.actuator = SpatialActuator(
                self.mmc, self.event_hub, self.model, self.analyser,
                self.interpreter, path)
        self.actuator.save_cam_exposures()
        self.actuator.settings.acquisition.mda = self.view.acquisition.mda.value()
        self.mmc.mda.events.sequenceFinished.connect(self.acquire_cleanup)
        self.actuator.acquire(path / "acquisition.ome.zarr")

    def acquire_cleanup(self, _):
        self.mmc.mda.events.sequenceFinished.disconnect(self.acquire_cleanup)
        self.prog.deleteLater()
        self.actuator.reset_pos()
        if self.main_overview:
            self.main_overview.setWindowTitle("Preview")
        self.actuator.reset_cam_exposures()
        print("Acquistion Done")
        self.lock.release()

    def scan_thr(self):
        self.lock.acquire()
        self.preview.show()
        # self.preview_2.show()
        self.preview.setWindowTitle("Scan SubChannel 0")
        if self.main_overview:
            self.main_overview.setWindowTitle("Scan SubChannel 1")
        # self.preview_2.setWindowTitle("Scan Channel 1")
        self.prog = MDAProgress(self.mmc)
        self.prog.show()
        self.scan_thread = Thread(target=self.scan)
        self.scan_thread.start()

    def analyse_thr(self):
        self.lock.acquire()
        if not self.view.do_analyse.isChecked():
            self.analysis_finished.emit()
            return
        if self.main_overview:
            self.main_overview.setWindowTitle("Preview")
        self.analysis_thread = Thread(target=self.analyse)
        self.analysis_thread.start()
        try:
            self.scan_finished.disconnect(self.analyse_thr)
        except TypeError:
            pass

    def acquire_thr(self):
        self.lock.acquire()
        self.preview.setWindowTitle("Acquisition SubChannel 0")
        if self.main_overview:
            self.main_overview.setWindowTitle("Acquisition SubChannel 1")
        # self.preview_2.setWindowTitle("Acquisition Channel 1")
        self.prog = MDAProgress(self.mmc, self.n_positions)
        self.prog.show()
        self.acquire_thread = Thread(target=self.acquire)
        self.acquire_thread.start()
        try:
            self.analysis_finished.disconnect(self.acquire_thr)
        except TypeError:
            pass

    def increment_path(self, path, sub_folder):
        print("INCREMENT PATH")
        while (path / sub_folder).is_dir():
            name = self.view.save_info.save_name.text().split(".")[0]
            n = int(self.view.save_info.save_name.text().split(".")[0][-3:])
            name = name[:-3] + str(n+1).zfill(3)
            self.view.save_info.save_name.setText(name)
            path = Path(self.view.save_info.save_dir.text()) / \
                self.view.save_info.save_name.text().split(".")[0]
        return path

    def live(self, objective, channel):
        if not self.is_acquiring:
            # Start the acquisition

            self.preview.mmc_connect()
            self.preview.show()
            # self.preview_2.mmc_connect()
            # self.preview_2.show()

            # Set configuration based on model settings
            self.mmc.setConfig(self.model.config.objective_group, objective)
            self.mmc.setConfig(self.model.config.channel_group, channel)

            # Start acquisition
            self.mmc.startContinuousSequenceAcquisition()
            self.is_acquiring = True

        else:
            # Stop the acquisition
            self.mmc.stopSequenceAcquisition()
            self.preview.mmc_disconnect()
            self.preview.hide()
            # self.preview_2.mmc_disconnect()
            # self.preview_2.hide()
            self.is_acquiring = False

    def add_oil(self):
        self.prompt = PromptWindow()
        self.prompt.show()
        self.oil_orig_z = self.mmc.getPosition(self.model.config.corse_z_stage)
        self.oil_orig_pos = self.mmc.getXYPosition()

        self.mmc.setPosition(self.model.config.corse_z_stage, 0)
        self.mmc.setXYPosition(self.oil_orig_pos[0], 24000)
        self.mmc.setConfig(self.model.config.objective_group,
                           self.model.scan.parameters.objective)
        self.prompt.okButton.clicked.connect(self.reset_position_thr)

    def reset_position_thr(self):
        self.prompt.okButton.setEnabled(False)
        self.reset_thread = Thread(target=self.reset_position)
        self.prompt.close()
        self.reset_thread.start()

    def reset_position(self):
        pos = self.model.scan.mda.stage_positions[0]
        # check here if there are actually positions in the mda, otherwise use the original position
        self.mmc.setXYPosition(pos.x, pos.y)
        time.sleep(1)
        self.mmc.setPosition(self.model.config.corse_z_stage, self.oil_orig_z)

    def _load_pos(self):
        path = Path(self.view.save_info.save_dir.text()) / \
            self.view.save_info.save_name.text().split(".")[0]
        if (path/"scan_seq.json").exists():
            with open(path/"scan_seq.json", "r") as file:
                seq = MDASequence.model_validate(json.load(file))
                pos = [pos.model_dump() for pos in seq.stage_positions]
                self.model.scan.mda = self.model.scan.mda.replace(
                    stage_positions=pos)
            self.view.scan.mda.setValue(
                self.view.scan.settings.mda)
        if (path/"imaging_sequence.json").exists():
            with open(path / "imaging_sequence.json", "r") as file:
                seq = MDASequence.model_validate(json.load(file))
                pos = [pos.model_dump() for pos in seq.stage_positions]
                self.model.acquisition.mda = self.model.acquisition.mda.replace(
                    stage_positions=pos)
            self.view.acquisition.mda.setValue(
                self.view.acquisition.settings.mda)

    def _save_settings(self, settings, path):
        with open(path, 'w') as file:
            yaml.dump(settings.as_dict(), file, default_flow_style=False)
