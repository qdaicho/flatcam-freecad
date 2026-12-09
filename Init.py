"""Register project files without loading the GUI or the CAM application."""
import FreeCAD

FreeCAD.addImportType("FlatCAM Project (*.FlatPrj *.flatprj *.FLATPRJ)",
                      "flatcam_host.project_io")
