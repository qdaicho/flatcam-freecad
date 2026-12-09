import pkgutil
import importlib
import sys

# allowed command modules (please append them alphabetically ordered)
import flatcam_upstream.tclCommands.TclCommandAddCircle
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandAddPolygon
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandAddPolyline
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandAddRectangle
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandAlignDrill
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandAlignDrillGrid
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandBbox
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandBounds
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandClearShell
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandCncjob
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandCopperClear
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandCutout
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandDelete
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandDrillcncjob
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandExportDXF
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandExportExcellon
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandExportGerber
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandExportGcode
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandExportSVG
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandExteriors
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandGeoCutout
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandGeoUnion
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandGetNames
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandGetPath
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandGetSys
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandHelp
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandInteriors
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandIsolate
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandFollow
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandJoinExcellon
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandJoinGeometry
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandListSys
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandMillDrills
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandMillSlots
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandMirror
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandNew
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandNregions
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandNewExcellon
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandNewGeometry
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandNewGerber
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandOffset
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandOpenDXF
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandOpenExcellon
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandOpenFolder
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandOpenGCode
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandOpenGerber
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandOpenProject
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandOpenSVG
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandOptions
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandPaint
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandPanelize
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandPlotAll
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandPlotObjects
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandQuit
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandSaveProject
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandSaveSys
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandScale
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandSetActive
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandSetOrigin
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandSetPath
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandSetSys
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandSkew
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandSplitGeometry
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandSubtractPoly
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandSubtractRectangle
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandVersion
from flatcam_upstream import tclCommands
import flatcam_upstream.tclCommands.TclCommandWriteGCode
from flatcam_upstream import tclCommands


__all__ = []

for loader, name, is_pkg in pkgutil.walk_packages(__path__):
    module = importlib.import_module(__name__ + "." + name)
    __all__.append(name)


def register_all_commands(app, commands):
    """
    Static method which registers all known commands.

    Command should  be for now in directory tclCommands and module should start with TCLCommand
    Class  have to follow same  name as module.

    we need import all  modules  in top section:
    import tclCommands.TclCommandExteriors
    at this stage we can include only wanted  commands  with this, auto loading may be implemented in future
    I have no enough knowledge about python's anatomy. Would be nice to include all classes which are descendant etc.

    :param app: FlatCAMApp
    :param commands: List of commands being updated
    :return: None
    """

    tcl_modules = {k: v for k, v in list(
        sys.modules.items()) if k.startswith(__name__ + '.TclCommand')}

    for key, mod in list(tcl_modules.items()):
        if key != __name__ + '.TclCommand':
            class_name = key.rsplit('.', 1)[1]
            class_type = getattr(mod, class_name)
            command_instance = class_type(app)

            for alias in command_instance.aliases:
                try:
                    description = command_instance.description
                except AttributeError:
                    description = ''
                commands[alias] = {
                    'fcn': command_instance.execute_wrapper,
                    'help': command_instance.get_decorated_help(),
                    'description': description
                }
