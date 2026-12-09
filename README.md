# FlatCAM for FreeCAD

**Upstream credit.** FlatCAM was created by **Juan Pablo Caram** and developed with contributions from the FlatCAM community. This FreeCAD workbench builds on their original project. [Original FlatCAM repository on Bitbucket](https://bitbucket.org/jpcgt/flatcam)

**Turn Gerber and Excellon files into PCB milling and drilling jobs inside FreeCAD.**

This workbench runs **FlatCAM 8.994 Beta** in a FreeCAD document tab, with FlatCAM’s original tools, editors, Tcl console, preprocessors, and project format. The workbench integrates `.FlatPrj` with FreeCAD’s main **Open**, **Save**, and **Save As** commands.

[Install](#install-with-freecad-addon-manager) · [Try the sample](#try-the-sample) · [Fix missing dependencies](#fix-missing-dependencies-after-installing) · [Compatibility](VALIDATION.md) · [Report an issue](https://github.com/qdaicho/flatcam-freecad/issues)

![FlatCAM CNC Job preview running inside FreeCAD](examples/FlatCAM_Original_CNC_In_FreeCAD.png)

## Install with FreeCAD Addon Manager

1. In FreeCAD, open **Edit → Preferences → Addon Manager → Custom repositories** and add the following:

   | Field | Value |
   | --- | --- |
   | Repository URL | `https://github.com/qdaicho/flatcam-freecad` |
   | Branch | `main` |

2. Open **Tools → Addon Manager**, find **FlatCAM Original**, and click **Install**. Refresh the list if you already had Addon Manager open.
3. Locate the installed workbench directory, then close FreeCAD. Its path is shown under the user `Mod` directory, which you can locate from **View → Panels → Python console**:

   ```python
   import os, FreeCAD
   print(os.path.join(FreeCAD.getUserAppDataDir(), "Mod"))
   ```

4. From the installed folder containing `InitGui.py`, use a Python interpreter matching FreeCAD’s Python version and architecture to install the private runtime dependencies:

   ```bash
   /path/to/matching/python tools/install_dependencies.py
   ```

   For an extracted Linux AppImage that includes a Python launcher, run `/path/to/AppDir/AppRun python tools/install_dependencies.py`. See the [dependency guide](DEPENDENCIES.md) for Tcl/Tk and GEOS details. The helper installs into the workbench’s `deps` folder and uses FreeCAD’s existing Qt binding. Skip this step if all compatible dependencies are already available to FreeCAD.
5. Restart FreeCAD and choose **FlatCAM Original** from the workbench selector.

<details>
<summary>Manual installation with Git</summary>

From your FreeCAD user `Mod` directory, run:

```bash
git clone --branch main https://github.com/qdaicho/flatcam-freecad FlatCAMOriginal
cd FlatCAMOriginal
/path/to/matching/python tools/install_dependencies.py
```

Restart FreeCAD and select **FlatCAM Original**. To update a manual Git installation, close FreeCAD and run `git pull --ff-only` from that folder.

</details>

## Fix missing dependencies after installing

If selecting **FlatCAM Original** opens a **Workbench failure** dialog that says **Missing original FlatCAM dependencies**, Addon Manager has installed the workbench files. Run the bundled installer once to add the Python packages it needs.

1. Dismiss the dialog. In FreeCAD, open **View → Panels → Python console** and run:

   ```python
   import os, sys, FreeCAD
   print(os.path.join(FreeCAD.getUserAppDataDir(), "Mod"))
   print(sys.version)
   ```

2. In the printed `Mod` directory, find the folder containing the workbench’s `InitGui.py` and `tools/install_dependencies.py`. Addon Manager usually names it `flatcam-freecad`. If you use FreeCAD 26.3, check in Addon Manager that you have **FlatCAM Original 0.2.1 or newer** so the helper can use the NumPy version bundled with that build.
3. Close FreeCAD and open a terminal in the workbench folder. For an extracted FreeCAD 26.3 AppImage on Linux, run:

   ```bash
   cd "/path/from/FreeCAD/Mod/flatcam-freecad"
   "/path/to/FreeCAD/AppDir/AppRun" python tools/install_dependencies.py
   ```

   Replace both example paths with yours. For other distributions, run `tools/install_dependencies.py` with a Python executable that matches FreeCAD’s Python major/minor version, OS, and architecture. The helper writes packages to a private `deps` folder alongside `InitGui.py`. It uses FreeCAD’s existing Qt binding. [Dependency guide for Windows, macOS, and other Linux setups](DEPENDENCIES.md).
4. Wait for **Dependencies installed in …**. Restart FreeCAD, select **FlatCAM Original**, and open the [sample project](examples/Original_Workflow_Example.FlatPrj) to confirm it loads.

If a previous attempt stopped partway and the installer reports that its target is nonempty, close FreeCAD, rename the workbench’s `deps` folder to `deps-backup`, and rerun the same command. If the installer reports a NumPy conflict on FreeCAD 26.3, confirm the workbench is at least 0.2.1 and use that FreeCAD installation’s bundled Python. For errors mentioning Tcl/Tk or GEOS, see the [dependency guide](DEPENDENCIES.md).

## Try the sample

Open [the example project](examples/Original_Workflow_Example.FlatPrj) with **File → Open** in FreeCAD. It contains a Gerber layer, an Excellon drill file, isolation geometry, and milling and drilling jobs. Select a CNC Job in FlatCAM’s **Project** panel to inspect the toolpaths.

To start from your own files:

1. Switch to **FlatCAM Original** and use FlatCAM’s **File** menu to open Gerber and Excellon files.
2. Select the Gerber layer and run **Isolation Tool** to create geometry.
3. Select the geometry, set the tool and machining parameters, then generate and preview a CNC Job. Use the drilling tool for the Excellon file.
4. Export G-code with the preprocessor for your controller and save your workspace as a `.FlatPrj` project.

## Project files and settings

FreeCAD’s main **Save** and **Save As** follow the active document tab. In the FlatCAM tab they save a `.FlatPrj`. In a CAD tab they save a FreeCAD document. Switching workbenches retains the FlatCAM session. To reopen its view, choose **FlatCAM → Open FlatCAM**.

Hosted settings and custom preprocessors live under `FreeCAD.getUserAppDataDir()/FlatCAMOriginal`. For optional Ubuntu double-click support, follow the [desktop file association guide](FILE_ASSOCIATION.md).

## Compatibility and source

- On Linux x86-64 with FreeCAD 26.3.0, Addon Manager installed the workbench from GitHub, the dependency helper installed against Python 3.13 and NumPy 2.5.3, and FreeCAD opened the bundled project with all five objects.
- See the [validation report](VALIDATION.md) for the original FreeCAD 1.0 / Qt 5 PCB workflow tests and the inherited Tcl polygon issue.
- The default is the original Legacy 2D Matplotlib canvas. The optional 3D canvas requires a working Qt/OpenGL environment. If you see a startup error mentioning `on_toggle_grid_lines`, update to **0.2.2** or newer. It switches to Legacy 2D when the saved 3D canvas fails to initialize.
- The [original FlatCAM source](https://bitbucket.org/jpcgt/flatcam) is pinned at `ebf5cb9e3094362c4b0774a54cf119559c02211d`. The [compatibility patch](UPSTREAM_CHANGES.patch), [source hashes](provenance.json), and [host integration](flatcam_host/) document how it runs inside FreeCAD.
- Distributed under the [MIT license](LICENSE), with the upstream notices retained.

### Rebuild the compatibility patch

From a clone of this workbench, point the preparation script at a FlatCAM Git checkout containing the pinned commit:

```bash
python tools/prepare_upstream.py /path/to/original/flatcam
```

The script regenerates the adapted source, the compatibility patch, and the provenance manifest.

## Double-sided boards

Use **Tools → 2-Sided Tool** or **Alt+D**. Choose the mirror axis, then a **Point** or **Box** reference. Mirror the layer and any drill or Geometry objects that will be used after the flip. In **Alignment Holes**, enter the seed holes from one side of the axis and the actual drill diameter. **Create Alignment Drill** creates the original Excellon object with the mirrored partners. Box mode uses the selected reference object's category for both operations.

The optional Python helper `flatcam_host.alignment.suggest_alignment_seed` proposes a seed and Point reference from rectangular blank and board bounds, an axis, and drill diameter. Supply clamp envelopes as keepouts. Enter the returned seed in the original tool. The helper does not add or modify project objects.

See the [MC inverter manufacturing example](examples/mc-inverter/README.md) for before-and-after screenshots, a spoilboard flip with ordinary drill-bit shanks, and the verified machining sequence.
