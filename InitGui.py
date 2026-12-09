"""FreeCAD's legacy addon entry point (also supported by current releases)."""
from flatcam_host.workbench import FlatCAMOriginalWorkbench
import FreeCADGui

FreeCADGui.addWorkbench(FlatCAMOriginalWorkbench())
