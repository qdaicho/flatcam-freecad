"""Route the host's visible Save actions to the active FlatCAM workspace.

FreeCAD's command objects and their C++ callbacks remain intact. Local Qt
actions temporarily occupy their menu/toolbar positions while FlatCAM's own
MDI window is active, and the native shortcuts are restored on every switch.
"""
from .qt import QtCore, QtGui, QtWidgets


class FileActions(QtCore.QObject):
    _commands = (("Std_Save", False, "Ctrl+S"),
                 ("Std_SaveAs", True, "Ctrl+Shift+S"))

    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self._pairs = {}
        self._syncing = False
        self._closed = False
        host.mdi.subWindowActivated.connect(self.sync)
        host.main_window.workbenchActivated.connect(self.sync)
        self.sync()

    def _in_workspace(self):
        host = self.host
        return (not self._closed and not host._closing and host._active
                and host.window is not None and host.window.isVisible()
                and host.mdi.activeSubWindow() is host.window)

    @staticmethod
    def _associated(action):
        if hasattr(action, "associatedWidgets"):
            return action.associatedWidgets()
        return action.associatedObjects()  # Qt 6

    def _make_pair(self, original, save_as, shortcut):
        proxy = QtWidgets.QAction(self)
        proxy.setObjectName("FlatCAMOriginal_HostSaveAs" if save_as else "FlatCAMOriginal_HostSave")
        proxy.setShortcutContext(QtCore.Qt.WindowShortcut)
        proxy.setVisible(False)
        proxy.setEnabled(False)
        proxy.triggered.connect(lambda checked=False: self._save(save_as))
        # A native command also lives on FreeCAD's private shortcut widget.
        # Associate our own shortcut with the main window; never modify that widget.
        self.host.main_window.addAction(proxy)
        pair = {"original": original, "proxy": proxy, "saved": None,
                "shortcut": QtGui.QKeySequence(shortcut)}
        original.changed.connect(self.sync)
        return pair

    def _save(self, save_as):
        # Recheck at dispatch time in case the user switched views after a menu
        # opened. A stale action must not save the wrong project's data.
        if self._in_workspace():
            self.host.save_project(save_as=save_as)

    def sync(self, *unused):
        if self._closed or self._syncing:
            return
        self._syncing = True
        try:
            active = self._in_workspace()
            for name, save_as, shortcut in self._commands:
                original = self.host.main_window.findChild(QtWidgets.QAction, name)
                if original is None:
                    continue  # Standard menus may not exist until workbench activation.
                pair = self._pairs.get(name)
                if pair is None:
                    pair = self._pairs[name] = self._make_pair(original, save_as, shortcut)
                proxy = pair["proxy"]
                proxy.setText(original.text())
                proxy.setIcon(original.icon())
                proxy.setToolTip("Save the FlatCAM project as a .FlatPrj file" if save_as
                                 else "Save the current FlatCAM project")
                proxy.setStatusTip(proxy.toolTip())
                # FreeCAD can rebuild menus and toolbars without replacing its
                # command action. Rediscover the current presentation widgets.
                for widget in self._associated(original):
                    if isinstance(widget, (QtWidgets.QMenu, QtWidgets.QToolBar)):
                        if proxy not in widget.actions():
                            widget.insertAction(original, proxy)
                if active:
                    if pair["saved"] is None:
                        pair["saved"] = (original.isVisible(), original.shortcuts())
                    original.setShortcuts([])
                    original.setVisible(False)
                    keys = list(pair["saved"][1])
                    if pair["shortcut"] not in keys:
                        keys.append(pair["shortcut"])
                    proxy.setShortcuts(keys)
                    proxy.setEnabled(True)
                    proxy.setVisible(True)
                else:
                    self._restore(pair)
        finally:
            self._syncing = False

    @staticmethod
    def _restore(pair):
        proxy = pair["proxy"]
        proxy.setVisible(False)
        proxy.setEnabled(False)
        proxy.setShortcuts([])
        if pair["saved"] is not None:
            visible, shortcuts = pair["saved"]
            pair["original"].setVisible(visible)
            pair["original"].setShortcuts(shortcuts)
            pair["saved"] = None

    def close(self):
        if self._closed:
            return
        self._closed = True
        self.host.mdi.subWindowActivated.disconnect(self.sync)
        self.host.main_window.workbenchActivated.disconnect(self.sync)
        for pair in self._pairs.values():
            original, proxy = pair["original"], pair["proxy"]
            try:
                original.changed.disconnect(self.sync)
                self._restore(pair)
            except RuntimeError:
                pass  # The main window may already be destroying native actions.
            for widget in self._associated(proxy):
                if isinstance(widget, QtWidgets.QWidget):
                    widget.removeAction(proxy)
            proxy.deleteLater()
        self._pairs.clear()
