# -*- coding: utf-8 -*-
# Future import for Python 2/3 print function compatibility
from __future__ import print_function, absolute_import, division

from maya import cmds, mel
from maya import OpenMayaUI as omui

# ─────────────────── Qt / PySide Setup ────────────────────
# Try to import PySide2 (Maya 2022+). If it isn't available, fall back to PySide1.
# This lets us create Qt widgets in both newer and older Maya versions.
try:
    from PySide2 import QtCore, QtGui, QtWidgets, QtUiTools
    from shiboken2 import isValid, wrapInstance
except ImportError:
    from PySide import QtCore, QtGui, QtUiTools
    from PySide import QtGui as QtWidgets # PySide1 uses QtGui for QtWidgets
    from shiboken import isValid, wrapInstance

# ────────────────── Standard Library Imports ──────────────────
import os
import sys
import re
import json
import webbrowser
import functools
import shutil
import ctypes
import glob # Needed to replace pathlib.glob
import io   # Needed for open() with encoding in Python 2

# ─────────────────── Runtime Setup & Helper Paths ──────────────────
# Ensure that relative imports work even if Maya's current working directory
# is different from the script's directory.
script_dir = os.path.dirname(os.path.abspath(__file__))  # Absolute path to this script
os.chdir(script_dir)  # Change the working directory to the script's location

# Prepend the script directory to Python's module search path so that
# "import Dir" will find the Dir/ package next to this script.
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)

# ───────────── Import Auxiliary “Dir” Package ─────────────
# The Dir package defines all of our file paths and constants (FBX presets,
# UI locations, font directories, etc.). We import everything for convenience.
try:
    from Dir import *
except ImportError as e:
    # If the Dir package cannot be imported, log the error for debugging.
    # Replaced f-string with .format()
    print("[intoZOI] Failed to import Dir package: {}".format(e))

# ────────────── Retrieve Maya Main Window ──────────────
# We need Maya's main window as the parent for any Qt dialogs or widgets
# so that they are properly modal and docked within the Maya interface.
mayaMainWindowPtr = omui.MQtUtil.mainWindow()
mayaMainWindow = wrapInstance(long(mayaMainWindowPtr), QtWidgets.QWidget) # Use long() for Python 2


# ───────────────────────── OverlayWidget ───────────────────────────
class OverlayWidget(QtWidgets.QWidget):
    """
    A frameless, click-through widget that blacks-out the view-port
    and optionally shows a centered image (e.g., a branded splash)
    while long-running tasks execute (FBX import, export, etc.).
    """
    def __init__(self, parent=None, image_path=None):
        super(OverlayWidget, self).__init__(parent)
        self.image_path = image_path
        self.pixmap = None

        # Pre-load the splash image if provided.
        if self.image_path and os.path.exists(self.image_path):
            self.pixmap = QtGui.QPixmap(self.image_path)
            if self.pixmap.isNull():
                # Failed to load; silently ignore.
                self.pixmap = None

        # Make the widget frameless, transparent, and mouse-pass-through.
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint)
        self.setAttribute(QtCore.Qt.WA_NoSystemBackground, True)
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, True)

    # ----------------------------------------------------------------
    # Removed type hints for Python 2 compatibility
    def paintEvent(self, event):
        """Fill with black and draw the (scaled) splash image centered."""
        painter = QtGui.QPainter(self)
        painter.fillRect(self.rect(), QtCore.Qt.black)

        if self.pixmap:
            scaled = self.pixmap.scaled(
                self.size(), QtCore.Qt.KeepAspectRatio,
                QtCore.Qt.SmoothTransformation
            )
            x = (self.width() - scaled.width()) / 2
            y = (self.height() - scaled.height()) / 2
            painter.drawPixmap(QtCore.QPoint(x, y), scaled)

        painter.end()


# ────────────────────────── intoZOI main UI ────────────────────────
class intoZOI(QtWidgets.QMainWindow):
    """
    Main window for the “inZOI Mod-Kit” plug-in.

    Functionality highlights:
    - Import base character FBXs (Male / Female / Child / Baby)
    - Import outfit FBXs, parent under a “MOD” group
    - Copy skin weights from BODY_ONEMESH to outfit meshes
    - Import canned test animations (Standing, Walking, etc.)
    - Export selected outfit pieces back to FBX
    """
    WINDOW_OBJECT_NAME = "intoZOIWindow"

    # --------------------------------------------------------------
    def __init__(self, parent=mayaMainWindow):
        super(intoZOI, self).__init__(parent)

        # Store key state - removed type hints
        self.overlay_widget = None
        self.character_type = None
        self.loaded_character_types = set()

        # Window sizing & aspect-ratio locking
        self.initial_width = 754
        self.initial_height = 1446
        self.aspect_ratio = float(self.initial_width) / self.initial_height

        self.setWindowFlags(QtCore.Qt.Window)
        self.setObjectName(self.WINDOW_OBJECT_NAME)
        self.setFixedSize(self.initial_width, self.initial_height)
        self.setMinimumSize(self.initial_width, self.initial_height)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding,
                           QtWidgets.QSizePolicy.Expanding)

        # ----------------------------------------------------------
        # Build UI
        self.ensure_pretendard_fonts(FontVarDir, FontStaDir)
        self.init_ui()  # Load .ui file
        self.ui_setup()  # Set icons, etc.
        self.create_connections()
        self.apply_stylesheet()
        self.ui_tooltips()

        # Detect if a character is already in the scene
        self.initial_conditions_met = self.check_initial_conditions()

        # Cache handles to frequently toggled widgets
        self.ImportCHAWidget = self.tool.ImportCHAWidget
        self.ImportOutfitBtn = self.tool.ImportOutfitBtn
        self.CopySkinWeightBtn = self.tool.CopySkinWeightBtn
        self.ApplyTestAnimGrp = self.tool.ApplyTestAnimGrp
        self.ExportGrp = self.tool.ExportGrp

    # --------------------------------------------------------------
    def init_ui(self):
        """
        Load the Qt Designer *.ui* file and attach it as our central
        widget.  If you want to inject an “easter-egg” variant you can
        change the `gacha` logic below.
        """
        gacha = 0  # placeholder: could be random.randint(1, 101)

        loader = QtUiTools.QUiLoader()

        ui_file_path = UIDir_intoZOI_ENG
        if gacha == 1:
            ui_file_path = UIDir_intoZOI_ENG  # (alternate UI here)

        ui_qfile = QtCore.QFile(ui_file_path)
        if not ui_qfile.exists():
            print("[intoZOI] UI file not found: {}".format(ui_file_path))
            return

        ui_qfile.open(QtCore.QFile.ReadOnly)
        self.tool = loader.load(ui_qfile, parentWidget=self)
        ui_qfile.close()

        if not self.tool:
            print("[intoZOI] Failed to load UI.")
            return

        # Window meta-data
        self.setWindowTitle("intoZOI : inZOI Mod-Kit Plug-in")
        self.setCentralWidget(self.tool)
        self.resize(self.tool.size())

        # -- Cache key widgets --
        self.body_weight_0 = self.tool.findChild(QtWidgets.QRadioButton, "BodyWeight0")
        self.body_weight_50 = self.tool.findChild(QtWidgets.QRadioButton, "BodyWeight50")
        self.body_weight_100 = self.tool.findChild(QtWidgets.QRadioButton, "BodyWeight100")

        self.default_btn = self.tool.findChild(QtWidgets.QPushButton, "Default")
        self.standing1_btn = self.tool.findChild(QtWidgets.QPushButton, "Standing1")
        self.standing2_btn = self.tool.findChild(QtWidgets.QPushButton, "Standing2")
        self.walking_btn = self.tool.findChild(QtWidgets.QPushButton, "Walking")
        self.running_btn = self.tool.findChild(QtWidgets.QPushButton, "Running")
        self.poseforphoto_btn = self.tool.findChild(QtWidgets.QPushButton, "PoseForPhoto")
        self.dancing1_btn = self.tool.findChild(QtWidgets.QPushButton, "Dancing1")
        self.dancing3_btn = self.tool.findChild(QtWidgets.QPushButton, "Dancing3")
        self.sitting_btn = self.tool.findChild(QtWidgets.QPushButton, "Sitting")
        self.confidently_btn = self.tool.findChild(QtWidgets.QPushButton, "Confidently")
        self.handonhip_btn = self.tool.findChild(QtWidgets.QPushButton, "HandOnHip")

        self.SkinWeightToolBtn = self.tool.findChild(QtWidgets.QPushButton, "SkinWeightToolBtn")
        self.UVEditorBtn = self.tool.findChild(QtWidgets.QPushButton, "UVEditorBtn")

        if self.SkinWeightToolBtn:
            self.SkinWeightToolBtn.clicked.connect(self.on_skin_weight_check_clicked)
        if self.UVEditorBtn:
            self.UVEditorBtn.clicked.connect(self.on_uv_editor_check_clicked)

        self.CHABodyBtn = self.tool.findChild(QtWidgets.QPushButton, "CHABodyBtn")
        self.MaskingLineBtn = self.tool.findChild(QtWidgets.QPushButton, "MaskingLineBtn")

        if self.CHABodyBtn:
            self.CHABodyBtn.clicked.connect(self.on_cha_body_check_clicked)
        if self.MaskingLineBtn:
            self.MaskingLineBtn.clicked.connect(self.on_masking_line_check_clicked)

    # ───────────────────────── Safe-exit helpers ───────────────────
    def _safe_exit(self, code=0):
        """
        Inside Maya: simply return.
        Outside Maya: `sys.exit(code)`.
        """
        try:
            import maya.cmds  # noqa
            return
        except ImportError:
            sys.exit(code)

    # ───────────────── Admin / UAC utilities (Windows) ─────────────
    def _is_admin(self):
        """True if the current process has administrative privileges."""
        try:
            return ctypes.windll.shell32.IsUserAnAdmin()
        except Exception:
            return False

    def _ask_admin_dialog(self):
        """
        Ask the user (Qt dialog or console prompt) whether to elevate
        for installing fonts into the *system* Fonts folder.
        """
        try:
            return cmds.confirmDialog(
                title="Administrator Privilege Request",
                message=("A font needs to be installed to use this tool.\n"
                         "Please grant administrator privileges."),
                button=["Yes", "No"], defaultButton="Yes",
                cancelButton="No", dismissString="No"
            ) == "Yes"
        except Exception:
            return raw_input("Install with administrator rights? [y/N]: ").lower() == "y"

    def _rerun_as_admin(self, script, var_dir, sta_dir):
        """
        Relaunch the current Python interpreter elevated, passing the
        `--admin-install` flag so only the font-install routine runs.
        """
        params = '"{}" --admin-install "{}" "{}"'.format(script, var_dir, sta_dir)
        ctypes.windll.shell32.ShellExecuteW(None, "runas",
                                            sys.executable, params, None, 1)
        self._safe_exit()

    # ─────────── Utility: copy fonts & register in memory ──────────
    def _copy_fonts(self, files, target):
        """
        Copy each font file in *files* to *target*.
        On Windows we also add them to the font table (AddFontResourceExW).
        Returns a list of files actually installed this run.
        """
        if not os.path.exists(target):
            os.makedirs(target)
        installed = []
        for src in files:
            dst = os.path.join(target, os.path.basename(src))
            if not os.path.exists(dst):
                shutil.copy(src, dst)
                installed.append(dst)

        # Notify Win32 GDI
        if installed and os.name == "nt":
            win_fonts_dir = os.path.join(os.environ["WINDIR"], "Fonts")
            flag = 0x10 if target != win_fonts_dir else 0
            for f in installed:
                try:
                    ctypes.windll.gdi32.AddFontResourceExW(unicode(f), flag, 0)
                except Exception:
                    pass
        return installed

    # ───────── Utility: check if all Pretendard fonts already exist ─
    def _fonts_already_installed(self, names):
        """
        Returns True if *any* of the usual font directories already
        contain *all* of the specified filenames.
        """
        search_dirs = []
        if os.name == "nt":
            search_dirs += [
                os.path.join(os.environ["WINDIR"], "Fonts"),
                os.path.join(os.environ["LOCALAPPDATA"], "Microsoft", "Windows", "Fonts")
            ]
        elif sys.platform == "darwin":
            search_dirs.append(os.path.join(os.path.expanduser("~"), "Library", "Fonts"))
        else:
            search_dirs.append(os.path.join(os.path.expanduser("~"), ".fonts"))

        for p in search_dirs:
            if not os.path.isdir(p):
                continue
            if all(os.path.exists(os.path.join(p, n)) for n in names):
                return True
        return False

    # ─────────────────── Ensure Pretendard Fonts ────────────────────
    _pretendard_checked = False  # Static flag to avoid repeated checks

    def ensure_pretendard_fonts(self, var_dir, sta_dir):
        """
        Verify that Pretendard variable/static font files are installed.
        The routine runs only once per Maya session (guarded by the
        `_pretendard_checked` class variable).
        """
        # Abort on repeated calls
        if intoZOI._pretendard_checked:
            return
        intoZOI._pretendard_checked = True

        # Collect candidate font files (*.ttf / *.otf) from both folders
        font_files = (
                glob.glob(os.path.join(var_dir, "*.ttf")) +
                glob.glob(os.path.join(var_dir, "*.otf")) +
                glob.glob(os.path.join(sta_dir, "*.ttf")) +
                glob.glob(os.path.join(sta_dir, "*.otf"))
        )
        if not font_files:
            print("[intoZOI] Pretendard font files not found; skipping.")
            return

        font_names = [os.path.basename(f) for f in font_files]

        # If every font is already present, exit quietly
        if self._fonts_already_installed(font_names):
            print("[intoZOI] All Pretendard fonts are already installed.")
            return

        # ───────── Windows branch ─────────
        if os.name == "nt":
            system_fonts = os.path.join(os.environ["WINDIR"], "Fonts")
            user_fonts = os.path.join(
                os.environ["LOCALAPPDATA"],
                "Microsoft", "Windows", "Fonts"
            )

            # Try system-wide install first (requires admin privileges)
            try:
                copied = self._copy_fonts(font_files, system_fonts)
                print("[intoZOI] Installed {} font(s) to system folder."
                      .format(len(copied)))
                return
            except (IOError, OSError):
                # If admin copy failed, fall back to user folder
                pass

            copied = self._copy_fonts(font_files, user_fonts)
            print("[intoZOI] Installed {} font(s) to user Fonts folder."
                  .format(len(copied)))
            return

        # ───────── macOS / Linux branch ─────────
        dest_dir = (
            os.path.join(os.path.expanduser("~"), "Library", "Fonts")
            if sys.platform == "darwin"
            else os.path.join(os.path.expanduser("~"), ".fonts")
        )
        copied = self._copy_fonts(font_files, dest_dir)
        print("[intoZOI] Installed {} font(s) to {}."
              .format(len(copied), dest_dir))

    # ───────────────────── Tooltip mapping ─────────────────────────
    def ui_tooltips(self):
        """
        Attach rich-text tooltips to various UI widgets.  The helper
        `make_tooltip()` builds a consistent HTML snippet.
        """
        tips = {

            # ── Character buttons ────────────────────────────────
            self.tool.MaleBtn: self.make_tooltip("Male", "Import Male Character of the inZOI."),
            self.tool.FemaleBtn: self.make_tooltip("Female", "Import Female Character of the inZOI."),
            self.tool.ChildBtn: self.make_tooltip("Child", "Import Child Character of the inZOI."),

            # ── Animation buttons ────────────────────────────────
            self.default_btn: self.make_tooltip("Default Pose",
                                                "This is the basic A-Pose of the inZOI character."),
            self.standing1_btn: self.make_tooltip("Standing 1",
                                                  "This is the basic motion of the inZOI character."),
            self.standing2_btn: self.make_tooltip("Standing 2",
                                                  "This is the basic init pose of the inZOI character."),
            self.walking_btn: self.make_tooltip("Walking",
                                                "This is motion walking forward in place."),
            self.running_btn: self.make_tooltip("Running",
                                                "It's actually a forward-running motion."),
            self.poseforphoto_btn: self.make_tooltip("Pose For Photo",
                                                     "This is the motion of making a small finger heart with both hands."),
            self.dancing1_btn: self.make_tooltip("Dancing 1",
                                                 "This is a dance motion performed lightly<br>"
                                                 "while gently shaking the hips and both hands."),
            self.dancing3_btn: self.make_tooltip("Dancing 3",
                                                 "This is a dance motion that is performed violently<br>"
                                                 "and boldly with both legs open."),
            self.sitting_btn: self.make_tooltip("Sitting",
                                                "This is a motion where you sit in a chair,<br>"
                                                "pull your arms around, scratching your head."),
            self.confidently_btn: self.make_tooltip("Confidently",
                                                    "This is a confident motion that spreads out your chest<br>"
                                                    "with fists on both pelvis."),
            self.handonhip_btn: self.make_tooltip("Hand On Hip",
                                                  "This is a pose with hands on both waist and legs twisted and twisted."),

            # ── Mode / tool buttons ──────────────────────────────
            self.SkinWeightToolBtn: self.make_tooltip("Paint Skin Weights",
                                                      "Switch to an environment where you can paint skin weights<br>"
                                                      "so that your outfit can follow your character in the right form."),
            self.UVEditorBtn: self.make_tooltip("UV Editor Mode",
                                                "Switch to a screen where you can edit the UV of the skintighted outfit."),

            self.tool.OptimizeSkinWeightBtn: self.make_tooltip(
                "Optimize Skin Weights",
                "Clean up your outfit meshes by automatically removing any vertex groups<br>"
                "that have zero influence on all vertices."
            ),
            self.tool.ClearSkinWeightBtn: self.make_tooltip(
                "Clear Skin Weights",
                "Remove All skin weights from your outfit meshes in the Clothes collection."
            ),

            # ── Character visibility toggles ─────────────────────
            self.CHABodyBtn: self.make_tooltip("Show / Hide Body",
                                               "It shows / hides the body of in-game."),
            self.MaskingLineBtn: self.make_tooltip("Show / Hide Masking Line",
                                                   "It shows the masking line of the body.<br>"
                                                   "Based on the line, the body inside the costume show / hide."),

            # ── File import / export ─────────────────────────────
            self.tool.ImportOutfitBtn: self.make_tooltip("Import Outfit",
                                                         "Import the character outfit."),
            self.tool.CopySkinWeightBtn: self.make_tooltip("Copy Skin Weight",
                                                           "It allows the outfit to move along with the character.<br>"
                                                           "When moving, awkward shapes should be resolved through painting."),
            self.tool.ExportAssetBtn: self.make_tooltip("Export Asset",
                                                        "Export the outfit you are currently working<br>"
                                                        "on to inZOI as the appropriate fbx file."),

            # ── Body-weight radios ───────────────────────────────
            self.body_weight_0: self.make_tooltip("Body Weight 0%",
                                                  "For the skinning test,<br>"
                                                  "obesity can also import the body weight 0% of motions."),
            self.body_weight_50: self.make_tooltip("Body Weight 50%",
                                                   "For the skinning test,<br>"
                                                   "obesity can also import the body weight 50% of motions."),
            self.body_weight_100: self.make_tooltip("Body Weight 100%",
                                                    "For the skinning test,<br>"
                                                    "obesity can also import the body weight 0% of motions."),

            # ── Tutorial label ───────────────────────────────────
            self.tutorials_label: self.make_tooltip("Go To See Tutorials",
                                                    "When you click this label, you will be directed to a YouTube link<br>"
                                                    "that will tell you how to use the modkit plug-in.")
        }

        for widget, html in tips.items():
            if widget and html:
                widget.setToolTip(html.strip())

    # --------------------------------------------------------------
    def make_tooltip(self, title= "", description= "", img_path=None):
        """
        Construct a small HTML snippet with consistent Pretendard font
        styles.  `img_path` is optional.
        """
        tl = title.strip()
        ds = description.strip()
        parts = ["<div>"]

        if tl:
            parts.append(
                "<div style=\"font-family:'Pretendard';font-weight:700;"
                "font-size:18px;color:#676A7D;line-height:140%;margin:2px 2px;white-space:nowrap;\">"
                "{}</div>".format(tl)
            )
        if ds:
            parts.append(
                "<div style=\"font-family:'Pretendard';font-weight:500;"
                "font-size:14px;color:#676A7D;line-height:120%;margin:2px 2px;white-space:nowrap;\">"
                "{}</div>".format(ds)
            )
        if img_path:
            parts.append("<br><img src='{}' width='100'>".format(img_path))

        parts.append("</div>")
        return "\n".join(parts)

    # ───────────────────────── ui_setup() ──────────────────────────
    def ui_setup(self):
        """
        Assign icons and button styles that are not stored in the .ui file.
        """
        # Character import buttons
        self.tool.MaleBtn.setIcon(QtGui.QIcon(MaleIcon))
        self.tool.FemaleBtn.setIcon(QtGui.QIcon(FemaleIcon))
        self.tool.ChildBtn.setIcon(QtGui.QIcon(ChildIcon))

        # File I/O buttons
        self.tool.ImportOutfitBtn.setIcon(QtGui.QIcon(ImportIcon))
        self.tool.CopySkinWeightBtn.setIcon(QtGui.QIcon(CopyIcon))
        self.tool.ExportAssetBtn.setIcon(QtGui.QIcon(ExportIcon))

        # Animation buttons: map each to its specific icon
        animation_icons = {
            "Default": AnimIcon_Default_Pose,
            "Standing1": AnimIcon_Standing_1,
            "Standing2": AnimIcon_Standing_2,
            "Walking": AnimIcon_Walking,
            "Running": AnimIcon_Running,
            "PoseForPhoto": AnimIcon_Pose_For_Photo,
            "Dancing1": AnimIcon_Dancing_1,
            "Dancing3": AnimIcon_Dancing_3,
            "Sitting": AnimIcon_Sitting,
            "Confidently": AnimIcon_Confidently,
            "HandOnHip": AnimIcon_Hand_On_Hip,
        }
        for btn_name, icon_path in animation_icons.items():
            btn = self.tool.findChild(QtWidgets.QPushButton, btn_name)
            if not btn:
                continue
            btn.setIcon(QtGui.QIcon(icon_path))
            btn.setIconSize(QtCore.QSize(60, 60))
            btn.setStyleSheet(
                "QPushButton { text-align: left; padding-left: 7px; }"
            )

    # --------------------------------------------------------------
    def resizeEvent(self, event):
        """
        Override to enforce a constant aspect-ratio (portrait tablet
        layout).  If the user drags the frame, we snap either width or
        height so the ratio returns to `self.aspect_ratio`.
        """
        # Corrected to Python 2 compatible super() syntax
        super(intoZOI, self).resizeEvent(event)

        w, h = self.width(), self.height()
        # Added float() to ensure float division in Python 2
        ratio_now = float(w) / h
        if abs(ratio_now - self.aspect_ratio) < 1e-6:
            return  # already fine

        exp_h = int(round(w / self.aspect_ratio))
        exp_w = int(round(h * self.aspect_ratio))

        # pick which side the user *probably* intended to change
        if abs(w - self.initial_width) > abs(h - self.initial_height):
            # width change dominates -> clamp height
            if exp_h < self.minimumHeight():
                exp_h = self.minimumHeight()
                exp_w = int(exp_h * self.aspect_ratio)
            self.resize(w, exp_h)
        else:
            # height change dominates -> clamp width
            if exp_w < self.minimumWidth():
                exp_w = self.minimumWidth()
                exp_h = int(exp_w / self.aspect_ratio)
            self.resize(exp_w, h)

    # ─────────────────────── create_connections ────────────────────
    def create_connections(self):
        """
        Wire up signals/slots for controls that are not already
        connected in the .ui file.
        """
        self.setup_tutorials_label()
        self.setup_body_buttons()
        self.setup_import_outfit_btn()
        self.setup_copy_skin_weight_btn()
        self.setup_animation_buttons()
        self.setup_export_asset_btn()
        self.setup_optimize_skin_weight_btn()
        self.setup_clear_skin_weight_btn()

        # --------------------------------------------------------------

    def apply_stylesheet(self):
        """
        Load the global QSS file so every widget picks up consistent styling.
        """
        qss_path = UIDir_intoZOI_CSS

        if not os.path.exists(qss_path):
            cmds.warning("[intoZOI] QSS file not found: {}".format(qss_path))
            return

        try:
            with io.open(qss_path, "r", encoding="utf-8") as f:
                css = f.read()
            # Apply to this window (and descendants)
            self.setStyleSheet(css)
        except Exception as e:
            cmds.warning("[intoZOI] Failed to load CSS: {}".format(e))


    # ────────────────── Scene-inspection utilities ─────────────────
    def check_initial_conditions(self):
        """
        Determine whether a character (Male / Female / Child / Baby)
        is *already* present in the current scene.

        Strategy:
        1. Verify a “root” joint + BODY_* nodes exist.
        2. If animation keys exist, compare joint-to-joint distances
           against pre-baked JSON reference files.
        3. Otherwise compare static joint positions/orients.
        Returns the string character type or *None* if nothing matches.
        """
        root_joint = cmds.ls("root", type="joint")
        if not root_joint:
            return None

        if not any(cmds.objExists(n) for n in ["BODY_ONEMESH", "BODY_PARTS_LOD"]):
            return None

        anim_curves_present = bool(cmds.ls(type="animCurve"))
        current_time = cmds.currentTime(q=True)
        start_frame = self.get_start_frame()
        cmds.currentTime(start_frame)

        try:
            if anim_curves_present:
                ### EXPLAIN: Use distance-based fingerprint when the rig
                ###          is in motion (poses differ from bind pose).
                distances = self.calculate_all_distances(start_frame)
                if distances is None:
                    return None

                char_files = {
                    "Male": MaleDistanceData,
                    "Female": FemaleDistanceData,
                    "Child": ChildDistanceData,
                    "Baby": BabyDistanceData,
                }
                tol = 0.1
                for ctype, jfile in char_files.items():
                    if not os.path.exists(jfile):
                        continue
                    with open(jfile) as fh:
                        ref = json.load(fh)
                    if all(abs(distances[k] - ref.get(k, 999)) <= tol for k in distances):
                        self.character_type = ctype
                        return ctype
            else:
                ### EXPLAIN: No keyframes → probably bind pose; compare
                ###          each joint’s translate/orient to JSON.
                json_files = {
                    "Male": MaleJointData,
                    "Female": FemaleJointData,
                    "Child": ChildJointData,
                    "Baby": BabyJointData,
                }
                for ctype, jfile in json_files.items():
                    if not (jfile and os.path.exists(jfile)):
                        continue
                    with open(jfile) as fh:
                        ref = json.load(fh)

                    all_joints = cmds.listRelatives("root", ad=True, type="joint", f=False) or []
                    all_joints.append("root")

                    match = True
                    for j in all_joints:
                        if j not in ref:
                            match = False
                            break
                        # respect any keyed movement
                        has_t = cmds.keyframe("{}.translate".format(j), q=True, kc=True) > 0
                        has_or = cmds.keyframe("{}.jointOrient".format(j), q=True, kc=True) > 0

                        t_val = None
                        if not has_t:
                            t_val = [
                                cmds.getAttr("{}.translateX".format(j), t=start_frame),
                                cmds.getAttr("{}.translateY".format(j), t=start_frame),
                                cmds.getAttr("{}.translateZ".format(j), t=start_frame)
                            ]

                        or_val = cmds.getAttr("{}.jointOrient".format(j), t=start_frame)[0]

                        if t_val and not self.is_close(t_val, ref[j]["Translate"], 1e-2):
                            match = False
                            break
                        if not self.is_close(or_val, ref[j]["JointOrient"], 1e-2):
                            match = False
                            break

                    if match:
                        self.character_type = ctype
                        return ctype
        finally:
            cmds.currentTime(current_time)

        return None

    # --------------------------------------------------------------
    @staticmethod
    def is_close(lst1, lst2, tol):
        """Element-wise comparison with tolerance."""
        return len(lst1) == len(lst2) and all(abs(a - b) <= tol for a, b in zip(lst1, lst2))

    # ───────────────── Tutorials label / icon ─────────────────────
    def setup_tutorials_label(self):
        """
        Make the “Tutorials” text + icon clickable.  A single event
        filter handles both widgets so we don’t duplicate code.
        """
        self.tutorials_label = self.tool.findChild(QtWidgets.QLabel, "TutorialsLabel")
        self.tutorials_icon = self.tool.findChild(QtWidgets.QLabel, "TutorialsIconLabel")

        for w in (self.tutorials_label, self.tutorials_icon):
            if w:
                w.installEventFilter(self)
                w.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))

        # --------------------------------------------------------------

    def eventFilter(self, obj, event):
        """
        • Opens YouTube tutorial when the label/icon is clicked.
        • Keeps the overlay widget sized correctly if the viewport
          is resized while the splash is visible.
        """
        if obj in (self.tutorials_label, self.tutorials_icon):
            if event.type() == QtCore.QEvent.MouseButtonPress:
                self.open_tutorial_url()
                return True

        # Resize-tracking for overlay splash
        if self.overlay_widget and obj == self.overlay_widget.parent():
            if event.type() == QtCore.QEvent.Resize:
                self.overlay_widget.setGeometry(0, 0, obj.width(), obj.height())
                self.overlay_widget.update()

        return QtWidgets.QWidget.eventFilter(self, obj, event)

        # --------------------------------------------------------------

    def open_tutorial_url(self):
        """Launch default browser to the official tutorial playlist."""
        webbrowser.open("https://www.youtube.com/@PlayinZOI")

        # ───────────── Character body-type import buttons ─────────────

    def setup_body_buttons(self):
        """
        Map button clicks → `import_body_fbx()` with the matching
        constant defined in Dir/__init__.py.
        """
        mapping = [
            ("MaleBtn", "MaleBody"),
            ("FemaleBtn", "FemaleBody"),
            ("ChildBtn", "ChildBody"),
            ("BabyBtn", "BabyBody"),
        ]
        for btn_name, body_var in mapping:
            btn = self.tool.findChild(QtWidgets.QPushButton, btn_name)
            if btn:
                btn.clicked.connect(functools.partial(self.import_body_fbx, body_var))

        # --------------------------------------------------------------

    def prompt_save_and_clear(self):
        """
        Ask the user how to handle the current Maya scene before importing:

          • Save         → save current scene, then clear
          • Don't Save   → clear without saving
          • Keep Scene   → leave scene as is
          • Cancel       → abort the whole operation

        Returns one of: "save_and_clear", "no_save_and_clear", "keep_and_import", "cancel"
        """
        # 1) Shared stylesheet (copied from Blender for consistency)
        common_css = """
            QDialog               { background-color: #F3F8FD; }
            QLabel                {
                font-family:'Pretendard',sans-serif;
                font-weight:700;
                font-size:16px;
                color = None
                padding-top:20px; padding-bottom:20px;
                qproperty-alignment:'AlignCenter';
            }
            QDialogButtonBox      { qproperty-centerButtons:true; }
            QDialogButtonBox QPushButton {
                font-family:'Pretendard',sans-serif;
                height = None
            }
        """

        # 2) Build the message box
        msg = QtWidgets.QMessageBox(self)
        msg.setIcon(QtWidgets.QMessageBox.Warning)
        msg.setWindowTitle("Save changes?")
        msg.setText(
            "Do you want to save the current file before importing?\n"
            "Importing a new character will clear the existing scene."
        )
        msg.setStyleSheet(common_css)

        # 3) Add buttons in this exact order
        save_btn = msg.addButton("Save", QtWidgets.QMessageBox.AcceptRole)
        nosave_btn = msg.addButton("Don't Save", QtWidgets.QMessageBox.DestructiveRole)
        keep_btn = msg.addButton("Keep Scene", QtWidgets.QMessageBox.ActionRole)
        cancel_btn = msg.addButton("Cancel", QtWidgets.QMessageBox.RejectRole)

        # 4) Prevent clicking “X” from defaulting to “Keep Scene”
        msg.setDefaultButton(None)

        # 5) Show dialog and wait
        msg.exec_()
        clicked = msg.clickedButton()

        # 6) Map result to our return values
        if clicked is None or clicked is cancel_btn:
            return "cancel"
        if clicked is save_btn:
            return "save_and_clear"
        if clicked is nosave_btn:
            return "no_save_and_clear"
        # keep_btn
        return "keep_and_import"

    def import_body_fbx(self, body_var_name):
        """
        1) Ask via prompt_save_and_clear()
        2) Perform save/new or new-only or keep
        3) Import the FBX into the scene
        4) Record which character was loaded
        """
        # 1) Ask the user what to do with the existing scene
        choice = self.prompt_save_and_clear()
        if choice == "cancel":
            # User aborted → stop here
            return

        # 2) Handle each choice
        if choice == "save_and_clear":
            # 2a) If scene already has a filename, just save
            current_file = cmds.file(query=True, sceneName=True)
            if current_file:
                cmds.file(save=True)
            else:
                # Otherwise, ask for a path
                fd = QtWidgets.QFileDialog(self)
                fd.setWindowTitle("Save Maya File")
                fd.setAcceptMode(QtWidgets.QFileDialog.AcceptSave)
                fd.setNameFilter("Maya Binary (*.mb);;Maya ASCII (*.ma)")
                if not fd.exec_():
                    return  # user canceled save
                save_path = fd.selectedFiles()[0]
                # Rename & save based on extension
                cmds.file(rename=save_path)
                if save_path.lower().endswith(".ma"):
                    cmds.file(save=True, type="mayaAscii")
                else:
                    if not save_path.lower().endswith(".mb"):
                        save_path += ".mb"
                        cmds.file(rename=save_path)
                    cmds.file(save=True, type="mayaBinary")
            # Now clear scene
            cmds.file(new=True, force=True)
            self.loaded_character_types.clear()

        elif choice == "no_save_and_clear":
            # 2b) Clear without saving
            cmds.file(new=True, force=True)
            self.loaded_character_types.clear()

        # "keep_and_import" → do nothing to the scene

        # 3) Resolve the FBX file path
        fbx_path = globals().get(body_var_name)
        if not fbx_path or not os.path.exists(fbx_path):
            cmds.warning("[intoZOI] FBX not found: {}".format(fbx_path))
            return

        # 4) Import the FBX
        before = set(cmds.ls(assemblies=True))
        self.import_fbx_file(fbx_path)
        after = set(cmds.ls(assemblies=True))

        # 5) Map the variable name to a friendly type and store it
        ctype = {
            "MaleBody": "Male",
            "FemaleBody": "Female",
            "ChildBody": "Child",
            "BabyBody": "Baby",
        }.get(body_var_name)
        self.character_type = ctype

    # ───────────────────── Outfit import button ───────────────────

    def setup_import_outfit_btn(self):
        btn = self.tool.findChild(QtWidgets.QPushButton, "ImportOutfitBtn")
        if btn:
            btn.clicked.connect(self.import_outfit_fbx)

        # --------------------------------------------------------------

    def import_outfit_fbx(self):
        """
        Let the user pick one or more FBX outfit files.
        Newly imported top-level nodes are grouped under “MOD”.
        """
        user_doc = os.path.join(
            os.path.expanduser("~"),
            "Documents", "inZOI", "ModKit", "GameResource"
        ).replace("\\", "/")

        dlg = QtWidgets.QFileDialog(
            self,
            "Select outfit FBX",
            user_doc,
            "Autodesk FBX (*.fbx)"
        )
        dlg.setFileMode(QtWidgets.QFileDialog.ExistingFiles)
        if dlg.exec_():
            for fbx in dlg.selectedFiles():
                if not os.path.exists(fbx):
                    continue

                before = set(cmds.ls(assemblies=True))
                self.import_fbx_file(fbx)
                after = set(cmds.ls(assemblies=True))

                new_objs = list(after - before)
                if new_objs:
                    if not cmds.objExists("MOD"):
                        cmds.group(empty=True, name="MOD")
                    cmds.parent(new_objs, "MOD")

        # ─────────────────────── FBX import core ──────────────────────

    def import_fbx_file(self, fbx_path, use_overlay=True):
        """
        Core FBX importer that:
        1. Ensures `fbxmaya` plug-in is loaded.
        2. Applies import preset.
        3. Shows splash overlay, suspends refresh, imports.
        4. Cleans up blend-shape targets.
        """
        mel.eval("FBXImportShowUI -v false")

        # Make sure the FBX plug-in is active.
        if not cmds.pluginInfo("fbxmaya", q=True, loaded=True):
            try:
                cmds.loadPlugin("fbxmaya")
            except Exception as e:
                cmds.warning("[intoZOI] Cannot load fbxmaya: {}".format(e))
                return

        # Reset all options, then restore the project preset.
        mel.eval("FBXResetImport()")
        if not os.path.exists(FBXImportPreset):
            cmds.warning("[intoZOI] Import preset not found.")
            return
        preset_posix = FBXImportPreset.replace("\\", "/")
        mel.eval('FBXLoadImportPresetFile -f "{}"'.format(preset_posix))

        # ✨ NEW ✨  →  ensure “no specific take” is selected
        mel.eval('FBXImportSetTake -takeIndex -1')

        cmds.refresh(suspend=True)
        if use_overlay:
            self.show_overlay_image()
        try:
            pass  # TODO: implement FBX import error handling
        finally:
            if use_overlay:
                self.hide_overlay_image()

        try:
            fbx_posix = fbx_path.replace("\\", "/")
            mel.eval('FBXImport -f "{}"'.format(fbx_posix))
            self.delete_blendshape_targets()
        except Exception as e:
            cmds.warning("[intoZOI] FBX import failed: {}".format(e))
        finally:
            self.hide_overlay_image()
            cmds.refresh(suspend=False)

            # ✨ NEW ✨  →  restore default state for drag-and-drop
            mel.eval("FBXResetImport()")

    # ───────────────────────────────────────────────────────────────
    # (Methods for show_overlay_image, hide_overlay_image,
    #  delete_blendshape_targets, setup_copy_skin_weight_btn, …,
    #  continue exactly as in the original Korean source, but already
    #  translated in subsequent parts.)

    # ───────────────────── View-port splash helpers ───────────────
    def show_overlay_image(self):
        """
        Display a full-screen black overlay (plus splash image) over
        the active modelPanel while long operations run.
        """
        if self.overlay_widget and isValid(self.overlay_widget) is False:
            return

        view = omui.M3dView.active3dView()
        vp_ptr = view.widget()
        if vp_ptr is None:
            print("[intoZOI] No active 3D view-port.")
            return

        vp_widget = wrapInstance(int(vp_ptr), QtWidgets.QWidget)

        image_path = UIDir_intoZOI_OverlayImage
        if not os.path.exists(image_path):
            print("[intoZOI] Overlay image not found: {}".format(image_path))
            return

        self.overlay_widget = OverlayWidget(parent=vp_widget,
                                            image_path=image_path)
        self.overlay_widget.setGeometry(0, 0,
                                        vp_widget.width(),
                                        vp_widget.height())
        self.overlay_widget.raise_()
        vp_widget.installEventFilter(self)
        self.overlay_widget.show()

    # --------------------------------------------------------------
    def hide_overlay_image(self):
        """Remove the overlay widget and free resources."""
        if self.overlay_widget:
            parent_widget = self.overlay_widget.parent()
            if parent_widget:
                parent_widget.removeEventFilter(self)
            self.overlay_widget.deleteLater()
            self.overlay_widget = None

    # ───────────────────── Blend-shape cleanup ────────────────────
    def delete_blendshape_targets(self):
        """Remove orphan blend-shape target meshes from the scene."""
        try:
            for bs in cmds.ls(type="blendShape"):
                targets = cmds.blendShape(bs, q=True, target=True) or []
                # target list returns [mesh, index, mesh, index, …]
                for tgt in targets[::2]:
                    if cmds.objExists(tgt):
                        cmds.delete(tgt)
        except Exception as e:
            cmds.warning("[intoZOI] Blend-shape cleanup failed: {}".format(e))

    # ──────────────────── Skin-weight copy button ─────────────────
    def setup_copy_skin_weight_btn(self):
        btn = self.tool.findChild(QtWidgets.QPushButton, "CopySkinWeightBtn")
        if btn:
            btn.clicked.connect(self.copy_skin_weight)

    # --------------------------------------------------------------
    def copy_skin_weight(self):
        """
        Copy skinCluster weights from BODY_ONEMESH to user-selected meshes under 'MOD',
        showing a SelectionDialog and aborting on cancel or empty selection.
        """
        source_node = "BODY_ONEMESH"
        target_group = "MOD"

        # 1) Find and drill into the source mesh transform
        src_nodes = cmds.ls(source_node, long=True)
        if not src_nodes:
            cmds.warning("[intoZOI] Source node '{}' not found.".format(source_node))
            return
        descendants = cmds.listRelatives(src_nodes[0],
                                         allDescendents=True,
                                         type='transform',
                                         fullPath=True) or []
        if not descendants:
            cmds.warning("[intoZOI] No mesh transform found under '{}'.".format(source_node))
            return
        src_transform = descendants[0]

        # 2) Get its shape and skinCluster
        shape_nodes = cmds.listRelatives(src_transform,
                                         shapes=True,
                                         fullPath=True) or []
        if not shape_nodes:
            cmds.warning("[intoZOI] No shape node found under '{}'.".format(src_transform))
            return
        src_shape = shape_nodes[0]

        skin_clusters = cmds.ls(cmds.listHistory(src_shape),
                                type='skinCluster') or []
        if not skin_clusters:
            cmds.warning("[intoZOI] '{}' is not skinned; bind skinCluster first.".format(src_shape))
            return
        src_skin = skin_clusters[0]

        # 3) Read source skinCluster settings
        joints = cmds.skinCluster(src_skin, query=True, inf=True)
        max_infs = cmds.skinCluster(src_skin, query=True, maximumInfluences=True)
        maintain_max = cmds.getAttr("{}.maintainMaxInfluences".format(src_skin))

        # 4) Gather candidate meshes under 'MOD'
        tgt_nodes = cmds.ls(target_group, long=True)
        if not tgt_nodes:
            cmds.warning("[intoZOI] Target group '{}' not found.".format(target_group))
            return
        candidates = cmds.listRelatives(tgt_nodes[0],
                                        children=True,
                                        type='transform') or []
        if not candidates:
            cmds.warning("[intoZOI] No mesh transforms under '{}'.".format(target_group))
            return

        # 5) Show the selection dialog
        dialog = SelectionDialog(candidates, parent=self)
        dialog.setWindowTitle("Select Meshes to Copy Skin Weights")
        if dialog.exec_() != QtWidgets.QDialog.Accepted:
            cmds.warning("[intoZOI] Skin weight copy canceled by user.")
            return

        selected_names = [item.text() for item in dialog.list_widget.selectedItems()]
        if not selected_names:
            cmds.warning("[intoZOI] No meshes selected; aborting.")
            return

        # Resolve to absolute DAG paths
        targets = []
        for name in selected_names:
            for full in cmds.ls(name, long=True) or []:
                targets.append(full)

        # 6) Highlight all selected meshes *after* dialog closes
        #    using deferred calls so Maya UI can update properly.
        cmds.evalDeferred(lambda: cmds.select(targets, r=True), lowestPriority=True)
        cmds.evalDeferred(lambda: cmds.refresh(), lowestPriority=True)

        # 7) Optional: backup & remove existing animation curves
        anim_curves = cmds.ls(type="animCurve") or []
        if anim_curves:
            self.loading_overlay_active = True
            QtWidgets.QApplication.processEvents()
            self.save_animation_data()
            self.remove_animation_keys()

        # 8) For each selected mesh: unbind, rebind & copy weights
        for tgt in targets:
            shapes = cmds.listRelatives(tgt, shapes=True, fullPath=True) or []
            if not shapes:
                continue

            # Unbind any old skinClusters
            old = [n for n in cmds.ls(cmds.listHistory(shapes[0]), type='skinCluster')]
            for oc in old:
                cmds.skinCluster(oc, edit=True, unbind=True)

            # Create new skinCluster
            new_skin = cmds.skinCluster(
                joints, tgt,
                bm=0, sm=0, nw=1,
                mi=max_infs, dr=4.5,
                tsb=True, omi=False
            )[0]
            cmds.setAttr("{}.maintainMaxInfluences".format(new_skin), maintain_max)

            # Copy the weights
            cmds.copySkinWeights(
                sourceSkin=src_skin,
                destinationSkin=new_skin,
                noMirror=True,
                surfaceAssociation="closestPoint",
                influenceAssociation="oneToOne"
            )

        # 9) Select only the first mesh for painting, launch tool & Tool Settings
        first = targets[0]
        cmds.evalDeferred(lambda: cmds.select(first, r=True), lowestPriority=True)
        mel.eval("ArtPaintSkinWeightsTool;")
        cmds.evalDeferred(lambda: (
            mel.eval("ToolSettingsWindow;")
            if not cmds.control('ToolSettings', q=True, exists=True)
            else cmds.control('ToolSettings', edit=True, visible=True)
        ), lowestPriority=True)

        # 10) Restore animation if backed up
        if anim_curves:
            self.restore_animation_data()
            self.loading_overlay_active = False

        cmds.select(clear=True)
        print("[intoZOI] Skin-weight copy complete.")

    # --------------------------------------------------------------

    def setup_optimize_skin_weight_btn(self):
        """
        Find the button named 'OptimizeSkinWeightBtn' in the UI
        and connect its clicked signal to our optimize method.
        """
        # Look for the QPushButton with objectName "OptimizeSkinWeightBtn"
        btn = self.tool.findChild(QtWidgets.QPushButton, "OptimizeSkinWeightBtn")
        if btn:
            # When the button is clicked, call optimize_skin_weights()
            btn.clicked.connect(self.optimize_skin_weights)

    def optimize_skin_weights(self):
        """
        Let the user pick one mesh under the 'MOD' group,
        then run Maya MEL commands to:
          1. Prune all skinCluster weights that are exactly zero.
          2. Remove any now-unused influences (joints).
        All wrapped in an undo chunk so the user can undo in one step.
        """
        # 1) Get the transform node named "MOD"
        mods = cmds.ls("MOD", long=True)
        if not mods:
            cmds.warning("[intoZOI] 'MOD' group not found.")
            return

        # 2) List child meshes (transforms) under MOD
        candidates = cmds.listRelatives(mods[0], children=True, type='transform') or []
        if not candidates:
            cmds.warning("[intoZOI] No meshes found under 'MOD'.")
            return

        # 3) Show a simple selection dialog to pick one mesh
        dialog = SelectionDialog(candidates, parent=self)
        dialog.setWindowTitle("Select Mesh to Optimize Skin Weights")
        if dialog.exec_() != QtWidgets.QDialog.Accepted:
            # User cancelled the dialog
            return
        selected = [item.text() for item in dialog.list_widget.selectedItems()]
        if not selected:
            cmds.warning("[intoZOI] No mesh selected; aborting.")
            return
        mesh = selected[0]

        # 4) Find the shape node of that mesh
        shapes = cmds.listRelatives(mesh, shapes=True, fullPath=True) or []
        if not shapes:
            cmds.warning("[intoZOI] No shape node under '{}'.".format(mesh))
            return

        # 5) Find the skinCluster in the history of the shape
        history = cmds.listHistory(shapes[0])
        skin_clusters = cmds.ls(history, type='skinCluster') or []
        if not skin_clusters:
            cmds.warning("[intoZOI] '{}' has no skinCluster.".format(mesh))
            return
        skin_cluster = skin_clusters[0]

        # 6) Perform the prune and cleanup inside an undo chunk
        try:
            cmds.undoInfo(openChunk=True)
            # ensure the skin shape is selected, not just its transform
            cmds.select(shapes[0], r=True)
            # prune zero weights and then remove unused influences
            mel.eval('doPruneSkinClusterWeightsArgList 1 {"0.01"};')
            mel.eval('removeUnusedInfluences;')
        finally:
            cmds.undoInfo(closeChunk=True)
            cmds.select(clear=True)

        # 7) Notify the user in the script editor
        print("[intoZOI] Optimized skin weights on '{}'.".format(mesh))

    # --------------------------------------------------------------

    def setup_clear_skin_weight_btn(self):
        """
        Find the QPushButton named 'ClearSkinWeightBtn' in the UI,
        give it a tooltip, and connect its click signal to clear_skin_weights().
        """
        btn = self.tool.findChild(QtWidgets.QPushButton, "ClearSkinWeightBtn")
        if not btn:
            cmds.warning("[intoZOI] Could not find 'ClearSkinWeightBtn'.")
            return

        btn.clicked.connect(self.clear_skin_weights)

    def clear_skin_weights(self):
        """
        1. Immediately clear the current selection (to exit any active tool
           context and prevent UI hangs).
        2. Let the user pick one mesh under the 'MOD' group via SelectionDialog.
        3. Zero out any skinCluster envelope(s) on that mesh to preserve shape.
        4. Unbind the skinCluster (removing all skin weights) via cmds.skinCluster(edit=True, unbind=True).
        5. Unlock, make keyable, and show all translate/rotate/scale channels on the mesh.
        All wrapped in a single undo chunk for one-step undo.
        """
        # 1) Deselect everything right away to avoid Paint Skin Weights context locking
        cmds.select(clear=True)

        # 2) Verify 'MOD' exists and list its child meshes
        if not cmds.objExists("MOD"):
            cmds.warning("[intoZOI] 'MOD' group not found.")
            return
        candidates = cmds.listRelatives("MOD", children=True, type="transform") or []
        if not candidates:
            cmds.warning("[intoZOI] No meshes found under 'MOD'.")
            return

        # 3) Show SelectionDialog so the user picks one mesh
        dialog = SelectionDialog(candidates, parent=self)
        dialog.setWindowTitle("Select Mesh to Clear Skin Weights")
        if dialog.exec_() != QtWidgets.QDialog.Accepted:
            return
        sel_items = [item.text() for item in dialog.list_widget.selectedItems()]
        if not sel_items:
            cmds.warning("[intoZOI] No mesh selected; aborting.")
            return
        mesh = sel_items[0]

        # Begin undo chunk so all operations can be undone in one step
        cmds.undoInfo(openChunk=True)
        try:
            # 4) Zero envelope on any skinClusters to prevent deformation
            shapes = cmds.listRelatives(mesh, shapes=True, fullPath=True) or []
            for shape in shapes:
                history = cmds.listHistory(shape) or []
                for sc in cmds.ls(history, type='skinCluster') or []:
                    try:
                        cmds.setAttr("{}.envelope".format(sc), 0)
                    except Exception:
                        cmds.warning("[intoZOI] Could not zero envelope on '{}'.".format(sc))

            # 5) Unbind the skinCluster(s) to remove all skin weights
            try:
                cmds.skinCluster(mesh, edit=True, unbind=True)
            except Exception:
                cmds.warning("[intoZOI] Failed to unbind skinCluster on '{}'.".format(mesh))

            # 6) Unlock/keyable each transform channel via MEL
            for channel in ["tx", "ty", "tz", "rx", "ry", "rz", "sx", "sy", "sz"]:
                cmds.select(mesh, r=True)  # ensure MEL targets this mesh
                mel.eval('CBunlockAttr "{}.{channel}";'.format(mesh))
        finally:
            # Close the undo chunk and clear selection
            cmds.undoInfo(closeChunk=True)
            cmds.select(clear=True)

        # 7) Confirmation message
        print("[intoZOI] Cleared skin weights and unlocked channels on '{}'.".format(mesh))

    # ───────────────────── Animation buttons ──────────────────────
    def setup_animation_buttons(self):
        mapping = [
            (self.default_btn, "Init"),
            (self.standing1_btn, "Standing_1"),
            (self.standing2_btn, "Standing_2"),
            (self.walking_btn, "Walking"),
            (self.running_btn, "Running"),
            (self.poseforphoto_btn, "Pose_For_Photo"),
            (self.dancing1_btn, "Dancing_1"),
            (self.dancing3_btn, "Dancing_3"),
            (self.sitting_btn, "Sitting"),
            (self.confidently_btn, "Confidently"),
            (self.handonhip_btn, "Hand_On_Hip"),
        ]
        for btn, key in mapping:
            if btn:
                btn.clicked.connect(functools.partial(self.import_animation, key))

    # --------------------------------------------------------------
    def import_animation(self, anim_key):
        """
        Removes existing keys, then imports the requested canned
        animation or bind-pose FBX, adjusting time-slider range.
        """
        ctype = self.character_type or self.check_initial_conditions()
        if not ctype:
            return

        fat_dir = self.get_selected_body_weight()
        base_dir, anim_prefix = {
            "Male": (TestAnimDir_M, TestAnim_M),
            "Female": (TestAnimDir_F, TestAnim_F),
            "Child": (TestAnimDir_C, TestAnim_C),
            "Baby": (TestAnimDir_B, TestAnim_B),
        }[ctype]

        if anim_key == "Default":
            fbx_file = {
                "Male": MaleBodyBones,
                "Female": FemaleBodyBones,
                "Child": ChildBodyBones,
                "Baby": BabyBodyBones,
            }[ctype]
        else:
            fname = {
                "Init": Init,
                "Standing_1": Standing_1,
                "Standing_2": Standing_2,
                "Walking": Walking,
                "Running": Running,
                "Pose_For_Photo": Pose_For_Photo,
                "Dancing_1": Dancing_1,
                "Dancing_3": Dancing_3,
                "Sitting": Sitting,
                "Confidently": Confidently,
                "Hand_On_Hip": Hand_On_Hip,
            }[anim_key]
            fbx_file = base_dir + fat_dir + anim_prefix + fname

        if not os.path.exists(fbx_file):
            cmds.warning("[intoZOI] Animation FBX not found: {}".format(fbx_file))
            return

        self.set_frame_rate_to_30fps()
        self.remove_animation_keys()
        self.import_fbx_file(fbx_file)

        # clean up IK helpers & PSD containers
        for j in ("ik_foot_root", "ik_hand_root"):
            if cmds.objExists(j):
                cmds.delete(cmds.listRelatives(j, ad=True, f=True) + [j])

        pattern = re.compile(r"^PSD\d+$")
        for c in cmds.ls(type="container") or []:
            if pattern.match(c):
                cmds.delete(c)

        self.adjust_time_slider_range()

    # ─────────────────────── Helper functions ─────────────────────
    def get_selected_body_weight(self):
        if self.body_weight_0.isChecked():
            return Fat0
        if self.body_weight_50.isChecked():
            return Fat50
        if self.body_weight_100.isChecked():
            return Fat100
        return Fat0

    def adjust_time_slider_range(self):
        """
        Adjusts the Maya time slider to match the maximum keyframe value
        among all animation curves in the scene.
        """
        anim_curves = cmds.ls(type='animCurve')
        if not anim_curves:
            # # No animation curves.
            # print("No animation curves.")
            return

        max_frame = None
        for curve in anim_curves:
            key_frames = cmds.keyframe(curve, query=True, timeChange=True)
            if key_frames:
                curve_max = max(key_frames)
                if max_frame is None or curve_max > max_frame:
                    max_frame = curve_max

        if max_frame is not None:
            cmds.playbackOptions(maxTime=max_frame)
            # # Set time slider maximum frame to {max_frame}.
            # print(f"Set time slider maximum frame to {max_frame}.")
        else:
            # # No animation keyframes found.
            # print("No animation keyframes found.")
            pass

    def get_start_frame(self):
        """
        Determines the start frame for animation by finding the minimum keyframe among all animation curves.
        Returns the frame immediately before the first keyframe.
        """
        anim_curves = cmds.ls(type='animCurve')
        if not anim_curves:
            return cmds.currentTime(query=True)

        min_frame = None
        for curve in anim_curves:
            key_frames = cmds.keyframe(curve, query=True, timeChange=True)
            if key_frames:
                curve_min = min(key_frames)
                if min_frame is None or curve_min < min_frame:
                    min_frame = curve_min

        if min_frame is not None:
            return min_frame - 1
        else:
            return cmds.currentTime(query=True)

    def set_frame_rate_to_30fps(self):
        """
        Sets the Maya scene's frame rate to 30fps (NTSC).
        """
        self.previous_time_unit = cmds.currentUnit(query=True, time=True)
        cmds.currentUnit(time='ntsc')
        # # Frame rate changed from {self.previous_time_unit} to 30fps (ntsc).
        # print(f"Frame rate changed from {self.previous_time_unit} to 30fps (ntsc).")

    def get_joint_world_position(self, joint_name, time):
        """
        Retrieves the world position of a joint at a given time.
        """
        world_matrix = cmds.getAttr('{}.worldMatrix[0]'.format(joint_name), time=time)
        position = [world_matrix[12], world_matrix[13], world_matrix[14]]
        return position

    def calculate_distance(self, joint1, joint2, time):
        """
        Calculates the Euclidean distance between two joints at a specific time.
        """
        pos1 = self.get_joint_world_position(joint1, time)
        pos2 = self.get_joint_world_position(joint2, time)
        distance = ((pos1[0] - pos2[0]) ** 2 +
                    (pos1[1] - pos2[1]) ** 2 +
                    (pos1[2] - pos2[2]) ** 2) ** 0.5
        return distance

    def calculate_all_distances(self, time):
        """
        Calculates specific distances between pairs of joints needed for character type determination.
        Returns a dictionary of distances rounded to three decimal places.
        """
        required_joints = ['clavicle_l', 'upperarm_l', 'pelvis', 'thigh_l',
                           'clavicle_r', 'upperarm_r', 'thigh_r']
        for joint in required_joints:
            if not cmds.objExists(joint):
                # # Joint '{joint}' does not exist.
                # print(f"Joint '{joint}' does not exist.")
                return None

        distances = {}
        distances['clavicle_l_to_upperarm_l'] = self.calculate_distance('clavicle_l', 'upperarm_l', time)
        distances['pelvis_to_thigh_l'] = self.calculate_distance('pelvis', 'thigh_l', time)
        distances['clavicle_r_to_upperarm_r'] = self.calculate_distance('clavicle_r', 'upperarm_r', time)
        distances['pelvis_to_thigh_r'] = self.calculate_distance('pelvis', 'thigh_r', time)

        for key in distances:
            distances[key] = round(distances[key], 3)

        return distances

    def setup_export_asset_btn(self):
        """
        Sets up the ExportAsset button and connects it to the asset export function.
        """
        export_asset_btn = self.tool.findChild(QtWidgets.QPushButton, 'ExportAssetBtn')
        if export_asset_btn:
            export_asset_btn.clicked.connect(self.export_assets)
        else:
            # # ExportAssetBtn button not found.
            # print("ExportAssetBtn button not found.")
            pass

    def export_assets(self):
        """
        Handles the asset export process:
        1. Prompts the user to select an export directory.
        2. Lists available meshes under the MOD node for selection.
        3. Exports the selected meshes as FBX files.
        """
        if not hasattr(self, 'character_type') or not self.character_type:
            character_type = self.check_initial_conditions()
            if not character_type:
                # # Could not determine character type.
                print("Could not determine character type.")
                return
        else:
            character_type = self.character_type

        export_dir = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Export Directory")
        if not export_dir:
            # # No export directory selected.
            # print("No export directory selected.")
            return

        export_dir = os.path.normpath(export_dir)

        mod_node = 'MOD'
        if not cmds.objExists(mod_node):
            # # 'MOD' node does not exist.
            # print("'MOD' node does not exist.")
            return

        child_nodes = cmds.listRelatives(mod_node, children=True, type='transform', fullPath=False) or []
        if not child_nodes:
            # # 'MOD' node has no child nodes.
            # print("'MOD' node has no child nodes.")
            return

        selection_dialog = SelectionDialog(child_nodes, parent=self)
        selection_dialog.setModal(True)

        if selection_dialog.exec_() == QtWidgets.QDialog.Accepted:
            selected_items = selection_dialog.list_widget.selectedItems()
            if not selected_items:
                # # No meshes selected.
                # print("No meshes selected.")
                return
            selected_nodes = [item.text() for item in selected_items]
        else:
            # # Operation canceled.
            # print("Operation canceled.")
            return

        self.loading_overlay_active = True
        self.show_overlay_image()
        QtWidgets.QApplication.processEvents()

        self.perform_export(selected_nodes, export_dir)

        self.hide_overlay_image()
        self.loading_overlay_active = False

    def perform_export(self, selected_nodes, export_dir):
        """
        Performs the export process for the selected meshes:
        - Backs up and then replaces meshes.
        - Copies skin weights as needed.
        - Exports each mesh as an FBX file.
        Finally, restores animation data.
        """
        export_dir = os.path.normpath(export_dir)
        character_type = self.character_type

        body_bones_files = {
            'Male': MaleBodyBones,
            'Female': FemaleBodyBones,
            'Child': ChildBodyBones,
            'Baby': BabyBodyBones
        }

        bones_fbx_file = body_bones_files.get(character_type)
        if not bones_fbx_file or not os.path.exists(bones_fbx_file):
            # # Cannot find FBX file for '{character_type}': {bones_fbx_file}
            # print(f"Cannot find FBX file for '{character_type}': {bones_fbx_file}")
            return

        self.save_animation_data()
        self.remove_animation_keys()

        if not hasattr(self, 'bones_imported') or not self.bones_imported:
            self.import_fbx_file(bones_fbx_file, use_overlay=False)
            self.bones_imported = True

        exported_files = []

        for node in selected_nodes:
            if not cmds.objExists(node):
                # # '{node}' node does not exist.
                # print(f"'{node}' node does not exist.")
                continue

            original_name = node
            duplicate_name = cmds.duplicate(node, name='Temp_' + node)[0]
            export_name = "Export_" + original_name
            cmds.rename(node, export_name)
            cmds.rename(duplicate_name, original_name)

            if self.is_skinned(export_name):
                # Export_Dress_or 에 skinCluster가 있다면…
                self.copy_skin_weights(export_name, original_name)
            else:
                # 없다면 BODY_ONEMESH에서 복사
                self.copy_skin_weights_from_body(original_name)

            export_file = os.path.join(export_dir, original_name + '.fbx')
            self.export_fbx(export_file, [original_name])
            cmds.select(clear=True)
            cmds.delete(original_name)
            cmds.rename(export_name, original_name)
            # # '{original_name}' mesh exported to '{export_file}'.
            # print(f"'{original_name}' mesh exported to '{export_file}'.")
            exported_files.append((original_name, export_file))

        self.restore_animation_data()
        # # All mesh export operations completed.
        # print("All mesh export operations completed.")
        self.show_export_results(exported_files)

    def show_export_results(self, exported_files):
        """
        Displays a dialog showing the paths of the successfully exported FBX files.
        """
        if not exported_files:
            QtWidgets.QMessageBox.information(self, "Export Results", "No files were exported.")
            return

        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle("Export Results")
        dialog.setStyleSheet("""
            QDialog {
                background-color: #F3F8FD;
            }
            QLabel {
                color = None
            }
            QPushButton {
                height = None
                min-width: 100px;
            }
        """)

        layout = QtWidgets.QVBoxLayout(dialog)
        layout.setContentsMargins(10, 10, 10, 10)

        info_label = QtWidgets.QLabel("The following FBX files were successfully exported:")
        layout.addWidget(info_label)

        for name, path in exported_files:
            file_label = QtWidgets.QLabel("- {}".format(path))
            layout.addWidget(file_label)

        ok_button = QtWidgets.QPushButton("OK")
        ok_button.setMinimumHeight(45)
        ok_button.setMinimumWidth(150)
        ok_button.clicked.connect(dialog.accept)

        button_layout = QtWidgets.QHBoxLayout()
        button_layout.setSpacing(14)
        button_layout.addStretch()
        button_layout.addWidget(ok_button)
        button_layout.addStretch()
        layout.addLayout(button_layout)
        dialog.adjustSize()

        screen_geometry = QtWidgets.QApplication.desktop().availableGeometry(dialog)
        max_width = screen_geometry.width() * 0.8
        max_height = screen_geometry.height() * 0.8
        dialog.setMaximumSize(max_width, max_height)

        if dialog.width() > max_width or dialog.height() > max_height:
            scroll_area = QtWidgets.QScrollArea()
            scroll_area.setWidgetResizable(True)
            content_widget = QtWidgets.QWidget()
            content_layout = QtWidgets.QVBoxLayout(content_widget)
            for i in reversed(range(layout.count() - 1)):
                item = layout.takeAt(i)
                widget = item.widget()
                if widget:
                    content_layout.addWidget(widget)
            scroll_area.setWidget(content_widget)
            layout.insertWidget(0, scroll_area)
            dialog.resize(max_width, max_height)

        dialog.exec_()

    def is_skinned(self, mesh_name):
        """
        Check if the specified mesh transform has any skinCluster applied.

        This function:
        1. Retrieves all shape nodes under the transform (including any Orig shapes).
        2. For each shape, checks for direct skinCluster connections on that shape node.
        3. Returns True if any shape has a skinCluster connection, False otherwise.

        This method avoids ignoring intermediate or renamed shapes by including all shape nodes.
        """
        # Get all shape nodes under the transform, including intermediate and Orig shapes
        shapes = cmds.listRelatives(mesh_name, shapes=True, fullPath=True) or []
        for shape in shapes:
            # List skinCluster nodes directly connected to this shape node
            skin_clusters = cmds.listConnections(shape, type='skinCluster', source=True) or []
            if skin_clusters:
                return True
        return False

    def copy_skin_weights(self, source_mesh, target_mesh):
        """
        Copies skin weights from the source mesh to the target mesh.
        """
        if not self.is_skinned(target_mesh):
            self.copy_skin_weights_from_body(target_mesh)

        source_skin = cmds.ls(cmds.listHistory(source_mesh), type='skinCluster')
        target_skin = cmds.ls(cmds.listHistory(target_mesh), type='skinCluster')

        if source_skin and target_skin:
            cmds.copySkinWeights(ss=source_skin[0], ds=target_skin[0], noMirror=True, surfaceAssociation='closestPoint',
                                 influenceAssociation='oneToOne', normalize=True)
        else:
            # # Failed to copy skin weights from '{source_mesh}' to '{target_mesh}'.
            # print(f"Failed to copy skin weights from '{source_mesh}' to '{target_mesh}'.")
            pass

    def copy_skin_weights_from_body(self, target_mesh):
        """
        If the target mesh is not skinned, this function creates a skinCluster for it
        by copying skin weights from a mesh under BODY_ONEMESH.
        """
        body_meshes = cmds.listRelatives('BODY_ONEMESH', allDescendents=True, type='mesh', fullPath=True)
        if not body_meshes:
            # # Could not find mesh under BODY_ONEMESH.
            # print("Could not find mesh under BODY_ONEMESH.")
            return

        source_mesh = cmds.listRelatives(body_meshes[0], parent=True, fullPath=False)[0]
        joints = cmds.ls(type='joint')
        cmds.skinCluster(joints, target_mesh, toSelectedBones=True, bindMethod=0, skinMethod=0, normalizeWeights=1)
        self.copy_skin_weights(source_mesh, target_mesh)

    def export_fbx(self, file_path, objects):
        """
        Exports the specified objects to an FBX file using preset export options.
        """
        mel.eval("FBXExportShowUI -v false")

        # Ensure the plug-in is loaded.
        if not cmds.pluginInfo("fbxmaya", q=True, loaded=True):
            try:
                cmds.loadPlugin("fbxmaya")
            except Exception as e:
                cmds.warning("[intoZOI] Error loading fbxmaya plugin: {}".format(e))
                return

        # Clean option stack, apply preset.
        mel.eval("FBXResetExport()")
        if not os.path.exists(FBXExportPreset):
            cmds.warning("[intoZOI] Export preset file not found: {}".format(FBXExportPreset))
            return
        preset_posix = FBXExportPreset.replace("\\", "/")
        mel.eval('FBXLoadExportPresetFile -f "{}"'.format(preset_posix))

        # Restrict export to the requested nodes.
        cmds.select(objects, r=True)

        # Perform the export without any UI.
        fbx_posix = file_path.replace("\\", "/")
        mel.eval('FBXExport -f "{}" -s'.format(fbx_posix))
        cmds.select(clear=True)

        # ✨ NEW ✨  →  reset so later exports (menu, 드래그 등) use defaults
        mel.eval("FBXResetExport()")

    def save_animation_data(self):
        """
        Saves the current animation keyframe data for all joints in the scene.
        """
        joints = cmds.ls(type='joint')
        self.animation_data = {}

        for joint in joints:
            anim_curves = cmds.listConnections(joint, type='animCurve', destination=False, source=True)
            if anim_curves:
                self.animation_data[joint] = {}
                for anim_curve in anim_curves:
                    attr = cmds.listConnections(anim_curve + '.output', plugs=True)[0]
                    key_times = cmds.keyframe(anim_curve, query=True, timeChange=True)
                    key_values = cmds.keyframe(anim_curve, query=True, valueChange=True)
                    self.animation_data[joint][attr] = list(zip(key_times, key_values))

    def remove_animation_keys(self):
        """
        Removes animation keys from all joints for specified attributes.
        """
        joints = cmds.ls(type='joint')
        for joint in joints:
            cmds.cutKey(joint, time=(), attribute=('translate', 'rotate', 'scale', 'jointOrient'), clear=True)

    def restore_animation_data(self):
        """
        Restores previously saved animation keyframe data for all joints.
        """
        if not hasattr(self, 'animation_data'):
            # # No saved animation data found.
            # print("No saved animation data found.")
            return

        for joint, attrs in self.animation_data.items():
            for attr, key_data in attrs.items():
                for time, value in key_data:
                    cmds.setKeyframe(joint, time=time, attribute=attr.split('.')[-1], value=value)

    def on_skin_weight_check_clicked(self):
        """
        Handler for the skin weight tool button. Activates the Paint Skin Weights Tool
        for the top mesh under the MOD node.
        """
        target_parent_node = 'MOD'
        if not cmds.objExists(target_parent_node):
            cmds.warning("'{}' node does not exist.".format(target_parent_node))
            return

        target_meshes = cmds.listRelatives(target_parent_node, children=True, type='transform', fullPath=True) or []
        if not target_meshes:
            cmds.warning("No child meshes under '{}'.".format(target_parent_node))
            return

        top_mesh = target_meshes[0] if len(target_meshes) >= 1 else None
        if top_mesh:
            mel.eval('ArtPaintSkinWeightsTool;')
            if not cmds.control('ToolSettings', q=True, exists=True):
                mel.eval('ToolSettingsWindow;')
            else:
                cmds.control('ToolSettings', edit=True, visible=True)
            cmds.evalDeferred(lambda: cmds.select(top_mesh, replace=True), lowestPriority=True)

        cmds.select(clear=True)

    def on_uv_editor_check_clicked(self):
        """
        Handler for the UV Editor button. Checks if the UV Editor is already open,
        and if not, opens it.
        """
        is_open = False
        if cmds.workspaceControl('UVTextureEditor', query=True, exists=True):
            if cmds.workspaceControl('UVTextureEditor', query=True, visible=True):
                is_open = True
        else:
            uv_panels = cmds.getPanel(type='polyTextureEditor')
            if not uv_panels:
                uv_panels = cmds.getPanel(type='polyTexturePlacementPanel')
            if uv_panels:
                for panel in uv_panels:
                    if cmds.control(panel, query=True, exists=True) and cmds.control(panel, query=True, visible=True):
                        is_open = True
                        break

        if is_open:
            cmds.inViewMessage(
                statusMessage='<p style="color:#DCCE88;">UV Editor is already open.</p>',
                fadeStayTime=2000,
                fade=True,
                position='botLeft'
            )
        else:
            cmds.TextureViewWindow()

    def on_cha_body_check_clicked(self):
        """
        Handler for the CHA Body button. Toggles visibility of the child nodes
        under BODY_ONEMESH and BODY_PARTS_LOD.
        """
        if not cmds.objExists('BODY_ONEMESH'):
            # # BODY_ONEMESH node does not exist.
            # print("BODY_ONEMESH node does not exist.")
            return

        if not cmds.objExists('BODY_PARTS_LOD'):
            # # BODY_PARTS_LOD node does not exist.
            # print("BODY_PARTS_LOD node does not exist.")
            return

        body_onemesh_children = cmds.listRelatives('BODY_ONEMESH', children=True, fullPath=True) or []
        body_parts_lod_children = cmds.listRelatives('BODY_PARTS_LOD', children=True, fullPath=True) or []

        if body_onemesh_children:
            current_visibility = cmds.getAttr(body_onemesh_children[0] + '.visibility')
        elif body_parts_lod_children:
            current_visibility = cmds.getAttr(body_parts_lod_children[0] + '.visibility')
        else:
            # # No child nodes available for toggle.
            # print("No child nodes available for toggle.")
            return

        new_visibility = 0 if current_visibility else 1

        for child in body_onemesh_children:
            cmds.setAttr(child + '.visibility', new_visibility)

        for child in body_parts_lod_children:
            cmds.setAttr(child + '.visibility', new_visibility)

        # # Set visibility of child nodes under BODY_ONEMESH and BODY_PARTS_LOD to {new_visibility}.
        # print(f"Set visibility of child nodes under BODY_ONEMESH and BODY_PARTS_LOD to {new_visibility}.")

    def on_masking_line_check_clicked(self):
        """
        Handler for the Masking Line button. Toggles visibility of multiple nodes
        and adjusts the Wireframe on Shaded option accordingly.
        """
        required_nodes = ['BODY_ONEMESH', 'BODY_PARTS_LOD', 'LOD_0', 'LOD_1', 'LOD_2', 'LOD_3']
        for node in required_nodes:
            if not cmds.objExists(node):
                # # Node '{node}' does not exist.
                # print(f"Node '{node}' does not exist.")
                return

        body_onemesh_visibility = cmds.getAttr('BODY_ONEMESH.visibility')
        lod_1_visibility = cmds.getAttr('LOD_1.visibility')
        lod_2_visibility = cmds.getAttr('LOD_2.visibility')
        lod_3_visibility = cmds.getAttr('LOD_3.visibility')
        body_parts_lod_visibility = cmds.getAttr('BODY_PARTS_LOD.visibility')
        lod_0_visibility = cmds.getAttr('LOD_0.visibility')

        if (
                body_onemesh_visibility == 0 and lod_1_visibility == 0 and lod_2_visibility == 0 and lod_3_visibility == 0
                and body_parts_lod_visibility == 1 and lod_0_visibility == 1):
            cmds.setAttr('BODY_ONEMESH.visibility', 1)
            cmds.setAttr('LOD_1.visibility', 1)
            cmds.setAttr('LOD_2.visibility', 1)
            cmds.setAttr('LOD_3.visibility', 1)
            cmds.setAttr('BODY_PARTS_LOD.visibility', 0)
            cmds.setAttr('LOD_0.visibility', 0)

            for model_panel in cmds.getPanel(type='modelPanel'):
                cmds.modelEditor(model_panel, edit=True, wireframeOnShaded=False)

            # # Restored original visibility and set Wireframe on Shaded option to OFF.
            # print("Restored original visibility and set Wireframe on Shaded option to OFF.")
        else:
            cmds.setAttr('BODY_ONEMESH.visibility', 0)
            cmds.setAttr('LOD_1.visibility', 0)
            cmds.setAttr('LOD_2.visibility', 0)
            cmds.setAttr('LOD_3.visibility', 0)
            cmds.setAttr('BODY_PARTS_LOD.visibility', 1)
            cmds.setAttr('LOD_0.visibility', 1)

            for model_panel in cmds.getPanel(type='modelPanel'):
                cmds.modelEditor(model_panel, edit=True, wireframeOnShaded=True)

            body_parts_shapes = cmds.listRelatives('BODY_PARTS_LOD', allDescendents=True, type='shape',
                                                   fullPath=True) or []
            for shape_node in body_parts_shapes:
                cmds.setAttr(shape_node + '.displayBorders', 1)
                cmds.setAttr(shape_node + '.borderWidth', 5)

            # # Changed visibility and set Wireframe on Shaded option to ON.
            # print("Changed visibility and set Wireframe on Shaded option to ON.")

    # End of intoZOI class methods.


class SelectionDialog(QtWidgets.QDialog):
    """
    A dialog window that displays a list of meshes (child nodes of the MOD node)
    and allows the user to select which meshes to export.
    """

    def __init__(self, child_nodes, parent=None):
        super(SelectionDialog, self).__init__(parent)
        self.setWindowTitle("Select Meshes to Export")
        self.setStyleSheet("""
            QDialog {
                background-color: #F3F8FD;
            }
            QListWidget {
                background-color: #FFFFFF;
                color = None
                padding = None
            }
            QListWidget = None
                padding = None
            }
            QPushButton {
                height = None
            }
        """)

        # Fixed dialog size (disable resizing).
        self.setFixedSize(400, 500)

        # Set layout with 10px margins on all sides.
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        # Create and configure the list widget.
        self.list_widget = QtWidgets.QListWidget()
        self.list_widget.setSelectionMode(QtWidgets.QAbstractItemView.MultiSelection)
        for node in child_nodes:
            item = QtWidgets.QListWidgetItem(node)
            self.list_widget.addItem(item)
        self.list_widget.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.list_widget.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        layout.addWidget(self.list_widget)

        self.adjust_list_widget_size(child_nodes)

        button_layout = QtWidgets.QHBoxLayout()
        button_layout.setSpacing(14)
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.addStretch()

        self.ok_button = QtWidgets.QPushButton("OK")
        self.ok_button.setMinimumHeight(45)
        self.ok_button.setMinimumWidth(150)

        self.cancel_button = QtWidgets.QPushButton("Cancel")
        self.cancel_button.setMinimumHeight(45)
        self.cancel_button.setMinimumWidth(150)

        button_layout.addWidget(self.ok_button)
        button_layout.addWidget(self.cancel_button)
        button_layout.addStretch()
        layout.addLayout(button_layout)

        self.ok_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)

    def adjust_list_widget_size(self, child_nodes):
        """
        Adjusts the minimum width of the list widget based on the width of the longest node name.
        """
        font_metrics = self.list_widget.fontMetrics()
        max_text_width = 0
        for node in child_nodes:
            text_width = font_metrics.boundingRect(node).width()
            if text_width > max_text_width:
                max_text_width = text_width

        required_width = max_text_width + 20  # Add padding.
        total_horizontal_margin = 10 + 0 + 0 + 10
        list_widget_min_width = max(required_width, 300 - total_horizontal_margin)
        self.list_widget.setMinimumWidth(list_widget_min_width)
        self.list_widget.setMaximumWidth(800)


class InstantTooltipStyle(QtWidgets.QProxyStyle):
    """
    Proxy style that shortens the tooltip wake-up delay.
    """
    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QtWidgets.QStyle.SH_ToolTip_WakeUpDelay:
            return 100
        if hint == QtWidgets.QStyle.SH_ToolTip_FallAsleepDelay:
            return 1000
        return super(InstantTooltipStyle, self).styleHint(
            hint, option, widget, returnData
        )


def show():
    """
    Checks if an instance of the intoZOI window is already open.
    If so, closes it before opening a new instance.
    """
    app = QtWidgets.QApplication.instance()
    if hasattr(app, '_intoZOI_window'):
        try:
            app._intoZOI_window.close()
            app._intoZOI_window.deleteLater()
        except:
            pass
        del app._intoZOI_window

    window = intoZOI()
    window.show()
    app._intoZOI_window = window


def _admin_install_entry():
    """
        CLI helper invoked by the font-install batch file.
        Expects: python Maya_intoZOI.py _admin_install_entry <varDir> <statDir>
        """
    if len(sys.argv) < 4:
        print("Usage: ... _admin_install_entry <varDir> <statDir>")
        return

    vdir = sys.argv[2]
    sdir = sys.argv[3]

    intoZOI().ensure_pretendard_fonts(vdir, sdir)
    intoZOI()._safe_exit()


if __name__ == '__main__':
    if '--admin-install' in sys.argv:
        _admin_install_entry()
    else:
        show()
