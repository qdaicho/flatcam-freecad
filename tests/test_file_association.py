"""Desktop association tests use only temporary XDG directories and fake apps."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch


HELPER = Path(__file__).resolve().parents[1] / "tools/install_file_association.py"
SPEC = importlib.util.spec_from_file_location("file_association", HELPER)
association = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(association)
MIME, ID = association.MIME, association.DESKTOP_ID
TOOLS = ("update-mime-database", "update-desktop-database", "desktop-file-validate", "gio", "xdg-mime")


@unittest.skipUnless(all(shutil.which(tool) for tool in TOOLS), "freedesktop validation utilities required")
class FileAssociationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="flatcam-association-")
        self.root = Path(self.directory.name)
        variables = dict(XDG_DATA_HOME="data", XDG_CONFIG_HOME="config", XDG_STATE_HOME="state",
                         XDG_DATA_DIRS="system-data", XDG_CONFIG_DIRS="system-config")
        environment = {name: str(self.root / folder) for name, folder in variables.items()}
        for value in environment.values():
            Path(value).mkdir()
        environment.update(XDG_CURRENT_DESKTOP="GNOME", LC_ALL="C")
        self.environment = patch.dict(os.environ, environment)
        self.environment.start()
        self.addCleanup(self.directory.cleanup)
        self.addCleanup(self.environment.stop)
        self.data, self.config, self.state = association.locations()
        self.executable = self.root / "FreeCAD AppImage"
        self.executable.write_text("#!/bin/sh\nexit 0\n")
        self.executable.chmod(0o755)

    def run_command(self, *args):
        return subprocess.run(args, check=True, capture_output=True, text=True).stdout.strip()

    def default_app(self, mime=MIME):
        # Ubuntu Files uses GIO. xdg-mime's shell fallback misreads quoted Exec
        # paths in some releases, even though the desktop entry is valid.
        return self.run_command("gio", "mime", mime).splitlines()[0].rsplit(": ", 1)[-1]

    def prior_app(self, mime=MIME):
        path = self.data / "applications/prior.desktop"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"[Desktop Entry]\nType=Application\nName=Prior\nExec=/bin/true %f\nMimeType={mime};\n")

    def test_install_reinstall_and_restore_desktop_override(self):
        self.prior_app()
        original = f"# Keep this comment\n[Default Applications]\n{MIME}=prior.desktop;\ntext/plain=text.desktop;\n[Removed Associations]\n{MIME}={ID};disabled.desktop;\n"
        generic = self.config / "mimeapps.list"
        specific = self.config / "gnome-mimeapps.list"
        generic.write_text(original)
        specific.write_text(f"# Desktop choice\n[Default Applications]\n{MIME}=prior.desktop;\n")
        specific_original = specific.read_text()
        desktop = association.install(self.executable)
        self.run_command("desktop-file-validate", str(desktop))
        first_state = self.state.read_text()
        first_config = generic.read_text()
        association.install(self.executable)
        self.assertEqual(self.state.read_text(), first_state)
        self.assertEqual(generic.read_text(), first_config)
        moved = self.root / "Updated FreeCAD.AppImage"
        shutil.copy(self.executable, moved)
        association.install(moved)
        self.assertIn(association.exec_argument(str(moved)), desktop.read_text())
        self.assertEqual(self.state.read_text(), first_state)
        self.assertEqual(self.default_app(), ID)
        self.assertTrue(association.uninstall())
        self.assertEqual(generic.read_text(), original)
        self.assertEqual(specific.read_text(), specific_original)
        self.assertEqual(self.default_app(), "prior.desktop")
        self.assertFalse(desktop.exists())
        self.assertFalse(self.state.exists())
        self.assertFalse(association.uninstall())

    def test_later_user_default_and_other_edits_survive_uninstall(self):
        self.prior_app()
        generic = self.config / "mimeapps.list"
        generic.write_text(f"[Default Applications]\n{MIME}=prior.desktop;\n")
        association.install(self.executable)
        changed = association.entry(generic.read_text(), "Default Applications", "new.desktop;" + ID + ";")
        generic.write_text(changed + "# A later edit\ntext/plain=new-editor.desktop;\n")
        association.uninstall()
        self.assertEqual(association.entry(generic.read_text(), "Default Applications"), "new.desktop;")
        self.assertIn("# A later edit\ntext/plain=new-editor.desktop;", generic.read_text())

    def test_real_gio_launch_preserves_executable_and_filename_arguments(self):
        project = self.root / "board 50%f & $test.FlatPrj"
        project.write_text('{"test":true}')
        for name in ('FreeCAD "quote" $cash `tick` \\tail', 'FreeCAD 100% "quote" $cash `tick` \\tail'):
            with self.subTest(executable=name):
                output = self.root / "argv.json"
                output.unlink(missing_ok=True)
                executable = self.root / name
                executable.write_text("#!/usr/bin/python3\nimport json, pathlib, sys\npathlib.Path(" +
                                      repr(str(output)) + ").write_text(json.dumps(sys.argv))\n")
                executable.chmod(0o755)
                desktop = association.install(executable)
                self.run_command("desktop-file-validate", str(desktop))
                self.run_command("gio", "launch", str(desktop), str(project))
                deadline = time.monotonic() + 3
                while not output.exists() and time.monotonic() < deadline:
                    time.sleep(.01)
                self.assertEqual(json.loads(output.read_text()), [str(executable), str(project)])
                self.assertEqual(self.run_command("xdg-mime", "query", "filetype", str(project)), MIME)
                self.assertEqual(self.default_app(), ID)
                association.uninstall()

    def test_prior_extension_mime_returns_after_uninstall(self):
        legacy = "application/x-flatcam-legacy"
        self.prior_app(legacy)
        generic = self.config / "mimeapps.list"
        original = f"[Default Applications]\n{legacy}=prior.desktop;\n"
        generic.write_text(original)
        previous = self.data / "mime/packages/previous.xml"
        previous.parent.mkdir(parents=True)
        previous.write_text(association.XML.replace(MIME, legacy).replace('weight="80"', 'weight="50"'))
        association.refresh(self.data)
        project = self.root / "existing.flatprj"
        project.write_text('{"test":true}')
        self.assertEqual(self.run_command("xdg-mime", "query", "filetype", str(project)), legacy)
        association.install(self.executable)
        self.assertEqual(self.run_command("xdg-mime", "query", "filetype", str(project)), MIME)
        association.uninstall()
        self.assertEqual(generic.read_text(), original)
        self.assertEqual(self.run_command("xdg-mime", "query", "filetype", str(project)), legacy)
        self.assertEqual(self.default_app(legacy), "prior.desktop")

    def test_invalid_executable_and_untracked_file_are_preserved(self):
        with self.assertRaises(ValueError):
            association.install(self.root / "missing")
        with self.assertRaises(ValueError):
            association.exec_argument("/path/with=equals")
        desktop = self.data / "applications" / ID
        desktop.parent.mkdir()
        desktop.write_text("an existing untracked file")
        with self.assertRaises(ValueError):
            association.install(self.executable)
        self.assertEqual(desktop.read_text(), "an existing untracked file")
        self.assertFalse(self.state.exists())
        edited = association.entry("[Default Applications]\ntext/plain=editor.desktop;", "Default Applications", ID + ";")
        self.assertIn("text/plain=editor.desktop;\n" + MIME, edited)


if __name__ == "__main__":
    unittest.main()
