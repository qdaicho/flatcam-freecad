"""Register the original application without duplicating any CAM commands."""
import FreeCADGui
from .paths import resource


class OpenOriginal:
    def GetResources(self):
        return {"MenuText": "Open FlatCAM", "ToolTip": "Open the original FlatCAM workspace",
                "Pixmap": resource("assets/resources/flatcam_icon32.png")}

    def Activated(self):
        from .runtime import activate
        activate()

    def IsActive(self):
        return True


class FlatCAMOriginalWorkbench(FreeCADGui.Workbench):
    MenuText = "FlatCAM Original"
    ToolTip = "FlatCAM's original interface, tools and project workflow"
    Icon = resource("assets/resources/flatcam_icon32.png")

    def Initialize(self):
        from .runtime import prepare
        prepare()
        FreeCADGui.addCommand("FlatCAMOriginal_Open", OpenOriginal())
        self.appendMenu("FlatCAM", ["FlatCAMOriginal_Open"])

    def Activated(self):
        from .runtime import activate
        activate()

    def Deactivated(self):
        from .runtime import deactivate
        deactivate()

    def GetClassName(self):
        return "Gui::PythonWorkbench"
