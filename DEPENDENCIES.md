# Dependencies for the preserved FlatCAM application

The workbench runs the bundled original FlatCAM engine and its original Qt UI.
It uses **FreeCAD's existing PySide binding**. Do not install the original
`flatcam_upstream/requirements.txt` unchanged: that file also requests PyQt5,
which would introduce another Qt binding into FreeCAD.

`flatcam_host/dependencies.py` checks dependencies before importing the original
application. Activation never runs pip or changes installed packages. Private
packages, when used, belong in the installed workbench’s `deps` directory.

## Match FreeCAD's Python

In FreeCAD's Python console, inspect the actual interpreter and Qt versions:

```python
import sys, struct
from PySide import QtCore
print(sys.version)
print(struct.calcsize("P") * 8, "bit", sys.platform)
print(QtCore.qVersion(), QtCore.QObject.__module__)
```

Use a regular Python executable with the **same Python major/minor version,
architecture, and operating system**. FreeCAD's `sys.executable` can name the
FreeCAD application; it is not necessarily a command-line Python interpreter.
If your FreeCAD distribution supplies a Python executable, use that executable.
Otherwise, select a matching interpreter whose numerical packages also match
the FreeCAD environment. Do not run an arbitrary system Python and assume it
matches an AppImage, application bundle, or Windows installation.

Run the helper from the installed workbench directory with FreeCAD closed. Examples with deliberately explicit interpreter paths:

```bash
# Linux: /usr/bin/python3 was the matching interpreter in the tested environment.
/usr/bin/python3 tools/install_dependencies.py --pip-python python3

# Linux: extracted FreeCAD 26.3 AppImage with its bundled Python.
/path/to/AppDir/AppRun python tools/install_dependencies.py

# macOS: substitute the matching interpreter for your FreeCAD distribution.
/path/to/matching/python3 tools/install_dependencies.py
```

```powershell
# Windows PowerShell: substitute the matching interpreter's actual path.
& "C:\path\to\matching\python.exe" tools\install_dependencies.py
```

`--pip-python` optionally names another Python that has a recent pip. Pip's
`--python` option still installs for the interpreter running the helper. This
is useful when FreeCAD's matching Python has no pip of its own. Without this
option, the helper uses the running interpreter for both purposes.

The helper requires an empty destination, installs only into `deps`, and uses
`requirements-host.txt`. `--target /another/empty/directory` is available for
testing; the workbench automatically discovers only its own `deps` directory.
Existing NumPy and Matplotlib versions in the matching interpreter constrain
the install. If those versions cannot satisfy the requirements, pip reports
the conflict instead of silently replacing the host versions. Use a fresh
empty target after a failed partial installation.

## Keep the original geometry semantics

**Shapely is pinned to 1.8.5.post1.** The original code depends on behaviors
such as iterating multipart geometries. A wholesale update to Shapely 2 would
require changes throughout the original engine, which this workbench avoids.

The helper first requests a compatible Shapely wheel. Where none exists, as
with the tested CPython 3.13 environment, it copies the unchanged Python
package from the pinned upstream source archive. Shapely 1.8's own ctypes
implementation works without its optional compiled speedups. This fallback
requires a native GEOS C library for the same architecture and preserves the
upstream package metadata and license. It does not install or replace GEOS.

Source: <https://pypi.org/project/Shapely/1.8.5.post1/>

Pinned source SHA-256:

```text
ef3be705c3eac282a28058e6c6e5503419b250f482320df2172abcbea642c831
```

The download's published digest and actual bytes are both checked. A FreeCAD
process that already loaded another Shapely version must be restarted with
compatible dependencies. The adapter never overwrites `sys.modules` to swap
geometry libraries. It also rejects a private NumPy or Matplotlib version
that differs from an already loaded version.

## Native Qt components

FlatCAM's original Legacy Matplotlib canvas uses the QtAgg backend and
FreeCAD's PySide binding. Its controls and computation remain the original
application code.

The original VisPy/OpenGL canvas source is retained. VisPy is pinned to 0.17.0.
That version already contains FlatCAM's exact crossed-line marker shader and
its `++` alias, so registration through the removed `_marker_dict` is skipped
when that legacy dictionary is absent. The original shader, Grid, InfiniteLine,
and axis ticker algorithms are retained.

Exercising this canvas additionally requires the matching PySide QtTest and
OpenGL components and a working OpenGL context. The native Linux FreeCAD
distribution lacks `PySide2.QtTest`, so the OpenGL canvas was not validated in
that host. A separate PySide6 6.10.3 process successfully constructed and closed
the original VisPyCanvas and checked its marker data, tick calculations,
InfiniteLine buffer preparation, and Grid layout patches. Offscreen Qt cannot
provide a working OpenGL framebuffer here, so GPU rendering remains unverified.

Original print actions also need the matching PySide QtPrintSupport component.
Install such components through the same distribution that supplied FreeCAD's
PySide; installing another PySide or PyQt runtime into `deps` is not a substitute.

The original Tcl console requires the interpreter's `tkinter`/Tcl component,
which is supplied by Python or the OS distribution rather than pip.

## OR-Tools callback compatibility

[OR-Tools' routing contract](https://developers.google.com/optimization/routing/tsp)
requires integer distance-callback results. The original callback's Euclidean
matrix remains unchanged; its return value is converted with `int(...)`, as
in the earlier callback still recorded in the original source. This preserves
the original unscaled integer-cost semantics, including truncation of subunit
distances to zero. It does not change coordinates or add a new distance scale.
Actual original basic and metaheuristic routines were checked with OR-Tools
9.15.6755 on two-point and 64-point inputs, including fractional distances and
a nonzero starting index. Every input point appeared exactly once in the route.

## Observed native verification

The dependency-level checks used real native modules, without replacing the
engine or Qt with test stubs:

| Component | Observed version / result |
| --- | --- |
| FreeCAD | 1.0.0, native GUI main window instantiated offscreen |
| Python | CPython 3.13.5, Linux x86-64 |
| Qt | PySide2, Qt 5.15.15 |
| NumPy | 2.2.4 |
| Matplotlib | 3.10.1; QtAgg canvas was a native PySide2 QWidget and rendered a plot |
| Shapely | 1.8.5.post1, unchanged source with ctypes fallback |
| GEOS | 3.13.1-CAPI-1.19.2; buffer, union, and original multipart iteration passed |
| Source installation | Real download, exact hash, package metadata, and license verified |
| Complete private install | Helper completed in a fresh target; constrained numerical versions matched the host |
| Native extension operations | Rtree index query, Rasterio in-memory image round trip, and OR-Tools route solution passed |
| Conflict handling | Already loaded Shapely 2 and conflicting NumPy versions rejected before path/module changes |
| Original VisPy canvas APIs | VisPy 0.17.0 + isolated PySide6 6.10.3: native widget construction/close, original marker/ticker/Grid/InfiniteLine preparation passed; no framebuffer render |
| Original CNCjob routing | Basic and metaheuristic routines passed with 2 and 64 points on OR-Tools 9.15.6755 after integer callback conversion |

These checks establish the tested dependency and GUI foundation. They do not
establish complete functional parity, cross-platform compatibility, or
validation of CNC output for a particular machine.
