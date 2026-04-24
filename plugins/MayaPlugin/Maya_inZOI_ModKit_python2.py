# -*- coding: utf-8 -*-
# Python-2/3 compatibility ― print / absolute_import / division
from __future__ import print_function, absolute_import, division

import os
import sys
import inspect
import maya.cmds as cmds
import maya.OpenMaya as om      # retained for plugin entry-points

# ---------------------------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------------------------
def get_main_shelf_tab_layout():
    """
    Retrieve the main Maya shelfTabLayout UI element.
    Maya organizes its custom buttons into 'shelves' which are managed by shelfTabLayout nodes.
    This function looks for any UI element of type 'shelfTabLayout' and returns the first one found.
    If no such layout is found, it issues a warning.
    """
    shelf_tab_layouts = cmds.lsUI(type="shelfTabLayout")
    if shelf_tab_layouts:
        return shelf_tab_layouts[0]
    cmds.warning("No shelfTabLayout found.")
    return None


# ---------------------------------------------------------------------------
# Shelf Creation Function
# ---------------------------------------------------------------------------
def create_inZOI_shelf():
    """
    Create or refresh a custom Maya shelf named 'inZOI' and add a launcher button.

    Steps:
    1) Determine the file path of this script.
    2) Calculate the project root directory based on this file's location.
    3) Build paths for the icon and main module directory.
    4) Add the 'inZOI' shelf tab if it doesn't already exist.
    5) Add a Python button to launch the inZOI UI module.
    """
    # Determine the path to this script file using multiple fallback methods for robustness.
    try:
        # The most reliable method in a standard execution environment.
        installer_file = os.path.abspath(__file__)
    except NameError:
        try:
            # Fallback: get path from the loaded module's __file__ attribute.
            installer_file = os.path.abspath(sys.modules[__name__].__file__)
        except Exception:
            # Last resort: inspect the source file location of this function.
            installer_file = os.path.abspath(inspect.getsourcefile(create_inZOI_shelf))

    # The project root is assumed to be the parent directory of this file.
    project_root = os.path.dirname(installer_file)
    # Use forward slashes for Maya compatibility.
    project_root_str = project_root.replace(os.sep, '/')

    # Construct the file path to the custom shelf icon.
    icon_path = os.path.join(project_root, "UI", "Img", "inZOI_Icon.jpg")
    icon_path_str = icon_path.replace(os.sep, '/')

    # The Python command that will be executed when the shelf button is clicked.
    # Uses .format() so that the path is baked into the string at creation time.
    shelf_button_command = '''
import sys
# Add the module path to sys.path if not already present.
if r"{project_root}" not in sys.path:
    sys.path.append(r"{project_root}")

# Import and reload the main UI module, then show the UI.
import Maya_intoZOI_python2 as _ui2
reload(_ui2)
_ui2.show()
'''.format(project_root=project_root_str)

    # Get the main shelfTabLayout.
    shelves = get_main_shelf_tab_layout()
    if not shelves:
        return

    # Create the 'inZOI' shelf tab if it does not already exist.
    if not cmds.shelfLayout("inZOI", exists=True):
        cmds.shelfLayout("inZOI", parent=shelves)

        # Immediately move/select the new tab so it's visible to the user.
        try:
            tabs = cmds.shelfTabLayout(shelves, query=True, tabLabel=True) or []
            if "inZOI" in tabs:
                idx  = tabs.index("inZOI")
                last = len(tabs) - 1
                if idx < last:
                    # Move the 'inZOI' tab to the end of the tab list.
                    cmds.shelfTabLayout(shelves, edit=True, moveTab=(idx, last))
                # Select the 'inZOI' tab so it becomes active.
                cmds.shelfTabLayout(shelves, edit=True, selectTab="inZOI")
        except Exception as exc:
            # String concatenation for logging (Python-2 friendly).
            cmds.warning("Error selecting inZOI tab: " + str(exc))

    # Avoid duplicate buttons: check existing child controls.
    existing = cmds.shelfLayout("inZOI", query=True, childArray=True) or []
    for btn in existing:
        try:
            # Our custom button's annotation is set to "inZOI".
            if cmds.shelfButton(btn, query=True, annotation=True) == "inZOI":
                return  # Button already exists, do nothing.
        except RuntimeError:
            continue

    # Verify that the icon file exists; if not, fall back to Maya's default icon.
    if not os.path.exists(icon_path):
        cmds.warning('Icon does not exist at "{}". Using default.'.format(icon_path_str))
        icon_path_str = "commandButton.png"

    # Add the custom shelf button under the 'inZOI' shelf.
    try:
        cmds.setParent("inZOI")
        cmds.shelfButton(
            annotation="inZOI_python2",       # Tooltip text on hover.
            image=icon_path_str,      # Icon path.
            command=shelf_button_command,  # Python code executed on click.
            imageOverlayLabel="",     # Optional overlay text.
            sourceType="Python",      # Explicitly a Python command.
        )
    except Exception as exc:
        cmds.warning("Error adding shelf button: " + str(exc))


# ---------------------------------------------------------------------------
# Plugin Entry-Point Functions
# ---------------------------------------------------------------------------
def initializePlugin(mobject):
    """
    Maya calls this function when loading the plugin.
    We attempt to create or refresh the custom shelf here.
    """
    try:
        create_inZOI_shelf()
    except Exception as exc:
        cmds.warning("Error during plugin initialization: " + str(exc))


def uninitializePlugin(mobject):
    """
    Maya calls this function when unloading the plugin.
    We clean up by removing the 'inZOI' shelf if it exists.
    """
    try:
        if cmds.shelfLayout("inZOI", exists=True):
            cmds.deleteUI("inZOI")
    except Exception as exc:
        cmds.warning("Error during plugin uninitialization: " + str(exc))
