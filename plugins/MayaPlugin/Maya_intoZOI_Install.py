import os
import maya.cmds as cmds

def onMayaDroppedPythonFile(*args):
    """
    Entry point when a Python file is dropped into Maya.
    Maya passes the dropped file’s full path as the first argument.
    """
    install_plugin(os.path.abspath(__file__))

def install_plugin(installer_path):
    """
    1) Determine installer’s directory by going up two levels.
    2) Locate Maya_inZOI_ModKit.py in that directory.
    3) Append loader code to userSetup.py if not already present.
    4) Load the plugin immediately.
    """
    # Build the path to the companion plugin script
    current_path = "\\".join(installer_path.split('\\')[:-1])
    plugin_script_path = current_path + '\\Maya_inZOI_ModKit.py'

    # Warn and abort if the plugin script is missing
    if not os.path.exists(plugin_script_path):
        cmds.warning(f'Plugin script does not exist at "{plugin_script_path}".')
        return

    # Locate userSetup.py in the Maya user scripts folder
    user_script_dir = cmds.internalVar(userScriptDir=True)
    user_setup_path = os.path.join(user_script_dir, 'userSetup.py')

    # Code snippet to auto-load our plugin at Maya startup
    loader_code = f'''
# inZOI_ModKit_intoZOI setup
import maya.cmds as cmds

def load_inZOI_plugin():
    plugin_path = r'{plugin_script_path}'
    if not cmds.pluginInfo(plugin_path, query=True, loaded=True):
        try:
            cmds.loadPlugin(plugin_path)
        except Exception as e:
            cmds.warning(f'Error loading inZOI plugin: {{e}}')

cmds.evalDeferred(load_inZOI_plugin)
'''

    # If userSetup.py already contains our marker, only attempt to load now
    if os.path.exists(user_setup_path):
        with open(user_setup_path, 'r', encoding='utf-8') as f:
            content = f.read()
        if '# inZOI_ModKit_intoZOI setup' in content:
            try:
                cmds.loadPlugin(plugin_script_path)
            except Exception as e:
                cmds.warning(f'Error loading plugin: {e}')
            return

    # Append loader code (creates userSetup.py if missing)
    with open(user_setup_path, 'a', encoding='utf-8') as f:
        f.write(loader_code)

    # Finally, attempt to load the plugin immediately
    try:
        cmds.loadPlugin(plugin_script_path)
    except Exception as e:
        cmds.warning(f'Error loading plugin: {e}')

# Run installer when this file is dropped (or when manually invoked)
onMayaDroppedPythonFile()
