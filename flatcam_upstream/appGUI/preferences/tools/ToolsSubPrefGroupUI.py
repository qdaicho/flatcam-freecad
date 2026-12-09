from flatcam_host.qt import QtWidgets
from flatcam_host.qt.QtCore import QSettings

from flatcam_upstream.appGUI.GUIElements import FCCheckBox
from flatcam_upstream.appGUI.preferences.OptionsGroupUI import OptionsGroupUI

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


class ToolsSubPrefGroupUI(OptionsGroupUI):
    def __init__(self, decimals=4, parent=None):

        super(ToolsSubPrefGroupUI, self).__init__(self, parent=parent)

        self.setTitle(str(_("Substractor Tool Options")))
        self.decimals = decimals

        # ## Subtractor Tool Parameters
        self.sublabel = QtWidgets.QLabel("<b>%s:</b>" % _("Parameters"))
        self.sublabel.setToolTip(
            _("A tool to substract one Gerber or Geometry object\n"
              "from another of the same type.")
        )
        self.layout.addWidget(self.sublabel)

        self.close_paths_cb = FCCheckBox(_("Close paths"))
        self.close_paths_cb.setToolTip(_("Checking this will close the paths cut by the subtractor object."))
        self.layout.addWidget(self.close_paths_cb)

        self.delete_sources_cb = FCCheckBox(_("Delete source"))
        self.delete_sources_cb.setToolTip(
            _("When checked will delete the source objects\n"
              "after a successful operation.")
        )
        self.layout.addWidget(self.delete_sources_cb)
        self.layout.addStretch()
