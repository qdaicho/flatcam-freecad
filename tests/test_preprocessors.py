"""Original custom-preprocessor output and import-scoping regression checks."""
import builtins
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

from flatcam_host.preprocessors import load
from flatcam_upstream import appPreProcessor
from flatcam_upstream.preprocessors.default import default as Reference


ROOT = Path(__file__).resolve().parents[1]


class Parameters(dict):
    __getattr__ = dict.__getitem__


def parameters():
    return Parameters(
        units="MM", xy_toolchange=(5, 6), xy_end=(0, 0), coords_decimals=4,
        decimals=4, fr_decimals=2, toolchange=True, startz=4, z_end=2,
        options=dict(xmin=0, xmax=20, ymin=0, ymax=20, type="Geometry",
                     tool_dia=.4, Tools_in_use=[(1, .4, 2)]),
        steps_per_circle=64, spindlespeed=12000, pp_geometry_name="default",
        pp_excellon_name="default", z_cut=-.1, z_feedrate=120, feedrate=200,
        feedrate_rapid=500, multidepth=True, z_depthpercut=.05, z_move=2,
        z_toolchange=4, f_plunge=False, tool=1, toolC=.4, x=10.2, y=20.3,
        spindledir="CW", dwelltime=.5, use_ui=True,
        exc_tools={1: dict(tooldia=.4, data=dict(
            tools_drill_feedrate_z=120, tools_drill_feedrate_rapid=500,
            tools_drill_cutz=-1, tools_drill_depthperpass=.5,
            tools_drill_travelz=2))},
        exc_cnc_tools={1: dict(tool=1, data=dict(tools_drill_offset=0))})


class OriginalPreprocessorTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="flatcam-preprocessors-")
        self.path = Path(self.directory.name) / "custom.py"
        self.registered = appPreProcessor.preprocessors.copy()
        self.modules = set(sys.modules)

    def tearDown(self):
        appPreProcessor.preprocessors.clear()
        appPreProcessor.preprocessors.update(self.registered)
        for name in set(sys.modules) - self.modules:
            if name.startswith("flatcam_host._preprocessor_"):
                sys.modules.pop(name)
        self.directory.cleanup()

    def test_pristine_default_generates_same_commands(self):
        # Recover the one changed import; the manifest verifies these are the
        # exact original bytes, avoiding a second bundled copy of upstream code.
        source = (ROOT / "flatcam_upstream/preprocessors/default.py").read_bytes()
        source = source.replace(b"from flatcam_upstream.appPreProcessor import *",
                                b"from appPreProcessor import *")
        manifest = json.loads((ROOT / "provenance.json").read_text())
        expected = next(row["upstream_sha256"] for row in manifest["files"]
                        if row["path"] == "preprocessors/default.py")
        self.assertEqual(hashlib.sha256(source).hexdigest(), expected)
        self.path.write_bytes(source)
        custom = load(self.path).default()
        self.assertEqual(self.path.read_bytes(), source)
        self.assertIs(type(appPreProcessor.preprocessors["default"]), type(custom))
        reference = Reference()
        cases = [parameters(), parameters(), parameters()]
        cases[1].update(units="IN", xy_toolchange=None, xy_end=None,
                        toolchange=False, startz=None, spindlespeed=None,
                        spindledir="CCW", multidepth=False)
        cases[2].options["type"] = "Excellon"
        for case in cases:
            for name in vars(Reference):
                if name.endswith("_code"):
                    with self.subTest(units=case.units, kind=case.options["type"], method=name):
                        self.assertEqual(getattr(reference, name)(case),
                                         getattr(custom, name)(case))

    def test_imports_remain_scoped_including_runtime_imports(self):
        self.path.write_text(
            "import json\nimport appPreProcessor as direct\n"
            "from appPreProcessor import PreProc\n"
            "import preprocessors.default as nested\n"
            "def later():\n"
            "    from appPreProcessor import PreProc as late\n"
            "    return late, direct, nested, json.loads('123')\n")
        original_import = builtins.__import__
        original_path = list(sys.path)
        original_aliases = {name: sys.modules.get(name)
                            for name in ("appPreProcessor", "preprocessors")}
        module = load(self.path)
        late, direct, nested, number = module.later()
        self.assertIs(late, appPreProcessor.PreProc)
        self.assertIs(direct, appPreProcessor)
        self.assertIs(nested.default, Reference)
        self.assertEqual(number, 123)
        self.assertIs(builtins.__import__, original_import)
        self.assertEqual(sys.path, original_path)
        self.assertEqual({name: sys.modules.get(name) for name in original_aliases},
                         original_aliases)

    def test_failed_reload_preserves_previous_private_module(self):
        self.path.write_text("value = 7\n")
        previous = load(self.path)
        self.path.write_text("raise RuntimeError('invalid custom preprocessor')\n")
        with self.assertRaisesRegex(RuntimeError, "invalid custom preprocessor"):
            load(self.path)
        self.assertIs(sys.modules[previous.__name__], previous)


if __name__ == "__main__":
    unittest.main()
