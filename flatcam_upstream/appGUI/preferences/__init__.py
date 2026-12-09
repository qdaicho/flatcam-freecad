from flatcam_upstream.appGUI.GUIElements import *
from flatcam_host.qt.QtCore import QSettings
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
