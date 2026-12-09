# FlatCAM Original for FreeCAD

This workbench hosts the **complete original FlatCAM 8.994 Beta application**
inside FreeCAD. The original menus, Project / Properties / Tool notebook,
object panels, tools, editors, Tcl console, machining routines, preprocessors,
and FlatCAM project files remain the working application.

The baseline is commit `ebf5cb9e3094362c4b0774a54cf119559c02211d` from the
original FlatCAM repository bundled in the supplied archive. That archive also
contains an older 8.5 checkout. This package explicitly targets the complete
8.994 Beta tree; it is not an assertion that the two upstream interfaces are
identical.

## Screenshots

Actual FreeCAD runtime captures, not mockups:

![Original Geometry properties in FreeCAD](examples/FlatCAM_Original_Geometry_In_FreeCAD.png)

![Original CNC Job in FreeCAD](examples/FlatCAM_Original_CNC_In_FreeCAD.png)

## Install and update from Git

Find your FreeCAD user Mod directory as described below. Once the `freecad-original` branch is published, close FreeCAD and run:

```bash
cd /path/to/FreeCAD/Mod
git clone --branch freecad-original --single-branch https://github.com/qdaicho/FlatCAM.git FlatCAMOriginal
cd FlatCAMOriginal
/path/to/matching/python tools/install_dependencies.py
```

Restart FreeCAD and select **FlatCAM Original**. To update, close FreeCAD and run `git pull --ff-only` in the installed `FlatCAMOriginal` directory. Re-run the dependency installer if requirements change. Private dependencies are ignored by Git. Back up projects before upgrading.

## What opens in FreeCAD

Select **FlatCAM Original** in the workbench selector. FreeCAD displays the
original FlatCAM `MainGUI` in its document area. FlatCAM's own menu bar,
toolbars, notebook, canvas and status bar stay together, with the original
callbacks attached to their original controls.

The familiar sequence remains:

1. Use FlatCAM's **File** menu to open Gerber and Excellon files.
2. Select a Gerber object in **Project**, then use its original **Properties**.
3. Open **Isolation Tool**, select tools and settings, and generate geometry.
4. Select the resulting Geometry object and edit its original tool table and
   machining properties.
5. Generate the CNC Job, inspect it, and export with the original preprocessor.
6. Save and reopen the project as a FlatCAM `.FlatPrj` file.

The original layouts, preferences, tool database and editors remain available.
The default canvas for a new hosted configuration is FlatCAM's original
**Legacy / 2D Matplotlib** canvas. A saved user choice of the original 3D canvas
is respected; that option needs a working matching Qt/OpenGL environment.

## Install

This is a source workbench package. FreeCAD and its matching Python dependencies
must already be available, or the dependencies must be installed explicitly.

1. Find your user Mod directory in FreeCAD's Python console:

   ```python
   import os, FreeCAD
   print(os.path.join(FreeCAD.getUserAppDataDir(), "Mod"))
   ```

2. Close FreeCAD. Extract this folder into that directory. You can name the
   folder `FlatCAMOriginal` to keep it separate from another workbench. The
   resulting folder must contain `InitGui.py`, `flatcam_host`, and
   `flatcam_upstream` directly, without an extra nested folder.
3. Install dependencies using the Python interpreter matching your FreeCAD
   distribution. Read **DEPENDENCIES.md** first. From this workbench directory:

   ```bash
   /path/to/matching/python tools/install_dependencies.py
   ```

   The helper installs into the private `deps` folder. It does not install
   another Qt binding or modify system packages. If your matching interpreter
   has no pip, `--pip-python /path/to/python-with-pip` is supported.
4. Restart FreeCAD and select **FlatCAM Original**. The original application
   loads only when the workbench is activated. The FreeCAD **FlatCAM → Open
   FlatCAM** menu can reopen the workspace view.

For a source installation whose dependencies are already on FreeCAD's Python
path, step 3 is unnecessary. Startup reports missing or conflicting dependencies;
it never runs a package installer automatically.

For an update, close FreeCAD and replace the code in the same installed
workbench folder, keeping its existing `deps` directory. Restart FreeCAD so
the new project-file registration is loaded. Hosted preferences and projects
are stored separately from the workbench's code.

## FreeCAD Open, Save and desktop opening

Version **0.2.0** registers `.FlatPrj` in FreeCAD's main **File → Open** dialog.
Opening a project there, or passing its path to the FreeCAD executable,
automatically activates **FlatCAM Original** and uses the original project
loader. The format and object serialization remain unchanged.

While the actual FlatCAM document tab is active, FreeCAD's main **File → Save**,
**File → Save As** and Save toolbar button save the FlatCAM project. Save As
uses the original FlatCAM dialog and `.FlatPrj` extension. Selecting a CAD tab
restores FreeCAD's native Save actions, even if FlatCAM is still the selected
workbench. Native CAD documents continue to save as `.FCStd`.

FlatCAM's existing keyboard handling inside its own panels is preserved:
Ctrl+S still follows its original context, including editors, Preferences and
the tool database. At the FreeCAD window level, the active FlatCAM workspace
also receives Ctrl+S and Ctrl+Shift+S for project Save and Save As.

There is one FlatCAM project per workspace. Opening another project asks about
unsaved work and requires active operations or editors to finish first. The loader
checks the input, keeps a temporary backup using the original serializer, and
restores that backup if loading fails after resetting the old project. Cancel
leaves the current project intact. The integration does not create a placeholder
FreeCAD document or merge FlatCAM objects into an existing CAD document.

### Ubuntu double-click setup

After installing the workbench and its dependencies, run this once from its
folder, substituting the actual executable of the FreeCAD installation that
contains this workbench:

```bash
python3 tools/install_file_association.py --freecad /absolute/path/to/FreeCAD-or-AppImage
```

For a distribution installation that uses `/usr/bin/freecad`, use that path.
For an AppImage, use its actual executable path. The helper registers `.FlatPrj`
for your user account and makes the supplied FreeCAD executable its default
opener. It does not require sudo. Double-clicking a project then launches FreeCAD
with that project path, and the registered importer opens the FlatCAM workspace.

To remove the association and restore the prior setting where appropriate:

```bash
python3 tools/install_file_association.py --uninstall
```

See **FILE_ASSOCIATION.md** for details. This setup is explicit; activating the
workbench does not change desktop defaults automatically.

## Projects, preferences and switching workbenches

FlatCAM objects remain original FlatCAM objects. `.FlatPrj` is the project
format, and the original compressed/uncompressed serializer is used. Saving
a FreeCAD `.FCStd` document does not save the FlatCAM session. This package does
not add a second object model or force a FreeCAD CAM Job into the workflow.
The new host integration covers Open, Save and Save As. FreeCAD's Save All
remains its native command for CAD documents.

Switching workbenches hides the FlatCAM workspace and retains the same session,
objects, selected controls, active editors and workers. Returning to it restores
that session. FlatCAM's **File → Exit** leaves the workspace without terminating
FreeCAD. Closing FreeCAD checks the original session for unsaved changes and
uses the original serializer if you choose Save.

Hosted data lives under `FreeCAD.getUserAppDataDir()/FlatCAMOriginal`; Qt settings
use the `FreeCAD / FlatCAMOriginal` namespace. Existing standalone FlatCAM data
is not overwritten. Original `.FlatConfig` import and `.FlatDB` tool-database
controls remain available. Copy custom preprocessors into the hosted data
directory's `preprocessors` folder if you use them.

## Small host layer, complete upstream application

| Location | Responsibility |
| --- | --- |
| `Init.py`, `InitGui.py`, `flatcam_host/workbench.py` | Lazy FreeCAD workbench registration and activation |
| `flatcam_host/runtime.py` | Window ownership, workbench switching, host-safe exit, worker lifetime |
| `flatcam_host/project_io.py` | FreeCAD project-file dispatch, replacement confirmation and recovery through the original serializer |
| `flatcam_host/file_actions.py` | Main Save/Save As actions scoped to the actual active FlatCAM tab |
| `flatcam_host/qt.py` | Original PyQt spellings backed by FreeCAD's existing PySide |
| `flatcam_host/dependencies.py` | Dependency checks and matching plotting backend |
| `flatcam_host/paths.py` | Absolute original resource paths |
| `flatcam_host/preprocessors.py` | Original custom preprocessor imports scoped to this workbench |
| `flatcam_upstream/` | Complete pinned original source and assets |
| `tools/prepare_upstream.py` | Reproducible, compatibility-only source preparation |
| `tools/install_file_association.py` | Explicit per-user Ubuntu project-file association and uninstall |
| `UPSTREAM_CHANGES.patch` | Every textual change against the pinned original source |
| `provenance.json` | Original and adapted SHA-256 for every upstream file |
| `tests/` | Native UI/lifecycle checks and recorded validation evidence |

Imports are scoped to `flatcam_upstream`, avoiding generic top-level module
names in FreeCAD. Resource lookup does not change FreeCAD's working directory.
Translation setup does not replace the host's built-in `_`. Qt adaptation does
not mutate FreeCAD's native Qt modules or install a fake global `PyQt5` package.

The original application retains its QThread worker crew. Operations using
FlatCAM's `Pool` API receive a host-owned thread pool so the embedded application
does not fork a running GUI or try to launch FreeCAD as a Python worker process.
The submitted machining functions remain the original functions.

Original standalone-only process behavior is adapted: no second QApplication,
startup argument parser, single-instance listener, tray owner, standalone updater,
statistics sender, process replacement or process exit is started by the hosted
application. Restart-required settings ask for a normal FreeCAD restart.
Windows standalone file-association registration is also suppressed, and the
standalone portability checkbox is disabled: the workbench uses FreeCAD's data
directory. It does not require PyWin32 solely to locate that directory.

## Verification and limits

See **VALIDATION.md** and the machine-readable results in `tests/` for the exact
tested environment, workflows, source comparison, and remaining limits.

The native FreeCAD test environment is Linux, FreeCAD 1.0.0, CPython 3.13.5 and
PySide2 / Qt 5.15.15. Original widgets and the full application constructor were
also exercised in an isolated PySide6 / Qt 6.10.3 process. That is useful Qt6
compatibility evidence, but it is not a test inside a Qt6 FreeCAD build.

Hardware OpenGL rendering, actual printer output, other operating systems, every
original tool's option combinations and machine-specific CNC behavior require
further validation. Retaining every source module does not, on its own, prove
that every feature has been exercised successfully.

One inherited Beta defect is reproduced and documented: Tcl `new_geometry`
followed by `add_polygon` can append to an uninitialized tool geometry. It also
fails in the pristine source. See VALIDATION.md for the exact sequence and the
successful editor/Tcl workflows tested alongside it.

## Rebuild the compatibility patch

With a git checkout containing the pinned original commit:

```bash
python tools/prepare_upstream.py /path/to/original/flatcam
```

This regenerates the adapted upstream tree, patch and provenance manifest.
Make compatibility changes in the preparation script rather than manually
editing generated upstream files. The host modules remain separate.

Official integration references:

- <https://www.freecad.org/dev/academy/guides/workbenches/>
- <https://www.freecad.org/dev/academy/guides/qt/>

Original FlatCAM's license and notices are retained. The added host adapters
and preparation tools use the same MIT license.
