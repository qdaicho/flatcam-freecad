#!/usr/bin/env python3
"""Explicitly install private dependencies with FreeCAD's matching Python.

Run this using a regular Python executable with the same version/architecture
as FreeCAD. --pip-python can name another Python with pip; modern pip's --python
option then targets this script's interpreter. No system packages are replaced.
"""
import argparse
import ctypes.util
import hashlib
import io
from importlib import metadata
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import urllib.request


SHAPELY_VERSION = "1.8.5.post1"
SHAPELY_SDIST_SHA256 = "ef3be705c3eac282a28058e6c6e5503419b250f482320df2172abcbea642c831"


def install_shapely_source(target):
    """Use unchanged ctypes-based Shapely when no wheel exists (e.g. CPython 3.13).

    Its compiled speedups are optional. A system GEOS C library is required for
    this fallback. Hash verification pins the exact published upstream source.
    """
    if not ctypes.util.find_library("geos_c"):
        raise RuntimeError(
            "No Shapely 1.8 wheel is available for this interpreter and no GEOS C "
            "library was found. Install GEOS for this Python architecture, or use "
            "a compatible FreeCAD/Python distribution; do not substitute Shapely 2.")
    with urllib.request.urlopen(
            "https://pypi.org/pypi/Shapely/%s/json" % SHAPELY_VERSION, timeout=30) as response:
        info = json.load(response)
    record = next(row for row in info["urls"] if row["packagetype"] == "sdist")
    if record["digests"]["sha256"] != SHAPELY_SDIST_SHA256:
        raise RuntimeError("Published Shapely source hash differs from the pinned source.")
    with urllib.request.urlopen(record["url"], timeout=30) as response:
        archive_bytes = response.read()
    if hashlib.sha256(archive_bytes).hexdigest() != SHAPELY_SDIST_SHA256:
        raise RuntimeError("Shapely download failed hash verification.")
    with tarfile.open(fileobj=io.BytesIO(archive_bytes)) as archive:
        for member in archive.getmembers():
            parts = Path(member.name).parts[1:]
            if not member.isfile() or not parts:
                continue
            if ".." in parts:
                raise RuntimeError("Invalid path in Shapely source archive.")
            if parts[0] in ("shapely", "Shapely.egg-info"):
                path = target.joinpath(*parts)
            elif parts == ("LICENSE.txt",):
                path = target / "Shapely-LICENSE.txt"
            else:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.extractfile(member).read())
    license_text = info["info"].get("license", "BSD")
    (target / "Shapely-source-provenance.json").write_text(json.dumps({
        "version": SHAPELY_VERSION, "sha256": SHAPELY_SDIST_SHA256,
        "url": record["url"], "license": license_text,
        "optional_speedups": False}, indent=2) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pip-python", default=sys.executable,
                        help="Python with a modern pip; installs for the running interpreter")
    parser.add_argument("--target", type=Path,
                        default=Path(__file__).resolve().parents[1] / "deps")
    args = parser.parse_args(argv)
    target = args.target.resolve()
    if target.exists() and any(target.iterdir()):
        raise RuntimeError(
            "The dependency target is not empty: %s. Use a fresh empty directory "
            "to avoid mixing binary packages or geometry-library versions." % target)
    target.mkdir(parents=True, exist_ok=True)
    command = [args.pip_python, "-m", "pip", "--python", sys.executable]
    subprocess.run(command + ["--version"], check=True)
    common = ["install", "--disable-pip-version-check", "--no-input",
              "--target", str(target)]
    print("Installing privately for", sys.executable, sys.version.split()[0], flush=True)
    wheel = subprocess.run(command + common + ["--no-deps", "--only-binary=:all:",
                                               "Shapely==" + SHAPELY_VERSION])
    if wheel.returncode:
        install_shapely_source(target)
    # Do not ask pip to rebuild the old Shapely package using its obsolete build
    # dependencies on a new Python. All remaining packages use normal pip rules.
    requirements = Path(__file__).resolve().parents[1] / "requirements-host.txt"
    lines = [line for line in requirements.read_text().splitlines()
             if line.strip() and not line.lstrip().startswith("#")
             and not line.lower().startswith("shapely")]
    # Keep the numerical packages at the host interpreter's versions. A second
    # NumPy/Matplotlib version could conflict with a module FreeCAD loaded first.
    constraints = []
    for package in ("numpy", "matplotlib"):
        try:
            version = metadata.version(package).split("+")[0]
        except metadata.PackageNotFoundError:
            continue
        constraints.append(package + "==" + version)
    with tempfile.TemporaryDirectory(prefix="flatcam-dependencies-") as directory:
        constraint_file = Path(directory) / "host-versions.txt"
        constraint_file.write_text("\n".join(constraints) + "\n")
        subprocess.run(command + common + ["--constraint", str(constraint_file)] + lines,
                       check=True)
    sys.path.insert(0, str(target))
    from shapely.geometry import Point
    import shapely
    Point(0, 0).buffer(1)
    if not shapely.__version__.startswith("1.8."):
        raise RuntimeError("An incompatible Shapely remains in the target. Use a fresh target.")
    print("Dependencies installed in", target)
    print("Restart FreeCAD before activating FlatCAM. No system packages were replaced.")


if __name__ == "__main__":
    main()
