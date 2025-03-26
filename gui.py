from qtpy.QtWidgets import  QDockWidget, QWidget, QApplication, QGridLayout, QPushButton, QComboBox, QLabel, QLineEdit, QCheckBox
from _qt_classes import QWidgetRestore, QMainWindowRestore
from pymmcore_widgets import LiveButton, StageWidget, MDAWidget

OBJECTIVES = {
    "100x": "6-Plan Apo 100x NA 1.45 Oil",
    "60x":  "5-Plan Apo 60x NA 1.42 Oil",
    "40x":  "4-Apo 40x NA 1.15 Water",
    "25x":  "3-Plan Apo 25x NA 1.05 Sil",
    "10x":  "2-Plan Apo 10x NA 0.45",
    "4x":   "1-Plan Apo 4x NA 0.2",
}

#TODO: This has to be cleaned up and put into seperate widgets etc

from pymmcore_widgets import GroupPresetTableWidget
from qtpy.QtWidgets import QApplication

class MainWindow(QMainWindowRestore):
    def __init__(self, mmc, acquisition):
        super().__init__()
        self.main = QWidget()
        self.setCentralWidget(self.main)

        self._acquisition = acquisition

        self.live_button = LiveButton()
        self.switch_button = QPushButton("Objective Switch")
        self.af_button = QPushButton("Autofocus")
        self.scan_button = QPushButton("Scan")
        self.switch_button.pressed.connect(self._acquisition.objective_switch)
        self.af_button.pressed.connect(self._acquisition.autofocus)
        self.scan_button.pressed.connect(self.scan_acquisition)


        self.psf_offset = StageWidget("PFSOffset")
        self.xy = StageWidget("XYStage")

        self.group_presets = GroupPresetTableWidget(mmcore=mmc)
        self.mda = MDAWidget(mmcore=mmc)
        self.mda.control_btns.hide()

        self.main.setLayout(QGridLayout())
        self.main.layout().addWidget(self.live_button, 0, 0)
        self.main.layout().addWidget(self.switch_button, 1, 0)
        self.main.layout().addWidget(self.af_button, 2, 0)
        self.main.layout().addWidget(self.scan_button, 3, 0)

        #Stages
        self.main.layout().addWidget(self.psf_offset, 0, 1, 3, 1)
        self.main.layout().addWidget(self.xy, 0, 2, 3, 1)

        self.main.layout().addWidget(self.group_presets, 4, 0, 1, 3)
        self.main.layout().addWidget(self.mda, 5, 0, 1, 3)

    # def update_settings(self):

    def scan_acquisition(self):
        self._acquisition.settings["sequence"] = self.mda.value()
        self._acquisition.scan_acquisition()



class EDAWidget(QWidgetRestore):
    def __init__(self):
        super().__init__()
        self.main = QWidget()
        self.setCentralWidget(self.main)

        #EDA Settings
        self.objective_1 = QComboBox()
        self.objective_1.addItems(OBJECTIVES.keys())
        self.objective_2 = QComboBox()
        self.objective_2.addItems(OBJECTIVES.keys())

        # self.scan_z = QLineEdit("2")
        #etc.
        self.do_autofocus = QCheckBox("Autofocus")

        #Layout
        self.main.setLayout(QGridLayout())
        #Interaction Buttons

        #EDA settings
        self.main.layout().addWidget(QLabel("Objective 1"), 0, 1, 1, 2)
        self.main.layout().addWidget(self.objective_1,      2, 1, 1, 2)
        self.main.layout().addWidget(QLabel("Objective 2"), 3, 1, 1, 2)
        self.main.layout().addWidget(self.objective_2,      4, 1, 1, 2)
        self.main.layout().addWidget(QLabel("Width"),       5, 1)
        self.main.layout().addWidget(self.scan_width,       6, 1)
        self.main.layout().addWidget(QLabel("Height"),      5, 2)
        self.main.layout().addWidget(self.scan_height,      6, 2)
        self.main.layout().addWidget(self.do_autofocus,     7, 1, 1, 2)

    def get_acquisition_settings(self):
        return {

        }

    def closeEvent(self, event):
        "Close all windows if main window is closed."
        app = QApplication.instance()
        app.closeAllWindows()
        super().closeEvent(event)


if __name__ == "__main__":
    from convenience import init_microscope, set_dark
    from pymmcore_plus import CMMCorePlus
    from _preview import Preview
    app = QApplication([]) 
    mmc = CMMCorePlus.instance()
    init_microscope(mmc)

    from pymmc_components import IMCFEngine
    from _acquisition import EDAAcquisition, TEST_SETTINGS
    engine = IMCFEngine(mmc)
    mmc.mda.set_engine(engine)
    acquisition = EDAAcquisition(mmc, TEST_SETTINGS)

    window = MainWindow(mmc, acquisition)
    preview = Preview(mmcore=mmc)
    window.show()
    preview.show()

    set_dark(app)

    app.exec_()