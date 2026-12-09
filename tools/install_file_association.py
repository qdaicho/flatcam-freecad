#!/usr/bin/env python3
"""Explicit per-user Ubuntu association for FlatCAM projects; never uses sudo."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


MIME = "application/x-flatcam-project"
DESKTOP_ID = "org.freecad.FlatCAMOriginal.desktop"
XML_NAME = "org.freecad.FlatCAMOriginal.xml"
XML = f'''<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="{MIME}">
    <comment>FlatCAM project</comment>
    <glob pattern="*.FlatPrj" weight="80"/>
  </mime-type>
</mime-info>
'''


def xdg_path(variable, fallback):
    value = os.environ.get(variable, "")
    return Path(value) if Path(value).is_absolute() else Path.home() / fallback


def exec_argument(value):
    """Desktop Entry quoting has two escape layers; it is not shell quoting."""
    if "=" in value or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("The executable path cannot contain '=' or control characters.")
    value = "".join("\\" + char if char in '\\"`$' else char for char in value)
    return '"' + value.replace("\\", "\\\\").replace("%", "%%") + '"'


def desktop_text(executable):
    # GIO checks the executable before expanding %% in its path. env immediately
    # execs the same binary and avoids that check for this one uncommon case.
    prefix = "/usr/bin/env -- " if "%" in str(executable) else ""
    return ("[Desktop Entry]\nType=Application\nName=FlatCAM in FreeCAD\n"
            "Comment=Open FlatCAM projects in the original-workflow workbench\n"
            f"Exec={prefix}{exec_argument(str(executable))} %f\n"
            "Terminal=false\nNoDisplay=true\nIcon=freecad\n"
            f"MimeType={MIME};\nCategories=Graphics;\n")


def entry(text, section, replacement=False):
    """Read or edit this MIME's one entry, retaining all unrelated lines."""
    lines, group, end = text.splitlines(keepends=True), None, None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if group == section:
                end = index
            group = stripped[1:-1]
        elif group == section and "=" in line and line.split("=", 1)[0].strip() == MIME:
            if replacement is False:
                return line.split("=", 1)[1].strip()
            lines[index:index + 1] = [] if replacement is None else [
                line.split("=", 1)[0] + "=" + replacement + "\n"]
            return "".join(lines)
    if replacement is False:
        return None
    if replacement is None:
        return text
    if end is None and group != section:
        return text + ("\n" if text and not text.endswith("\n") else "") + f"[{section}]\n{MIME}={replacement}\n"
    end = len(lines) if end is None else end
    if end and not lines[end - 1].endswith("\n"):
        lines[end - 1] += "\n"
    lines.insert(end, f"{MIME}={replacement}\n")
    return "".join(lines)


def without_ours(value):
    return "".join(item + ";" for item in (value or "").split(";")
                   if item and item != DESKTOP_ID)


def read(path):
    return path.read_text(encoding="utf-8") if path.exists() else ""


def write(path, text):
    if path.is_symlink():
        path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        file.write(text)
    try:
        temporary.chmod(path.stat().st_mode & 0o777 if path.exists() else 0o644)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def locations():
    data = xdg_path("XDG_DATA_HOME", ".local/share")
    config = xdg_path("XDG_CONFIG_HOME", ".config")
    state = xdg_path("XDG_STATE_HOME", ".local/state") / "FlatCAMWorkbench/file-association.json"
    return data, config, state


def refresh(data):
    subprocess.run(["update-mime-database", str(data / "mime")], check=True)
    subprocess.run(["update-desktop-database", str(data / "applications")], check=True)


def install(freecad):
    executable = Path(freecad).expanduser().absolute()
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise ValueError("Choose the actual executable FreeCAD binary or AppImage: " + str(executable))
    desktop = desktop_text(executable)
    data, config, state_path = locations()
    launcher, xml = data / "applications" / DESKTOP_ID, data / "mime/packages" / XML_NAME
    if state_path.exists():
        state = json.loads(read(state_path))
        if state.get("data") != str(data) or state.get("config") != str(config):
            raise ValueError("Saved association state belongs to different XDG directories.")
    else:
        if any(path.exists() or path.is_symlink() for path in (launcher, xml)):
            raise ValueError("An untracked FlatCAM association file already exists; preserve or remove it before installing.")
        state = {"data": str(data), "config": str(config), "entries": []}
    paths = [config / "mimeapps.list"]
    for name in os.environ.get("XDG_CURRENT_DESKTOP", "").lower().split(":"):
        if re.fullmatch(r"[a-z0-9_-]+", name):
            path = config / (name + "-mimeapps.list")
            if entry(read(path), "Default Applications") is not None and path not in paths:
                paths.append(path)
    for path in paths:
        for section in ("Default Applications", "Removed Associations"):
            if section == "Removed Associations" and path.name != "mimeapps.list":
                continue
            before = entry(read(path), section)
            if section == "Removed Associations" and DESKTOP_ID not in (before or "").split(";"):
                continue
            key = (str(path), section)
            record = next((item for item in state["entries"] if (item["path"], item["section"]) == key), None)
            if record is None:
                value = (DESKTOP_ID + ";" if section == "Default Applications" else "") + without_ours(before)
                state["entries"].append(dict(path=str(path), section=section, before=before, installed=value or None))
    # Save recovery information before changing associations. Reinstalling retains it.
    write(state_path, json.dumps(state, indent=2) + "\n")
    write(launcher, desktop)
    write(xml, XML)
    for record in state["entries"]:
        path = Path(record["path"])
        write(path, entry(read(path), record["section"], record["installed"]))
    refresh(data)
    return launcher


def uninstall():
    data, config, state_path = locations()
    if not state_path.exists():
        return False
    state = json.loads(read(state_path))
    if state.get("data") != str(data) or state.get("config") != str(config):
        raise ValueError("Saved association state belongs to different XDG directories.")
    for record in state["entries"]:
        path = Path(record["path"])
        current = entry(read(path), record["section"])
        if current == record["installed"]:
            value = record["before"]
        elif record["section"] == "Default Applications":
            value = without_ours(current) or None  # Keep a later user-selected default.
        else:
            continue
        write(path, entry(read(path), record["section"], value))
    (data / "applications" / DESKTOP_ID).unlink(missing_ok=True)
    (data / "mime/packages" / XML_NAME).unlink(missing_ok=True)
    refresh(data)
    state_path.unlink()
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--freecad", type=Path, metavar="EXECUTABLE", help="install using this exact FreeCAD executable")
    actions.add_argument("--uninstall", action="store_true", help="remove this association and restore its prior defaults")
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error("Run this as your desktop user, without sudo.")
    for tool in ("update-mime-database", "update-desktop-database"):
        if shutil.which(tool) is None:
            parser.error("Missing desktop utility: " + tool)
    try:
        if args.uninstall:
            print("Association removed." if uninstall() else "No installed association to remove.")
        else:
            print("Installed:", install(args.freecad))
            print("FlatCAM .FlatPrj files now use the selected FreeCAD executable.")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
