from flatcam_host.qt import QtWidgets
from flatcam_host.qt.QtCore import QSettings

from flatcam_upstream.appGUI.preferences.gerber.GerberEditorPrefGroupUI import GerberEditorPrefGroupUI
from flatcam_upstream.appGUI.preferences.gerber.GerberExpPrefGroupUI import GerberExpPrefGroupUI
from flatcam_upstream.appGUI.preferences.gerber.GerberAdvOptPrefGroupUI import GerberAdvOptPrefGroupUI
from flatcam_upstream.appGUI.preferences.gerber.GerberOptPrefGroupUI import GerberOptPrefGroupUI
from flatcam_upstream.appGUI.preferences.gerber.GerberGenPrefGroupUI import GerberGenPrefGroupUI

import gettext
import flatcam_upstream.appTranslation as fcTranslate
import builtins

fcTranslate.apply_language('strings')
from flatcam_upstream.appTranslation import translate as _

settings = QSettings("FreeCAD", "FlatCAMOriginal")
if settings.contains("machinist"):
    machinist_setting = settings.value('machinist', type=int)
else:
    machinist_setting = 0


class GerberPreferencesUI(QtWidgets.QWidget):

    def __init__(self, decimals, parent=None):
        QtWidgets.QWidget.__init__(self, parent=parent)
        self.layout = QtWidgets.QHBoxLayout()
        self.setLayout(self.layout)
        self.decimals = decimals

        self.gerber_gen_group = GerberGenPrefGroupUI(decimals=self.decimals)
        self.gerber_gen_group.setMinimumWidth(250)
        self.gerber_opt_group = GerberOptPrefGroupUI(decimals=self.decimals)
        self.gerber_opt_group.setMinimumWidth(250)
        self.gerber_exp_group = GerberExpPrefGroupUI(decimals=self.decimals)
        self.gerber_exp_group.setMinimumWidth(230)
        self.gerber_adv_opt_group = GerberAdvOptPrefGroupUI(decimals=self.decimals)
        self.gerber_adv_opt_group.setMinimumWidth(200)
        self.gerber_editor_group = GerberEditorPrefGroupUI(decimals=self.decimals)
        self.gerber_editor_group.setMinimumWidth(200)

        self.vlay = QtWidgets.QVBoxLayout()
        self.vlay.addWidget(self.gerber_opt_group)
        self.vlay.addWidget(self.gerber_adv_opt_group)
        self.vlay.addWidget(self.gerber_exp_group)
        self.vlay.addStretch()

        self.layout.addWidget(self.gerber_gen_group)
        self.layout.addLayout(self.vlay)
        self.layout.addWidget(self.gerber_editor_group)

        self.layout.addStretch()
