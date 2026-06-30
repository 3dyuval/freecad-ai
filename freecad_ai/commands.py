"""FreeCAD AI GUI command classes.

These are the command objects; they are registered with ``Gui.addCommand`` by
``freecad_ai.FreeCAD_AI.register_commands``. The registration lives in that
separate file because FreeCAD derives the keyboard-shortcut category from the
*file* that calls ``addCommand`` (see that module for details), so the name of
the registering file — not this one — controls the displayed category.
"""

import FreeCADGui as Gui


class OpenChatCommand:
    """Command to toggle (show/hide) the AI chat panel."""

    def GetResources(self):
        from freecad_ai.paths import get_icon_path
        from freecad_ai.i18n import translate
        d = {
            "MenuText": translate("OpenChatCommand", "Toggle AI Chat"),
            "ToolTip": translate("OpenChatCommand", "Show or hide the FreeCAD AI chat panel"),
        }
        icon = get_icon_path()
        if icon:
            d["Pixmap"] = icon
        return d

    def Activated(self, index=0):
        from freecad_ai.ui.chat_widget import get_chat_dock
        # If the dock already exists and is visible, hide it; otherwise show
        # and raise it. Using create=False on the visibility check avoids
        # creating a dock just to immediately hide it.
        existing = get_chat_dock(create=False)
        if existing is not None and existing.isVisible():
            existing.hide()
            return
        dock = get_chat_dock()
        if dock:
            dock.show()
            dock.raise_()

    def IsActive(self):
        return True


class OpenSettingsCommand:
    """Command to open the settings dialog."""

    def GetResources(self):
        from freecad_ai.i18n import translate
        return {
            "MenuText": translate("OpenSettingsCommand", "AI Settings"),
            "ToolTip": translate("OpenSettingsCommand", "Configure FreeCAD AI providers and options"),
        }

    def Activated(self, index=0):
        from freecad_ai.ui.settings_dialog import SettingsDialog
        dlg = SettingsDialog(Gui.getMainWindow())
        dlg.exec()

    def IsActive(self):
        return True


class ToggleKeepDockCommand:
    """Command to toggle 'keep chat panel open across workbench switches'.

    Registered as a command so it can be bound to a keyboard shortcut via
    Edit -> Preferences -> Keyboard. Flips the persisted config flag and
    syncs the dock's visibility so the keybind has an immediate effect.
    """

    def GetResources(self):
        from freecad_ai.i18n import translate
        return {
            "MenuText": translate("ToggleKeepDockCommand", "Keep Chat Panel Open"),
            "ToolTip": translate(
                "ToggleKeepDockCommand",
                "Toggle whether the FreeCAD AI chat panel stays open when "
                "switching to other workbenches"),
            "Checkable": True,
        }

    def Activated(self, index=0):
        from freecad_ai.config import get_config, save_current_config
        cfg = get_config()
        cfg.keep_dock_on_workbench_switch = not cfg.keep_dock_on_workbench_switch
        save_current_config()
        # Make the change visible right away: showing when turned on,
        # hiding when turned off.
        from freecad_ai.ui.chat_widget import get_chat_dock
        if cfg.keep_dock_on_workbench_switch:
            dock = get_chat_dock()
            if dock:
                dock.show()
                dock.raise_()
        else:
            dock = get_chat_dock(create=False)
            if dock:
                dock.hide()

    def IsChecked(self):
        try:
            from freecad_ai.config import get_config
            return bool(get_config().keep_dock_on_workbench_switch)
        except Exception:
            return False

    def IsActive(self):
        return True
