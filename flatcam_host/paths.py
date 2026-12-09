"""Absolute upstream resources; FreeCAD's working directory is never changed."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / 'flatcam_upstream'


def resource(relative):
    return str(UPSTREAM / relative)
