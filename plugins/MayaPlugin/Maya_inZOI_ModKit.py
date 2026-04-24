import os
import sys
import inspect
from pathlib import Path
import maya.cmds as cmds
import maya.OpenMaya as om  # retained for plugin entry-points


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
    1) Determine the file path of this installer script.
    2) Calculate the project root directory based on this file's location.
    3) Build paths for the icon and main module directory.
    4) Add the 'inZOI' shelf tab if it doesn't already exist.
    5) Add a Python button to launch the inZOI UI module.
    """
    # Determine the path to this installer file using multiple fallback methods.
    try:
        installer_file = Path(__file__).resolve()
    except NameError:
        try:
            # Fallback: get path from the loaded module's __file__ attribute.
            installer_file = Path(sys.modules[__name__].__file__).resolve()
        except Exception:
            # Last resort: inspect the source file location of this function.
            installer_file = Path(inspect.getsourcefile(create_inZOI_shelf)).resolve()

    # The project root is assumed to be the parent directory of this file.
    project_root = installer_file.parent

    # Construct the file path to the custom shelf icon.
    icon_path = project_root / "UI" / "Img" / "inZOI_Icon.jpg"
    icon_path_str = icon_path.as_posix()

    # Construct the path to the directory containing the main Python module.
    script_path = project_root / "inZOI_ModKit_intoZOI"
    script_path_str = script_path.as_posix()

    # The Python command that will be run when the shelf button is clicked.
    shelf_button_command = f'''
import sys, importlib
# Add the module path to sys.path if not already present.
if r"{project_root}" not in sys.path:
    sys.path.append(r"{project_root}")

# Import and reload the main UI module, then show the UI.
import Maya_intoZOI as _ui
importlib.reload(_ui)
_ui.show()
'''

    # Get the main shelf tab layout UI element.
    shelves = get_main_shelf_tab_layout()
    if not shelves:
        return

    # Create the 'inZOI' shelf tab if it does not already exist.
    if not cmds.shelfLayout("inZOI", exists=True):
        cmds.shelfLayout("inZOI", parent=shelves)

        # Immediately select the new 'inZOI' tab so it's visible to the user.
        try:
            tabs = cmds.shelfTabLayout(shelves, query=True, tabLabel=True) or []
            if "inZOI" in tabs:
                idx = tabs.index("inZOI")
                last = len(tabs) - 1
                if idx < last:
                    # Move the 'inZOI' tab to the end of the tab list.
                    cmds.shelfTabLayout(shelves, edit=True, moveTab=(idx, last))
                # Select the 'inZOI' tab so it becomes active.
                cmds.shelfTabLayout(shelves, edit=True, selectTab="inZOI")
        except Exception as exc:
            cmds.warning(f"Error selecting inZOI tab: {exc}")

    # Check existing buttons to avoid adding duplicates.
    existing = cmds.shelfLayout("inZOI", query=True, childArray=True) or []
    for btn in existing:
        try:
            # The annotation of our custom button is set to "inZOI".
            if cmds.shelfButton(btn, query=True, annotation=True) == "inZOI":
                # A button with our annotation already exists, so do nothing.
                return
        except RuntimeError:
            continue

    # Verify that the icon file exists; if not, use Maya's default icon.
    if not icon_path.exists():
        cmds.warning(f'Icon does not exist at "{icon_path_str}". Using default.')
        icon_path_str = "commandButton.png"

    # Add the custom shelf button under the 'inZOI' shelf.
    try:
        cmds.setParent("inZOI")
        cmds.shelfButton(
            annotation="inZOI",  # Tooltip text shown when hovering over the button.
            image=icon_path_str,  # Path to the button icon image.
            command=shelf_button_command,  # Python code that runs when the button is clicked.
            imageOverlayLabel="",  # Optional small text overlay on the icon.
            sourceType="Python",  # Specify that the command is Python code.
        )
    except Exception as exc:
        cmds.warning(f"Error adding shelf button: {exc}")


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
        cmds.warning(f"Error during plugin initialization: {exc}")


def uninitializePlugin(mobject):
    """
    Maya calls this function when unloading the plugin.
    We clean up by removing the 'inZOI' shelf if it exists.
    """
    try:
        if cmds.shelfLayout("inZOI", exists=True):
            cmds.deleteUI("inZOI")
    except Exception as exc:
        cmds.warning(f"Error during plugin uninitialization: {exc}")
