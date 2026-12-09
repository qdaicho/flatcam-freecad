# Open FlatCAM projects by double-clicking on Ubuntu

Install the workbench and its dependencies in the FreeCAD installation you
intend to use. Then run this one-time command from the `FlatCAMWorkbench`
directory as your normal desktop user:

```bash
python3 tools/install_file_association.py --freecad /absolute/path/to/FreeCAD-or-AppImage
```

Supply the actual executable for that FreeCAD installation. For an Ubuntu
package, it may be `/usr/bin/freecad`. For an AppImage, supply the path to the
AppImage itself. Quote paths containing spaces, for example:

```bash
python3 tools/install_file_association.py --freecad "/home/YOU/Applications/FreeCAD.AppImage"
```

The helper registers `.FlatPrj` files for **FlatCAM in FreeCAD**, using the
workbench's native FreeCAD file importer. Double-click a project in Files to
open it. Lowercase `.flatprj` filenames are recognized too. If Files was already
open, refresh its window to pick up the new file type.

To check the active Ubuntu association, run:

```bash
gio mime application/x-flatcam-project
```

Its default application should be `org.freecad.FlatCAMOriginal.desktop`.

The command installs per-user MIME metadata and a desktop application entry.
It updates only this file type's default entries and retains unrelated settings
and comments. Existing desktop-specific overrides for the current session are
handled as well. Repeating the command is safe and can update the FreeCAD
executable after moving or replacing an AppImage.

To undo the association:

```bash
python3 tools/install_file_association.py --uninstall
```

Uninstall restores the saved prior defaults. If you selected a different
default application after installation, that later choice is kept. A previous
MIME registration for the extension becomes effective again when this helper's
registration is removed. Saved restoration information is kept under
`$XDG_STATE_HOME/FlatCAMWorkbench`, normally
`~/.local/state/FlatCAMWorkbench`, until uninstall completes.

Run these commands without `sudo`. The helper uses Ubuntu's Python 3 standard
library and the desktop utilities `update-mime-database` and
`update-desktop-database`, supplied by `shared-mime-info` and
`desktop-file-utils`. It uses the XDG data and configuration directories for
the current user, normally `~/.local/share` and `~/.config`.

## Verification and references

Automated tests use temporary XDG directories and executable test fixtures.
They check installation, repeated installation, prior-default restoration,
later user changes, and previous extension registrations. The real
`desktop-file-validate`, `update-mime-database`, `update-desktop-database`,
`xdg-mime`, and GIO tools validate the generated entries and exact launch
arguments, including executable and project paths with spaces and special
characters. They do not change the test machine's real application defaults.

The implementation follows the freedesktop specifications for
[desktop launch arguments](https://specifications.freedesktop.org/desktop-entry/1.4/exec-variables.html),
[MIME application preferences](https://specifications.freedesktop.org/mime-apps/latest-single/),
[MIME type registration](https://specifications.freedesktop.org/shared-mime-info/latest-single/),
and [XDG directories](https://specifications.freedesktop.org/basedir/latest/).
