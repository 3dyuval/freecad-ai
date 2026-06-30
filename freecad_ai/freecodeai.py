"""Command registration for the FreeCAD AI workbench.

FreeCAD derives the group shown in Edit → Preferences → Keyboard from the file
that calls ``Gui.addCommand``: it matches the path against ``/Mod/(\\w+)/`` and,
failing that (our install dir ``freecad-ai`` contains a hyphen, which ``\\w``
does not match), falls back to the *pure file name* of the calling module. So
the registering file is named ``freecodeai.py`` to make the keyboard category
read "freecodeai". The command classes themselves live in ``freecad_ai.commands``.
"""

import FreeCADGui as Gui

# Default global shortcut for toggling the chat panel. FreeCAD scopes a
# command's Accel to the active workbench (the MenuManager rebuilds menus on
# every workbench switch, dropping inactive workbenches' shortcuts). To make
# the toggle work everywhere we additionally install a QAction on the main
# window with ApplicationShortcut context — see install_global_shortcut().
GLOBAL_TOGGLE_ACCEL = "Ctrl+Shift+A"

# Keep a reference so the QAction isn't garbage-collected.
_global_toggle_action = None


def register_commands():
    """Register all FreeCAD AI GUI commands. Called once from InitGui.py."""
    from freecad_ai.commands import (
        OpenChatCommand,
        OpenSettingsCommand,
        ToggleKeepDockCommand,
    )
    Gui.addCommand("FreeCADAI_OpenChat", OpenChatCommand())
    Gui.addCommand("FreeCADAI_OpenSettings", OpenSettingsCommand())
    Gui.addCommand("FreeCADAI_ToggleKeepDock", ToggleKeepDockCommand())
    install_global_shortcut()


def install_global_shortcut():
    """Install a main-window QAction so the chat-toggle shortcut fires in any
    workbench, not just the FreeCAD AI workbench.

    FreeCAD command shortcuts are workbench-scoped; a QAction owned by the
    persistent main window with Qt::ApplicationShortcut context is not, so it
    works globally. It triggers the same FreeCADAI_OpenChat command, so the
    show/hide behavior lives in one place.
    """
    global _global_toggle_action
    if _global_toggle_action is not None:
        return
    try:
        from freecad_ai.ui.compat import QtWidgets, QtCore, QtGui
        mw = Gui.getMainWindow()
        if mw is None:
            return
        # QAction moved from QtWidgets (Qt5/PySide2) to QtGui (Qt6/PySide6).
        QAction = getattr(QtGui, "QAction", None) or QtWidgets.QAction
        action = QAction(mw)
        action.setText("Toggle AI Chat")
        action.setShortcut(QtGui.QKeySequence(GLOBAL_TOGGLE_ACCEL))
        action.setShortcutContext(QtCore.Qt.ApplicationShortcut)
        action.triggered.connect(
            lambda checked=False: Gui.runCommand("FreeCADAI_OpenChat", 0))
        mw.addAction(action)
        _global_toggle_action = action
    except Exception:
        # Non-fatal: the in-workbench shortcut and menu entry still work.
        pass
