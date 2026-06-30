"""Command registration for the FreeCAD AI workbench.

FreeCAD derives the group shown in Edit → Preferences → Keyboard from the file
that calls ``Gui.addCommand``: it matches the path against ``/Mod/(\\w+)/`` and,
failing that (our install dir ``freecad-ai`` contains a hyphen, which ``\\w``
does not match), falls back to the *pure file name* of the calling module. So
the registering file is named ``freecodeai.py`` to make the keyboard category
read "freecodeai". The command classes themselves live in ``freecad_ai.commands``.
"""

import FreeCADGui as Gui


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
