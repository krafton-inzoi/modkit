import maya.cmds as cmds
import maya.mel as mel
import os
import shutil

from PySide2 import QtWidgets, QtCore
from shiboken2 import wrapInstance
import maya.OpenMayaUI as omui


def get_maya_main_window():
    """
    Returns the Maya main window as a PySide2 QWidget object.
    """
    ptr = omui.MQtUtil.mainWindow()
    if ptr is not None:
        return wrapInstance(int(ptr), QtWidgets.QWidget)


def get_fbx_plugin_version():
    """
    Returns the version string of the fbxmaya plugin if loaded.
    e.g., '2024.0.1', '2023.0.2', etc.
    """
    if not cmds.pluginInfo("fbxmaya", query=True, loaded=True):
        # Attempt to load the plugin if not already loaded
        try:
            cmds.loadPlugin("fbxmaya")
        except:
            pass

    if cmds.pluginInfo("fbxmaya", query=True, loaded=True):
        return cmds.pluginInfo("fbxmaya", query=True, version=True)
    return None


class PresetDropWidget(QtWidgets.QWidget):
    """
    1) Drag and drop .fbxexportpreset files.
    2) Copy to C:/Users/<User>/Documents/maya/FBX/Presets/<fbx_version>/export folder.
    3) Load via FBXLoadExportPresetFile -f "..." (Converts backslashes to forward slashes).
    """
    def __init__(self, parent=None):
        super(PresetDropWidget, self).__init__(parent)

        self.setWindowTitle("FBX Export Preset Loader")
        self.setFixedSize(500, 300)  # Fixed window size
        self.setAcceptDrops(True)

        self.label = QtWidgets.QLabel(
            "Drag and drop an FBX Export Preset (.fbxexportpreset) file into this window.",
            self
        )
        self.label.setAlignment(QtCore.Qt.AlignCenter)
        self.label.setWordWrap(True)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(self.label)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            if os.path.splitext(file_path)[1].lower() == '.fbxexportpreset':
                self.load_preset(file_path)
            else:
                self.label.setText("The selected file does not have a .fbxexportpreset extension.")

    def load_preset(self, src_preset_path):
        """
        1) Check fbxmaya plugin version.
        2) Create FBX/Presets/<fbx_ver>/export folder under user_app_dir (Documents/maya/).
        3) Copy .fbxexportpreset file -> Load with FBXLoadExportPresetFile -f "...".
           (Convert backslashes to forward slashes for the command).
        """
        try:
            # 1) Check fbxmaya version
            fbx_ver = get_fbx_plugin_version()
            if not fbx_ver:
                raise RuntimeError("Could not load fbxmaya plugin or retrieve version information.")

            # 2) Get user app directory (C:/Users/<User>/Documents/maya/) and normalize path
            user_app_dir_raw = cmds.internalVar(userAppDir=True)  # Usually ends with '/'
            user_app_dir = os.path.normpath(user_app_dir_raw)

            # Target Presets path: C:/Users/<User>/Documents/maya/FBX/Presets/<fbx_ver>/export
            preset_export_dir = os.path.join(user_app_dir, "FBX", "Presets", fbx_ver, "export")

            # Create folder if it doesn't exist
            if not os.path.exists(preset_export_dir):
                os.makedirs(preset_export_dir)

            # Copy the dropped file to the export folder
            dst_preset_path = os.path.join(preset_export_dir, os.path.basename(src_preset_path))
            shutil.copy2(src_preset_path, dst_preset_path)

            # 3) MEL Command - Convert backslashes (\) to forward slashes (/)
            # Windows path example: C:\Users\... -> C:/Users/...
            dst_preset_path_slash = dst_preset_path.replace("\\", "/")
            mel_cmd = f'FBXLoadExportPresetFile -f "{dst_preset_path_slash}"'

            # Debug output (Check in Script Editor -> Python tab)
            print("[DEBUG] user_app_dir_raw  :", user_app_dir_raw)
            print("[DEBUG] user_app_dir      :", user_app_dir)
            print("[DEBUG] fbx_ver           :", fbx_ver)
            print("[DEBUG] preset_export_dir :", preset_export_dir)
            print("[DEBUG] dst_preset_path   :", dst_preset_path)
            print("[DEBUG] dst_preset_path_slash :", dst_preset_path_slash)
            print("[DEBUG] mel_cmd           :", mel_cmd)

            # Execute command: Use evalDeferred for slight delay
            cmds.evalDeferred(lambda: mel.eval(mel_cmd))

            self.label.setText(
                f"Preset successfully copied and loaded:\n{dst_preset_path}\n(Version: {fbx_ver})"
            )

        except Exception as e:
            self.label.setText("Failed to load preset:\n{}".format(e))
            print("[ERROR]", e)


def show_preset_loader():
    """
    Launches the drag and drop widget window.
    """
    global presetLoaderWindow
    try:
        presetLoaderWindow.close()
    except:
        pass

    parent = get_maya_main_window()
    presetLoaderWindow = PresetDropWidget(parent=parent)
    presetLoaderWindow.setWindowFlags(QtCore.Qt.Window)
    presetLoaderWindow.show()
    presetLoaderWindow.raise_()
    presetLoaderWindow.activateWindow()


def onMayaDroppedPythonFile(*args, **kwargs):
    """
    Function automatically called when this .py file is dropped 
    into the Maya viewport or Script Editor.
    """
    print("onMayaDroppedPythonFile function called")
    show_preset_loader()


if __name__ == '__main__':
    show_preset_loader()