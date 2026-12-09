# Implementation and validation

## Result

The complete original FlatCAM 8.994 Beta application runs as a registered
FreeCAD workbench. Native tests exercised the original Gerber → isolation
geometry → CNC Job → export workflow, original Excellon drilling generation,
the original project serializer, workbench switching, representative editor
operations and Tcl commands. This is an implemented source package with
executed tests, not an interface mockup.

The baseline is the supplied repository's commit
`ebf5cb9e3094362c4b0774a54cf119559c02211d`. Its version identifies itself as
8.994 Beta, with the original version date 2020/11/7. The supplied archive also
contains an older 8.5 checkout; that is a different baseline and is not the
target of this build.

The implementation follows FreeCAD's documented lazy workbench lifecycle and
uses the PySide binding selected by FreeCAD:

- <https://www.freecad.org/dev/academy/guides/workbenches/>
- <https://www.freecad.org/dev/academy/guides/qt/>

## What was retained

The workbench instantiates the original `App` and `MainGUI`. Original object
selection still builds each object's original properties panel. The original
buttons remain connected to the original tool and editor methods. FlatCAM
continues to own Gerber, Excellon, Geometry, CNC Job, Script and Document
objects, its project notebook, settings forms, tool database, Tcl console,
preprocessors and serialization.

FreeCAD owns the containing window and application lifetime. The original
FlatCAM workspace occupies a document tab. Native Model/Tasks panels are hidden
while that workspace is active, then restored to their previous visible or
hidden states. Closing the FlatCAM view retains the session; closing FreeCAD
checks unsaved changes and offers the original project save operation.

The host Python modules and two FreeCAD entry points total **991 physical
lines, including comments and blank lines**. Source preparation, dependency
installation, documentation and tests are separate. The complete original
application is bundled rather than reimplemented through a second set of
panels or machining operations.

## Source fidelity audit

`tests/audit_source_fidelity.py` reads the pristine git archive independently
of the preparation script. It checks file inventory, hashes, classes,
functions and abstract syntax trees. Its normalization permits enumerated
import, translation, settings, numeric-alias and Qt API compatibility edits.
It does not generally ignore geometric calculations or routing expressions.

| Measure | Observed result |
| --- | --- |
| Original files retained | 1,073; none missing |
| Original Python modules retained | 292 |
| Original classes retained | 468; none removed |
| Original functions and methods retained | 3,794; none removed |
| Non-Python files | All 781 byte-identical |
| Functions with identical raw syntax trees | 3,590 |
| Functions identical after narrow compatibility normalization | 3,776 |
| Remaining changed functions | 18, each explicitly catalogued |
| Unlisted changes | None |

| Source group | Functions retained | Identical after compatibility normalization |
| --- | ---: | ---: |
| CAM library | 135 | 134 |
| Parsers | 134 | 134 |
| Tools | 842 | 842 |
| Objects | 363 | 363 |
| Editors | 554 | 552 |
| Preprocessors | 315 | 315 |

All 315 preprocessor functions also have identical raw syntax trees. Across
the six groups above, 2,340 of 2,343 functions match after normalization. The
three remaining changes are deliberately visible in the audit:

1. **OR-Tools callback return type.** The original Euclidean distance matrix
   remains unchanged. Its callback explicitly returns `int(distance)` to meet
   the current routing API's integer requirement, matching the earlier integer
   conversion shown in the original source. No new scaling factor, routing
   algorithm or rounding policy is added. The API contract is documented at
   <https://developers.google.com/optimization/routing/tsp>.
2. **Geometry editor tree ownership.** Refreshing the original tree uses
   `takeChildren()` so PySide retains ownership of its invisible root. The old
   remove-child iteration includes that root and can invalidate its C++ object.
3. **Gerber selection tool initialization.** QObject and drawing-tool bases
   are initialized explicitly in the order required by PySide. The class-base
   adjustment is also recorded separately.

Other catalogued changes handle application startup and exit, resource lookup,
translation scope, graphics-library APIs, process pools, and discovery of
preprocessors and Tcl commands. There is no missing-feature whitelist or
replacement CAM engine.

Standalone operating-system setup is scoped to the host: the workbench does
not register a standalone FlatCAM executable as a Windows file handler, and
the original portability checkbox is disabled because FreeCAD owns the data
directory. The standalone Windows shell-folder lookup is loaded only on the
standalone path, so hosted startup does not need PyWin32 for that lookup.
Original manufacturing-file import and `.FlatConfig` / `.FlatDB` controls
remain available.

The full textual diff is `UPSTREAM_CHANGES.patch`. `provenance.json` records the
upstream and adapted SHA-256 for every original file. Source preservation is
evidence about the implementation; it does not prove identical results for
every dependency version, input file or option combination.

## Native end-to-end workflow

`tests/native_workflow.py` completed **33 checks**, with no captured unexpected
Python or worker exceptions. It used original upstream Gerber and Excellon
fixtures and the actual original UI controls.

The executed sequence was:

1. Register and activate **FlatCAM Original** in FreeCAD.
2. Verify that it uses the same QApplication and Qt binding, without changing
   the working directory or the host's built-in translation function.
3. Import `simple1.gbr` through the original file handler and wait for original
   background plotting to finish.
4. Select the Gerber object and open Isolation Tool through its original button.
5. Click the original Generate Isolation control and select its Geometry object.
6. Change the original tool-type selector, enter **Cut Z = −0.1 mm** and
   **XY feed rate = 135 mm/min**, then generate the CNC Job through the original
   button.
7. Export with the original preprocessor and verify `G21`, `Z-0.1000`, and
   `F135.00`. Verify that the original CNC preview contains parsed toolpaths.
8. Import `case1.drl`, open the original drilling tool, select a drill and set
   **Cut Z = −1.6 mm**. Generate the CNC Job and verify that its exported code
   contains `Z-1.6000`.
9. Save the original compressed `.FlatPrj`, clear the collection, reopen it,
   and verify all five objects and their names. The per-tool milling G-code
   survives this round trip byte for byte.
10. Switch to another real registered FreeCAD workbench and return. The same
    FlatCAM application and restored objects remain available.

The generated sample project contains a Gerber, an Excellon, an isolation
Geometry object, a milling CNC Job and a drilling CNC Job. The exported examples
contain 337 and 111 lines respectively. They demonstrate software output and
are not a machine-specific commissioning test.

This workflow passed both through FreeCAD's native Python GUI integration and
through the **actual `/usr/bin/freecad` executable**, with the latter exiting
successfully after a macro invoked the same workflow. An additional asynchronous
native macro independently verified activation, Gerber import, background
plotting, zoom-fit and shutdown using FreeCAD's own event loop.

Screenshots in `examples/` are captures of the running native application.
They are not generated illustrations.

## Version 0.2.0: native project-file integration

This update adds FreeCAD's main Open, Save and Save As integration and explicit
Ubuntu desktop association setup. A byte comparison against the delivered
0.1.0 archive found **zero changes to the 1,073 bundled upstream files**.
The source-fidelity audit was rerun and passed with the same results above.
The complete host layer grew from 635 to 991 physical lines; the desktop
installer and tests are separate from that count.

`Init.py` registers `.FlatPrj` with FreeCAD's native importer registry. The
handler activates FlatCAM Original and calls the original decoder and loader.
It creates no FreeCAD document and leaves existing CAD objects unchanged.
The actual FreeCAD File → Open dialog was exercised; the test does not
substitute a direct call to the loader for the native dispatcher.

The host Save and Save As presentations are scoped to the **actual active MDI
tab**, not merely to the selected workbench or `FreeCAD.ActiveDocument`.
This matters when a CAD document remains open behind FlatCAM. Local Qt actions
occupy the existing File menu and toolbar positions while FlatCAM is active.
The native commands keep their original C++ callbacks. Their visibility and
shortcuts are restored when a CAD tab becomes active or the workbench closes.
Original Ctrl+S handling inside FlatCAM's editors, Preferences and tool database
is preserved.

Save As calls the original FlatCAM dialog and serializer. A narrow Qt adapter
maps the PyQt keywords `directory` and `initialFilter` to PySide's `dir` and
`selectedFilter`, forwarding to the native static dialog helpers. The shared
Qt class is unchanged; no new file-dialog UI or project format is introduced.
Cancel and failed-save paths retain the previous filename, title and dirty flag.

Before replacing a loaded project, the handler validates the input with the
original decoder, checks active operations/editors, and obtains Save, Discard
or Cancel where necessary. It takes a temporary backup through the original
serializer and checks that the original loader restored every expected object.
Loading stages objects without plotting; plotting follows successful loading.
A late failure restores the previous original-format backup and metadata.
Temporary recovery paths do not appear in Recent Projects. If recovery itself
fails, the backup is retained and its location is reported.

| New or repeated check | Observed result |
| --- | --- |
| Native project/file integration | All nine tests passed, including actual main File → Open, compressed/plain formats, Cancel, invalid inputs, late-load recovery and actual host Save/Save As |
| Native Save action routing | All four tests passed; real native CAD Save As wrote `.FCStd`, and native Save persisted a changed property |
| Mixed CAD/FlatCAM session | With an unsaved CAD document still open, Ctrl+S on the FlatCAM tab invoked only FlatCAM; saved CAD bytes remained identical |
| Cold start through actual FreeCAD executable | Automatic Mod discovery, project filename containing spaces, automatic FlatCAM activation and all five sample objects restored; zero dummy CAD documents; exit code 0 |
| Ubuntu association helper | All five tests passed using real desktop/MIME utilities and GIO in temporary XDG directories |
| Original file-dialog calls | Focused real Open One, Open Many and Save dialog checks passed with PySide2/Qt5 and isolated PySide6/Qt6 |
| Existing lifecycle regression | All five tests passed again after integration |
| Original source audit | Passed again; no additional original-source changes |

The Ubuntu helper registers a per-user MIME type and desktop entry, records
the prior association, and supports uninstall. Tests checked exact launch
arguments for executable/project paths with spaces and special characters,
reinstallation, previous-default restoration, preservation of later user
choices, and restoration of an earlier MIME registration. No real desktop
defaults were changed by these tests. Desktop association setup remains an
explicit one-time command for the user's chosen FreeCAD executable.

The cold-start test installed a complete temporary workbench with its private
`deps` directory before launching the real executable. This matches the
documented deployment: the tested embedded FreeCAD interpreter did not use
an external `PYTHONPATH` as a substitute for that dependency installation.

Native verification remains Linux FreeCAD 1.0 / PySide2. The isolated Qt6
dialog checks do not establish compatibility with a complete Qt6 FreeCAD
build. One FlatCAM project is active at a time. FreeCAD's Save All remains its
native CAD-document command; this integration covers Open, Save and Save As.

Evidence is recorded in `tests/project_io_validation.json`,
`tests/file_actions_validation.json`, `tests/native_file_startup_validation.json`
and `tests/file_integration_validation.json`, alongside the updated Qt and
lifecycle reports. Relevant official interfaces:

- <https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Code_snippets.md>
- <https://doc.qt.io/qt-6/qaction.html>
- <https://specifications.freedesktop.org/desktop-entry/1.4/exec-variables.html>
- <https://specifications.freedesktop.org/mime-apps/latest-single/>

## Other executed checks

| Area | Result and scope |
| --- | --- |
| Native Qt5 compatibility | 10 tests passed; printing test skipped because that distribution lacks QtPrintSupport |
| Isolated Qt6 compatibility | All 11 tests passed, including original print-preview rendering |
| Original UI coverage | All six object panels and all eight preference pages constructed |
| Complete Qt6 App startup | Original canvas, tools, four editors, Tcl shell and worker crew initialized and shut down |
| Host lifecycle | Five tests passed: failure cleanup/retry, Save/Cancel, retained session, shortcut scope and deferred native-panel restoration |
| Geometry editor | Original circle tool added a shape; Cancel preserved source WKB; a second edit saved through the original Yes dialog |
| Gerber editor | Three apertures loaded; Cancel preserved source bounds |
| Excellon editor | 103 drill shapes loaded; Cancel preserved exact source drill coordinates |
| Tcl | Original `new_geometry`, `open_svg`, and `scale` executed; transformed bounds matched expectations |
| Custom preprocessors | Three tests passed; pristine original source remained unchanged and 45 command outputs matched exactly |
| Routing | Both original optimization routines passed with fractional, subunit and 64-point inputs; nonzero starting index also checked |
| Dependencies | Complete private installation succeeded; native Shapely/GEOS, Rtree, Rasterio, OR-Tools and QtAgg operations passed |

The custom preprocessor check also verifies that runtime imports work without
adding bare FlatCAM module aliases to FreeCAD or changing Python's global
import function. A failed module reload preserves the prior private module.

## Tested environment

| Component | Version / configuration |
| --- | --- |
| OS | Linux x86-64 |
| FreeCAD | 1.0.0 |
| Python | CPython 3.13.5 |
| Native Qt binding | PySide2, Qt 5.15.15 |
| Additional isolated Qt binding | PySide6, Qt 6.10.3 |
| NumPy | 2.2.4 |
| Matplotlib | 3.10.1 |
| Shapely | 1.8.5.post1, unchanged ctypes implementation |
| GEOS | 3.13.1 |
| OR-Tools | 9.15.6755 |
| VisPy | 0.17.0 |
| Primary canvas | Original Legacy / 2D Matplotlib canvas |

The test environment is headless. FreeCAD's native notification popup can hang
with Qt's offscreen plugin, so isolated test preferences disable that popup
before loading FreeCADGui. This setting is not changed by the shipping
workbench. Tests use temporary settings and sample projects.

## Known inherited defect and validation limits

The original Beta sequence below fails:

```tcl
new_geometry example
add_polygon example 0 0 10 0 10 5 0 5
```

The original `Geometry.add_polygon()` appends to a tool geometry initialized as
`None`. The same exception was reproduced with the method taken directly from
the pristine commit. This package leaves that CAM implementation unchanged.
The editor report labels the result `passed_with_known_upstream_failure`, and
its fifth test records the defect rather than hiding it.

The original VisPy canvas is retained and selectable. With isolated Qt6, its
widget construction, cross marker, axis tick calculations, grid clipping and
line-buffer preparation passed. **Actual OpenGL framebuffer rendering was not
verified** in this environment. Its default 2D canvas is fully exercised in
the workflows above.

Actual printer output, Windows/macOS builds, a complete Qt6 FreeCAD build,
every tool and editor operation, every Tcl command and every preprocessor's
machine behavior have not been exhaustively tested. The successful Qt6 checks
ran in an isolated process, not inside a Qt6 FreeCAD build. A different FreeCAD
distribution needs matching dependencies as described in `DEPENDENCIES.md`.

FlatCAM projects remain `.FlatPrj` files. A FreeCAD `.FCStd` save does not
serialize this FlatCAM session. No automatic conversion into FreeCAD document
objects has been added, preserving the original application model and keeping
the host layer small.

## Reproduce and inspect

Use the Python and native library paths matching your FreeCAD installation.
The workbench dependencies must be installed before running these tests.

```bash
python tests/audit_source_fidelity.py /path/to/original/flatcam
python tests/test_qt.py
python tests/test_lifecycle.py
python tests/test_editors.py
python tests/test_preprocessors.py
python tests/test_routing.py
python tests/native_workflow.py --output /path/to/test-output
python tests/test_project_io.py
python tests/test_file_actions.py
python tests/test_file_association.py
python tests/test_native_file_startup.py --freecad /path/to/FreeCAD --dependencies /path/to/private/deps --output /path/to/test-output
```

The actual native Linux tests used `/usr/bin/python3`, FreeCAD's native library
directory and its PySide shim on PYTHONPATH. The specific test evidence is
recorded in `tests/source_fidelity.json`, `tests/qt_validation.json`,
`tests/lifecycle_validation.json`, `tests/editor_validation.json`, and
`tests/native_workflow_validation.json`. Supplementary dependency checks are
described in `DEPENDENCIES.md`.
