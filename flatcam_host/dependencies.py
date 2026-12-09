"""Validate the original engine's dependencies without installing at startup."""
from importlib import import_module, metadata, util
import os
from pathlib import Path
import re
import sys


class DependencyError(RuntimeError):
    pass


# These are imported by the original application, including its original tools.
# Requiring them preserves those tools instead of silently substituting stubs.
REQUIRED = (
    ("numpy", "numpy"), ("shapely", "Shapely==1.8.5.post1"),
    ("matplotlib", "matplotlib>=3.5"), ("rtree", "rtree"),
    ("lxml", "lxml"), ("rasterio", "rasterio"), ("ezdxf", "ezdxf"),
    ("svg.path", "svg.path"), ("fontTools", "fonttools"),
    ("freetype", "freetype-py"), ("vispy", "vispy"), ("OpenGL", "PyOpenGL"),
    ("ortools.constraint_solver.pywrapcp", "ortools"),
    ("simplejson", "simplejson"), ("reportlab", "reportlab"),
    ("svglib.svglib", "svglib"), ("dill", "dill"),
    ("serial", "pyserial"), ("qrcode", "qrcode"),
    ("tkinter", "Python's tkinter/Tcl runtime"),
)


def _version(module):
    return tuple(int(n) for n in re.findall(r"\d+", module.__version__)[:2])


def configure():
    """Prepare private dependencies and select FreeCAD's existing Qt backend.

    Returns diagnostic versions; raises before importing FlatCAM if its original
    engine would be run with incompatible geometry or Qt semantics. No modules
    are replaced and no package manager is started here.
    """
    loaded = sys.modules.get("shapely")
    if loaded is not None and _version(loaded) != (1, 8):
        raise DependencyError(
            "FlatCAM's original engine requires Shapely 1.8. This FreeCAD process "
            "already loaded Shapely %s. Restart FreeCAD with compatible dependencies; "
            "do not switch geometry-library versions in a running process."
            % loaded.__version__)

    root = Path(__file__).resolve().parents[1]
    private = root / "deps"
    private_versions = {dist.metadata["Name"].lower(): dist.version
                        for dist in metadata.distributions(path=[str(private)])}
    for name in ("numpy", "matplotlib", "shapely"):
        module = sys.modules.get(name)
        expected = private_versions.get(name)
        if module is not None and expected is not None:
            actual = module.__version__
            if actual.split("+")[0] != expected.split("+")[0]:
                raise DependencyError(
                    "%s %s is already loaded, but this workbench's private copy is %s. "
                    "Install matching dependencies and restart FreeCAD; binary library "
                    "versions cannot be switched in a running process."
                    % (name, actual, expected))
    if private.is_dir() and str(private) not in sys.path:
        sys.path.insert(0, str(private))

    missing = []
    for module, requirement in REQUIRED:
        try:
            found = util.find_spec(module)
        except (ImportError, ValueError, AttributeError):
            found = None
        if found is None:
            missing.append(requirement)
    if missing:
        raise DependencyError(
            "Missing original FlatCAM dependencies in FreeCAD's Python: "
            + ", ".join(missing)
            + ". Use tools/install_dependencies.py with the Python interpreter "
              "matching this FreeCAD build. Nothing is installed automatically.")

    shapely = import_module("shapely")
    if _version(shapely) != (1, 8):
        raise DependencyError(
            "Found Shapely %s; the preserved FlatCAM engine needs Shapely 1.8. "
            "Install the pinned dependency into this workbench's deps directory "
            "and restart FreeCAD." % shapely.__version__)
    try:
        from shapely.geometry import Point
        Point(0, 0).buffer(1)  # Check GEOS loading as well as the Python package.
    except Exception as exc:
        raise DependencyError("Shapely 1.8 cannot load/use GEOS: %s" % exc) from exc

    matplotlib = import_module("matplotlib")
    if not (3, 5) <= _version(matplotlib) < (4, 0):
        raise DependencyError("The host QtAgg canvas requires Matplotlib 3.5 or later, below 4.")

    from .qt import BINDING
    backend = BINDING.lower()
    existing = sys.modules.get("matplotlib.backends.qt_compat")
    if existing is not None and existing.QT_API.lower() != backend:
        raise DependencyError(
            "Matplotlib already loaded %s, but FreeCAD uses %s. Restart with "
            "Matplotlib using FreeCAD's binding." % (existing.QT_API, BINDING))
    os.environ["QT_API"] = backend
    # The original Legacy canvas does not instantiate VisPy. Defer initializing
    # its optional OpenGL backend, which additionally requires QtTest/QtOpenGL.
    import vispy
    vispy.config["default_backend"] = backend
    return {"python": sys.version.split()[0], "qt_binding": BINDING,
            "shapely": shapely.__version__, "matplotlib": matplotlib.__version__,
            "vispy": vispy.__version__,
            "private_directory": str(private)}
