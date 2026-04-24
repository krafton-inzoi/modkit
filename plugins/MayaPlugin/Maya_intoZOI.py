# -*- coding: utf-8 -*-
try:
    from PySide6 import QtCore, QtGui, QtWidgets, QtUiTools
    from shiboken6 import isValid, wrapInstance

    _QT_VER = 6
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets, QtUiTools
    from shiboken2 import isValid, wrapInstance  # type: ignore

    _QT_VER = 5

Qt = QtCore.Qt
if _QT_VER == 6:
    _ENUM_ALIASES = {
        # Aspect / Transform
        "KeepAspectRatio": Qt.AspectRatioMode.KeepAspectRatio,
        "IgnoreAspectRatio": Qt.AspectRatioMode.IgnoreAspectRatio,
        "SmoothTransformation": Qt.TransformationMode.SmoothTransformation,
        # Cursor
        "PointingHandCursor": Qt.CursorShape.PointingHandCursor,
        # ScrollBar
        "ScrollBarAlwaysOff": Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
        "ScrollBarAlwaysOn": Qt.ScrollBarPolicy.ScrollBarAlwaysOn,
    }
    for _old, _new in _ENUM_ALIASES.items():
        setattr(Qt, _old, getattr(Qt, _old, _new))


    # exec_() → exec()  (QFileDialog / QDialog / QMessageBox 등)
    def _exec_patch(self, *a, **kw):  # pylint: disable=unused-argument
        return self.exec(*a, **kw)


    for _cls in (QtWidgets.QDialog, QtWidgets.QFileDialog, QtWidgets.QMessageBox):
        if not hasattr(_cls, "exec_"):
            _cls.exec_ = _exec_patch  # type: ignore[attr-defined]


    # QApplication.desktop() 제거 대응
    def _compat_desktop():
        class _DesktopProxy:
            def availableGeometry(self, *_, **__):
                return QtGui.QGuiApplication.primaryScreen().availableGeometry()

        return _DesktopProxy()


    if not hasattr(QtWidgets.QApplication, "desktop"):
        QtWidgets.QApplication.desktop = staticmethod(_compat_desktop)  # type: ignore[attr-defined]
from maya import cmds, mel
from maya import OpenMayaUI as omui

# ────────────────── Standard Library Imports ──────────────────
import os
import sys
import re
import json
import webbrowser
import functools
import shutil
import ctypes
from pathlib import Path
from typing import Optional, Set, Dict

# ─────────────────── Runtime Setup & Helper Paths ──────────────────
script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)

# ───────────── Import Auxiliary “Dir” Package ─────────────
try:
    from Dir import *  # noqa: F403,F401
    from Dir import SelCopyIcon
except ImportError as e:
    print(f"[intoZOI] Failed to import Dir package: {e}")

# ────────────── Retrieve Maya Main Window ──────────────
mayaMainWindowPtr = omui.MQtUtil.mainWindow()
mayaMainWindow = wrapInstance(int(mayaMainWindowPtr), QtWidgets.QWidget)


# ───────────────────────── OverlayWidget ───────────────────────────
class OverlayWidget(QtWidgets.QWidget):
    """
    A frameless, click‑through widget that blacks‑out the view‑port
    and optionally shows a centered image (e.g., a branded splash)
    while long‑running tasks execute (FBX import, export, etc.).
    """

    def __init__(self, parent=None, image_path=None):
        super().__init__(parent)
        self.image_path = image_path
        self.pixmap = None

        if self.image_path and os.path.exists(self.image_path):
            self.pixmap = QtGui.QPixmap(self.image_path)
            if self.pixmap.isNull():
                self.pixmap = None

        # Frameless & transparent
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint)
        self.setAttribute(QtCore.Qt.WA_NoSystemBackground, True)
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, True)

    # --------------------------------------------------------------
    def paintEvent(self, event: QtGui.QPaintEvent) -> None:  # noqa: N802
        """Fill with black and draw the (scaled) splash image centered."""
        painter = QtGui.QPainter(self)
        painter.fillRect(self.rect(), QtCore.Qt.black)

        if self.pixmap:
            scaled = self.pixmap.scaled(
                self.size(),
                QtCore.Qt.KeepAspectRatio,
                QtCore.Qt.SmoothTransformation
            )
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawPixmap(QtCore.QPoint(x, y), scaled)

        painter.end()


# ────────────────────────── intoZOI main UI ────────────────────────
class intoZOI(QtWidgets.QMainWindow):
    """
    Main window for the “inZOI Mod-Kit” plug-in.

    Functionality highlights:
    ‒ Import base character FBXs (Male / Female / Child / Baby)
    ‒ Import outfit FBXs, parent under a “MOD” group
    ‒ Copy skin weights from BODY_ONEMESH to outfit meshes
    ‒ Import canned test animations (Standing, Walking, etc.)
    ‒ Export selected outfit pieces back to FBX
    """
    WINDOW_OBJECT_NAME = "intoZOIWindow"

    # --------------------------------------------------------------
    def __init__(self, parent=mayaMainWindow):
        super().__init__(parent)

        # ─── State variables ─────────────────────────────────────────
        self.overlay_widget: Optional[OverlayWidget] = None
        self.character_type: Optional[str] = None
        self.loaded_character_types: Set[str] = set()

        # ─── Initial window size ────────────────────────────────────
        self.initial_width = 754
        self.initial_height = 1446
        self.aspect_ratio = self.initial_width / self.initial_height  # For reference only

        self.setWindowFlags(QtCore.Qt.Window)
        self.setObjectName(self.WINDOW_OBJECT_NAME)

        # Just set an initial size; do not lock it
        self.resize(self.initial_width, self.initial_height)

        # Allow the window to expand freely
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding,
                           QtWidgets.QSizePolicy.Expanding)

        # ─── UI creation and setup ───────────────────────────────────
        self.ensure_pretendard_fonts(FontVarDir, FontStaDir)
        self.register_fonts_with_qt(FontVarDir, FontStaDir)
        self.init_ui()
        self.ui_setup()
        self.create_connections()
        self.apply_stylesheet()
        self.ui_tooltips()

        # Check if any characters are already present in the scene
        self.initial_conditions_met = self.check_initial_conditions()

        # Cache frequently used widget handles
        self.ImportCHAWidget = self.tool.ImportCHAWidget
        self.ImportOutfitBtn = self.tool.ImportOutfitBtn
        self.ImportSampleOutfitBtn = self.tool.ImportSampleOutfitBtn
        self.CopySkinWeightBtn = self.tool.CopySkinWeightBtn
        self.SelectionCopySkinWeightBtn = self.tool.SelectionCopySkinWeightBtn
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
            print(f"[intoZOI] UI file not found: {ui_file_path}")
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

        # ── Cache key widgets ───────────────────────────────────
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
    def _safe_exit(self, code: int = 0) -> None:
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
    def _is_admin(self) -> bool:
        """True if the current process has administrative privileges."""
        try:
            return ctypes.windll.shell32.IsUserAnAdmin()  # type: ignore
        except Exception:
            return False

    def _ask_admin_dialog(self) -> bool:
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
            return input("Install with administrator rights? [y/N]: ").lower() == "y"

    def _rerun_as_admin(self, script: Path,
                        var_dir: Path, sta_dir: Path) -> None:
        """
        Relaunch the current Python interpreter elevated, passing the
        `--admin-install` flag so only the font-install routine runs.
        """
        params = f'"{script}" --admin-install "{var_dir}" "{sta_dir}"'
        ctypes.windll.shell32.ShellExecuteW(None, "runas",
                                            sys.executable, params, None, 1)
        self._safe_exit()

    # ─────────── Utility: copy fonts & register in memory ──────────
    def _copy_fonts(self, files, target):
        """
        Copy each font file in *files* → *target*.
        On Windows we also add them to the font table (AddFontResourceExW).
        Returns a list of files actually installed this run.
        """
        target.mkdir(parents=True, exist_ok=True)
        installed = []
        for src in files:
            dst = target / src.name
            if not dst.exists():
                shutil.copy(src, dst)
                installed.append(dst)

        # Notify Win32 GDI
        if installed and os.name == "nt":
            flag = 0x10 if target != Path(os.environ["WINDIR"]) / "Fonts" else 0
            for f in installed:
                try:
                    ctypes.windll.gdi32.AddFontResourceExW(str(f), flag, 0)  # type: ignore
                except Exception:
                    pass
        return installed

    # ───────── Utility: check if all Pretendard fonts already exist ─
    def _fonts_already_installed(self, names) -> bool:
        """
        Returns True if *any* of the usual font directories already
        contain *all* of the specified filenames.
        """
        search_dirs = []
        if os.name == "nt":
            search_dirs += [
                Path(os.environ["WINDIR"]) / "Fonts",
                Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "Windows" / "Fonts"
            ]
        elif sys.platform == "darwin":
            search_dirs.append(Path.home() / "Library" / "Fonts")
        else:
            search_dirs.append(Path.home() / ".fonts")

        for p in search_dirs:
            if all((p / n).exists() for n in names):
                return True
        return False

    # ───────────────────── Public: ensure fonts ────────────────────
    def ensure_pretendard_fonts(self, FontVarDir, FontStaDir):
        """
        Make sure the Pretendard variable/static font files are present
        system-wide or per-user, installing them silently if needed.
        """
        FontVarDir, FontStaDir = Path(FontVarDir), Path(FontStaDir)
        font_files = (list(FontVarDir.glob("*.ttf")) + list(FontVarDir.glob("*.otf")) +
                      list(FontStaDir.glob("*.ttf")) + list(FontStaDir.glob("*.otf")))

        if not font_files:
            print("No Pretendard fonts found.")
            return

        if self._fonts_already_installed([f.name for f in font_files]):
            print("All Pretendard fonts are already installed.")
            return

        # Windows handling (system vs. user fonts folder)
        if os.name == "nt":
            sys_fonts = Path(os.environ["WINDIR"]) / "Fonts"
            user_fonts = Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "Windows" / "Fonts"

            # Try system folder first
            try:
                installed = self._copy_fonts(font_files, sys_fonts)
                print(f"[Admin] Installed {len(installed)} font(s) to system folder.")
                return
            except PermissionError:
                if self._is_admin():
                    print("Running as admin but still no write access to Fonts.")
                    return
                if self._ask_admin_dialog():
                    self._rerun_as_admin(Path(__file__), FontVarDir, FontStaDir)

            # Fallback: per-user
            installed = self._copy_fonts(font_files, user_fonts)
            print(f"[User] Installed {len(installed)} font(s) to personal Fonts folder.")
            return

        # macOS / Linux – copy into user fonts dir
        dest = Path.home() / ("Library/Fonts" if sys.platform == "darwin" else ".fonts")
        installed = self._copy_fonts(font_files, dest)
        print(f"Installed {len(installed)} font(s) to {dest}.")

    def register_fonts_with_qt(self, *dirs):
        from PySide2 import QtGui as _QtGui  # or PySide6 if available in your Maya
        families = []
        for d in map(Path, dirs):
            if not d or not d.exists():
                continue
            for f in list(d.glob("*.ttf")) + list(d.glob("*.otf")):
                fid = _QtGui.QFontDatabase.addApplicationFont(str(f))
                if fid != -1:
                    families += _QtGui.QFontDatabase.applicationFontFamilies(fid)
        print("[intoZOI] Qt registered font families:", families)

    # ───────────────────── Tooltip mapping ─────────────────────────
    def ui_tooltips(self) -> None:
        """
        Attach rich-text tooltips to various UI widgets.  The helper
        `make_tooltip()` builds a consistent HTML snippet.
        """
        tips: Dict[QtWidgets.QWidget, str] = {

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
            self.tool.ImportSampleOutfitBtn: self.make_tooltip("Import Sample Outfit",
                                                         "Browse and import sample outfits from the library."),
            self.tool.CopySkinWeightBtn: self.make_tooltip("Body Copy Skin Weight",
                                                           "It allows the outfit to move along with the character.<br>"
                                                           "When moving, awkward shapes should be resolved through painting."),
            self.tool.SelectionCopySkinWeightBtn: self.make_tooltip("Selection Copy Skin Weight",
                                                           "Copies skin weights to ensure the selected assets move identically.<br>"
                                                           "The skin from the first selected asset will be applied to all subsequently selected assets."),                                                           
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
    def make_tooltip(self, title: str = "", description: str = "", img_path=None) -> str:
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
                f"{tl}</div>"
            )
        if ds:
            parts.append(
                "<div style=\"font-family:'Pretendard';font-weight:500;"
                "font-size:14px;color:#676A7D;line-height:120%;margin:2px 2px;white-space:nowrap;\">"
                f"{ds}</div>"
            )
        if img_path:
            parts.append(f"<br><img src='{img_path}' width='100'>")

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
        self.tool.ImportSampleOutfitBtn.setIcon(QtGui.QIcon(ImportIcon))
        self.tool.CopySkinWeightBtn.setIcon(QtGui.QIcon(CopyIcon))
        self.tool.SelectionCopySkinWeightBtn.setIcon(QtGui.QIcon(SelCopyIcon))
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
    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        """
        Override to enforce a constant aspect-ratio (portrait tablet
        layout).  If the user drags the frame, we snap either width or
        height so the ratio returns to `self.aspect_ratio`.
        """
        super().resizeEvent(event)
        """
        w, h = self.width(), self.height()
        ratio_now = w / h
        if abs(ratio_now - self.aspect_ratio) < 1e-6:
            return  # already fine

        exp_h = round(w / self.aspect_ratio)
        exp_w = round(h * self.aspect_ratio)

        # pick which side the user *probably* intended to change
        if abs(w - self.initial_width) > abs(h - self.initial_height):
            # width change dominates → clamp height
            if exp_h < self.minimumHeight():
                exp_h = self.minimumHeight()
                exp_w = int(exp_h * self.aspect_ratio)
            self.resize(w, exp_h)
        else:
            # height change dominates → clamp width
            if exp_w < self.minimumWidth():
                exp_w = self.minimumWidth()
                exp_h = int(exp_w / self.aspect_ratio)
            self.resize(exp_w, h)
        """

    # ─────────────────────── create_connections ────────────────────
    def create_connections(self):
        """
        Wire up signals/slots for controls that are not already
        connected in the .ui file.
        """
        self.setup_tutorials_label()
        self.setup_body_buttons()
        self.setup_import_outfit_btn()
        self.setup_import_sample_outfit_btn()
        self.setup_copy_skin_weight_btn()
        self.setup_selection_copy_skin_weight_btn()
        self.setup_animation_buttons()
        self.setup_export_asset_btn()
        self.setup_optimize_skin_weight_btn()
        self.setup_clear_skin_weight_btn()

        self.setup_sets_area_buttons()

        # --------------------------------------------------------------

    def setup_sets_area_buttons(self):
        """
        Explicitly moves all layout items, including nested layouts and widgets,
        from a source page to a destination page. This is a more robust method for
        environments where simply calling `setLayout` may not work as expected.

        It works by first transferring the QLayoutItem tree and then recursively
        traversing the new layout to explicitly reparent all QWidget instances.
        It also changes the text of the import button and dynamically adds/removes
        the "Make Proxy Mesh" button by rebuilding the target layout.
        """
        # -- Find the required widgets.
        self.SetsArea = self.tool.findChild(QtWidgets.QStackedWidget, "SetsArea")
        self.DressAreaPage = self.tool.findChild(QtWidgets.QWidget, "DressAreaPage")
        self.HairAreaPage = self.tool.findChild(QtWidgets.QWidget, "HairAreaPage")
        dress_btn = self.tool.findChild(QtWidgets.QPushButton, "DressBtn")
        hair_btn = self.tool.findChild(QtWidgets.QPushButton, "HairBtn")
        self.import_button = self.tool.findChild(QtWidgets.QPushButton, "ImportOutfitBtn")
        self.shortcuts_layout = self.tool.findChild(QtWidgets.QGridLayout, "ShortcutsBtnLayout")

        # -- If any widget is not found, stop the function.
        if not all((self.SetsArea, self.DressAreaPage, self.HairAreaPage, dress_btn, hair_btn, self.import_button,
                    self.shortcuts_layout)):
            
                      
            cmds.warning("Could not find one or more critical widgets for SetsArea setup.")
            return

        def _transfer_layout_contents(source_page, dest_page):
            """Helper function to move all contents from a source page's layout to a destination."""
            source_layout = source_page.layout()
            if not source_layout:
                return

            dest_layout = dest_page.layout()
            if not dest_layout:
                dest_layout = type(source_layout)()
                dest_page.setLayout(dest_layout)

            item = source_layout.takeAt(0)
            while item:
                dest_layout.addItem(item)
                item = source_layout.takeAt(0)

            def _recursive_reparent(layout, new_parent_widget):
                """It explicitly sets the parent for every widget it finds."""
                for i in range(layout.count()):
                    item_i = layout.itemAt(i)

                    widget = item_i.widget()
                    if widget is not None:
                        widget.setParent(new_parent_widget)
                    else:
                        sub_layout = item_i.layout()
                        if sub_layout is not None:
                            _recursive_reparent(sub_layout, new_parent_widget)

            _recursive_reparent(dest_layout, dest_page)

        def _connect_proxy_button(btn: QtWidgets.QPushButton):
            """
            Connect the Proxy button to MakeProxyMesh.make_proxy_mesh().
            Import is done lazily to avoid import-time errors when the file is missing.
            """

            def _on_make_proxy_clicked():
                try:
                    self.make_proxy_mesh()
                except Exception as e:
                    cmds.warning(f"[intoZOI] Failed to make proxy mesh: {e}")

            try:
                btn.clicked.disconnect()
            except Exception:
                pass
            btn.clicked.connect(_on_make_proxy_clicked)

        # -- Define the actions for clicking the buttons.
        def _show_dress_area():
            proxy_button = self.tool.findChild(QtWidgets.QPushButton, "MakeProxyMeshBtn")
            if proxy_button:
                # To correctly shift items up, we must rebuild the layout.
                items_to_keep = []
                for i in range(self.shortcuts_layout.count()):
                    item = self.shortcuts_layout.itemAt(i)
                    if item and item.widget() and item.widget() != proxy_button:
                        items_to_keep.append((item, self.shortcuts_layout.getItemPosition(i)))

                while self.shortcuts_layout.takeAt(0):
                    pass

                for item, (row, col, r_span, c_span) in items_to_keep:
                    self.shortcuts_layout.addItem(item, row - 1, col, r_span, c_span)

                proxy_button.deleteLater()

            _transfer_layout_contents(self.HairAreaPage, self.DressAreaPage)
            self.SetsArea.setCurrentWidget(self.DressAreaPage)
            self.import_button.setText("  Import Outfit")

        def _show_hair_area():
            existing_btn = self.tool.findChild(QtWidgets.QPushButton, "MakeProxyMeshBtn")
            if existing_btn:
                _connect_proxy_button(existing_btn)
                _transfer_layout_contents(self.DressAreaPage, self.HairAreaPage)
                self.SetsArea.setCurrentWidget(self.HairAreaPage)
                self.import_button.setText("  Import Hair")
                return

            original_items = []
            for i in range(self.shortcuts_layout.count()):
                original_items.append((self.shortcuts_layout.itemAt(i), self.shortcuts_layout.getItemPosition(i)))

            while self.shortcuts_layout.takeAt(0):
                pass

            # self.proxy_mesh_btn = QtWidgets.QPushButton("Make Proxy Mesh")
            # self.proxy_mesh_btn.setObjectName("MakeProxyMeshBtn")
            # self.proxy_mesh_btn.setMinimumHeight(45)
            # self.shortcuts_layout.addWidget(self.proxy_mesh_btn, 0, 0, 1, -1)

            #_connect_proxy_button(self.proxy_mesh_btn)

            for item, (row, col, r_span, c_span) in original_items:
                self.shortcuts_layout.addItem(item, row + 1, col, r_span, c_span)

            _transfer_layout_contents(self.DressAreaPage, self.HairAreaPage)
            self.SetsArea.setCurrentWidget(self.HairAreaPage)
            self.import_button.setText("  Import Hair")

        # -- Connect the click events of each button to the functions defined above.
        try:
            dress_btn.clicked.disconnect()
            hair_btn.clicked.disconnect()
        except RuntimeError:
            pass

        dress_btn.clicked.connect(_show_dress_area)
        hair_btn.clicked.connect(_show_hair_area)

    def apply_stylesheet(self):
        """
        Load a global QSS file (UIDir_intoZOI_CSS) so every widget
        picks up consistent colors / paddings.
        """
        try:
            with open(UIDir_intoZOI_CSS, encoding="utf-8") as f:
                self.setStyleSheet(f.read())
        except Exception as e:
            print(f"[intoZOI] Failed to load CSS: {e}")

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
                        has_t = cmds.keyframe(f"{j}.translate", q=True, kc=True) > 0
                        has_or = cmds.keyframe(f"{j}.jointOrient", q=True, kc=True) > 0

                        t_val = None
                        if not has_t:
                            t_val = [
                                cmds.getAttr(f"{j}.translateX", t=start_frame),
                                cmds.getAttr(f"{j}.translateY", t=start_frame),
                                cmds.getAttr(f"{j}.translateZ", t=start_frame)
                            ]

                        or_val = cmds.getAttr(f"{j}.jointOrient", t=start_frame)[0]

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
    def is_close(lst1, lst2, tol) -> bool:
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
                color:#676A7D;
                padding-top:20px; padding-bottom:20px;
                qproperty-alignment:'AlignCenter';
            }
            QDialogButtonBox      { qproperty-centerButtons:true; }
            QDialogButtonBox QPushButton {
                font-family:'Pretendard',sans-serif;
                height:45px; margin:0 5px; padding:0 20px;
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

    def import_body_fbx(self, body_var_name: str):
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
            cmds.warning(f"[intoZOI] FBX not found: {fbx_path}")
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

    # ───────────────────── Sample Outfit import button ───────────────────

    def setup_import_sample_outfit_btn(self):
        """
        Wire the *Import Sample Outfit* push-button to open the sample outfit UI window.
        """
        btn = self.tool.findChild(QtWidgets.QPushButton, "ImportSampleOutfitBtn")
        if btn:
            btn.clicked.connect(self.open_sample_outfit_window)

    def open_sample_outfit_window(self):
        """
        Open a new window that loads the intoZOI_SampleOutfit.ui file.
        This allows users to browse and import sample outfits from a library.
        If a window is already open, close it and open a new one.
        """
        # Import the SampleOutfitWindow class
        try:
            from Maya_intoZOI_SampleOutfit import SampleOutfitWindow
        except ImportError as e:
            print(f"[Maya] Failed to import SampleOutfitWindow: {e}")
            cmds.warning("Failed to load Sample Outfit module.")
            return
        
        # Check if window already exists and close it
        if hasattr(self, 'sample_outfit_window') and self.sample_outfit_window is not None:
            try:
                if self.sample_outfit_window.isVisible():
                    self.sample_outfit_window.close()
                    print("[Maya] Closing existing Sample Outfit window")
            except RuntimeError:
                # Window was already deleted
                pass
        
        # Create and show a new Sample Outfit window
        try:
            self.sample_outfit_window = SampleOutfitWindow(self)
            self.sample_outfit_window.show()
        except Exception as e:
            print(f"[Maya] Error opening Sample Outfit window: {e}")
            cmds.warning("Failed to open Sample Outfit window.")

        # --------------------------------------------------------------

    def import_outfit_fbx(self):
        """
        Let the user pick one or more FBX outfit files.
        Newly imported top-level nodes are grouped under “MOD”.
        """
        dlg = QtWidgets.QFileDialog(self, "Select FBX Outfit(s)")
        user_doc = Path.home() / "Documents" / "inZOI" / "ModKit" / "GameResource"
        dlg.setDirectory(str(user_doc))
        dlg.setNameFilter("FBX Files (*.fbx)")
        dlg.setFileMode(QtWidgets.QFileDialog.ExistingFiles)

        if dlg.exec_():
            for fbx in dlg.selectedFiles():
                fbx = os.path.abspath(fbx).replace("\\", "/")
                if not os.path.exists(fbx):
                    continue

                before = set(cmds.ls(assemblies=True))
                self.import_fbx_file(fbx)
                after = set(cmds.ls(assemblies=True))

                new_objs = list(after - before)
                
                # Check if MOD group got nested inside a joint (like root) and extract it
                objects_to_parent = list(new_objs)
                for obj in list(new_objs):
                    if cmds.objectType(obj) == "joint":
                        # Look for MOD group inside this joint
                        children = cmds.listRelatives(obj, children=True, type='transform', fullPath=True) or []
                        for child in children:
                            child_short = child.split('|')[-1]
                            if child_short == "MOD" or child_short.startswith("MOD"):
                                # Unparent MOD to bring it to top level
                                cmds.parent(child, world=True)
                                objects_to_parent.append(child)
                                print(f"[Import Outfit] Extracted '{child_short}' from '{obj}' to top level")
                
                if objects_to_parent:
                    if not cmds.objExists("MOD"):
                        cmds.group(empty=True, name="MOD")
                    cmds.parent(objects_to_parent, "MOD")

        # ─────────────────────── FBX import core ──────────────────────

    def import_fbx_file(self, fbx_path: str, use_overlay=True):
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
                cmds.warning(f"[intoZOI] Cannot load fbxmaya: {e}")
                return

        # Reset all options, then restore the project preset.
        mel.eval("FBXResetImport()")
        if not os.path.exists(FBXImportPreset):
            cmds.warning("[intoZOI] Import preset not found.")
            return
        preset_posix = FBXImportPreset.replace("\\", "/")
        mel.eval(f'FBXLoadImportPresetFile -f "{preset_posix}"')

        # ✨ NEW ✨  →  ensure “no specific take” is selected
        mel.eval('FBXImportSetTake -takeIndex -1')

        cmds.refresh(suspend=True)
        if use_overlay:
            self.show_overlay_image()
        try:
            ...
        finally:
            if use_overlay:
                self.hide_overlay_image()

        try:
            fbx_posix = fbx_path.replace("\\", "/")
            mel.eval(f'FBXImport -f "{fbx_posix}"')
            self.delete_blendshape_targets()
        except Exception as e:
            cmds.warning(f"[intoZOI] FBX import failed: {e}")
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
            print(f"[intoZOI] Overlay image not found: {image_path}")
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
            cmds.warning(f"[intoZOI] Blend-shape cleanup failed: {e}")

    # ──────────────────── Skin-weight copy button ─────────────────
    def setup_copy_skin_weight_btn(self):
        btn = self.tool.findChild(QtWidgets.QPushButton, "CopySkinWeightBtn")
        if btn:
            btn.clicked.connect(self.copy_skin_weight)

    def setup_selection_copy_skin_weight_btn(self):
        btn = self.tool.findChild(QtWidgets.QPushButton, "SelectionCopySkinWeightBtn")
        if btn:
            btn.clicked.connect(self.selection_copy_skin_weight)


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
            cmds.warning(f"[intoZOI] Source node '{source_node}' not found.")
            return
        descendants = cmds.listRelatives(src_nodes[0],
                                         allDescendents=True,
                                         type='transform',
                                         fullPath=True) or []
        if not descendants:
            cmds.warning(f"[intoZOI] No mesh transform found under '{source_node}'.")
            return
        src_transform = descendants[0]

        # 2) Get its shape and skinCluster
        shape_nodes = cmds.listRelatives(src_transform,
                                         shapes=True,
                                         fullPath=True) or []
        if not shape_nodes:
            cmds.warning(f"[intoZOI] No shape node found under '{src_transform}'.")
            return
        src_shape = shape_nodes[0]

        skin_clusters = cmds.ls(cmds.listHistory(src_shape),
                                type='skinCluster') or []
        if not skin_clusters:
            cmds.warning(f"[intoZOI] '{src_shape}' is not skinned; bind skinCluster first.")
            return
        src_skin = skin_clusters[0]

        # 3) Read source skinCluster settings
        joints = cmds.skinCluster(src_skin, query=True, inf=True)
        max_infs = cmds.skinCluster(src_skin, query=True, maximumInfluences=True)
        maintain_max = cmds.getAttr(f"{src_skin}.maintainMaxInfluences")

        # 4) Gather & pick with unified helper (direct mesh-transforms under MOD)
        selected_names = self._pick_mod_direct_mesh_transforms(
            title="Select Meshes to Copy Skin Weights",
            allow_multi=True,
            only_lod0=False,
            exclude_scalp=True
        )
        if not selected_names:
            cmds.warning("[intoZOI] No meshes selected; aborting.")
            return

        # Resolve to absolute DAG paths and validate direct mesh-shape
        targets = []
        for name in selected_names:
            for full in cmds.ls(name, long=True) or []:
                if self._has_direct_mesh_shape(full):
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
            cmds.setAttr(f"{new_skin}.maintainMaxInfluences", maintain_max)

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


    def selection_copy_skin_weight(self):
        """
        Copies skin weights between two selected objects or from an object to selected vertices.

        Usage:
        1. Object -> Vertices Copy:
        Select the Source Object, then select the Target Object's vertices
        (e.g., 'pSphere1', 'pCube1.vtx[0:10]').
        Weights from the entire Source Object are copied to the selected vertices on the Target Object.

        2. Object -> Object Copy:
        Select the Source Object first, then the Target Object (e.g., 'pSphere1', 'pCube1').
        Weights from the Source Object are copied to the entire Target Object.
        """

        # -------------------------------------------------------------------------
        # Helper Functions
        # -------------------------------------------------------------------------

        def _arPrint(type, txt):
            """Simple print wrapper."""
            if type:
                print(txt)

        def getShape(obj):
            """Returns the non-intermediate shape node for the given object."""
            lr = cmds.listRelatives(obj, s=1, f=1)
            shape = None
            if lr:
                for i in lr:
                    if not cmds.getAttr(f"{i}.intermediateObject"):
                        if cmds.nodeType(i) in ['mesh', 'nurbsSurface', 'nurbsCurve', 'lattice']:
                            shape = i
                            break
            return shape

        def getTyepPolyOrNurbs(type):
            """Maps Maya geometry type to Poly, Nurbs, or returns 'error'."""
            return {
                'mesh': 'Poly',
                'lattice': 'Poly',
                'nurbsSurface': 'Nurbs',
                'nurbsCurve': 'Nurbs'
            }.get(type, 'error')

        def findRelatedSkincluster(obj):
            """Finds the skinCluster connected to the object."""
            return mel.eval(f'findRelatedSkinCluster "{obj}";')

        def skinningReferToSkin(sSkin, target):
            """
            Creates a new skinCluster on the target using the influences
            connected to the source skinCluster.
            """
            jntList = cmds.listConnections(f"{sSkin}.matrix", type='joint')
            if not jntList:
                _arPrint(1, f"Error: No influence joints found for {sSkin}\n")
                return None

            tSkin = cmds.skinCluster(jntList, target, toSelectedBones=True)[0]
            _arPrint(1, f"{target} was skinned using influences from {sSkin}.\n")
            return tSkin

        def skinCopyBetweenObjects(source, target):
            """Copies skin weights between two transform objects."""
            sSkin = findRelatedSkincluster(source)
            if not cmds.objExists(sSkin):
                cmds.warning(f"Source object '{source}' has no skinCluster.")
                return

            tSkin = findRelatedSkincluster(target)
            if not tSkin:
                tSkin = skinningReferToSkin(sSkin, target)
                if not tSkin:
                    return

            cmds.copySkinWeights(
                sourceSkin=sSkin,
                destinationSkin=tSkin,
                noMirror=True,
                surfaceAssociation='closestPoint',
                influenceAssociation=['label', 'oneToOne', 'closestJoint']
            )
            _arPrint(1, f"Copied skinWeights from {source} to {target}.\n")

        # -------------------------------------------------------------------------
        # Main Logic
        # -------------------------------------------------------------------------

        sel = cmds.ls(sl=True, flatten=True)
        if not sel:
            cmds.warning("Please select at least one object.")
            return

        target_obj_for_paint = None  # Will store the target object for opening paint tool

        # -------------------------
        # A. Object -> Vertices Copy
        # -------------------------
        if '.vtx[' in sel[-1] or '.cv[' in sel[-1]:
            sourceObj = sel[0]
            target_obj_for_paint = sel[-1].split('.')[0]  # Extract object name from component

            cmds.select(clear=True)
            cmds.select(sourceObj, sel[-1], replace=True)

            cmds.copySkinWeights(
                noMirror=True,
                surfaceAssociation='closestPoint',
                influenceAssociation=['label', 'oneToOne', 'closestJoint']
            )

            _arPrint(1, f"Copied skinWeights from {sourceObj} to vertices on {target_obj_for_paint}.\n")

            cmds.select(sel, replace=True)

        # -------------------------
        # B. Object -> Object Copy
        # -------------------------
        else:
            if len(sel) != 2:
                cmds.warning("Select exactly two transform objects for Object-to-Object copy.")
                return

            source = sel[0]
            target = sel[1]
            target_obj_for_paint = target

            sShape = getShape(source)
            tShape = getShape(target)
            if not sShape or not tShape:
                cmds.warning(f"Invalid shape for: '{source}', '{target}'")
                return

            sTypeCheck = getTyepPolyOrNurbs(cmds.nodeType(sShape))
            tTypeCheck = getTyepPolyOrNurbs(cmds.nodeType(tShape))

            if sTypeCheck == 'error' or tTypeCheck == 'error':
                cmds.warning(f"Unsupported geometry type. Source: {sTypeCheck}, Target: {tTypeCheck}")
                return

            skinCopyBetweenObjects(source, target)

        _arPrint(1, "[intoZOI] Skin-weight copy complete.")

        # -------------------------------------------------------------------------
        # C. Open Paint Skin Weights Tool on Target Object
        # -------------------------------------------------------------------------
        if target_obj_for_paint and cmds.objExists(target_obj_for_paint):

            cmds.select(target_obj_for_paint, r=True)

            # Launch Paint Skin Weights Tool
            mel.eval("ArtPaintSkinWeightsTool;")

            # Show Tool Settings window
            cmds.evalDeferred(
                lambda: (
                    mel.eval("ToolSettingsWindow;")
                    if not cmds.control('ToolSettings', q=True, exists=True)
                    else cmds.control('ToolSettings', e=True, visible=True)
                ),
                lowestPriority=True
            )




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

        # 2~3) Gather & pick with unified helper (single)
        sel_names = self._pick_mod_direct_mesh_transforms(
            title="Select Mesh to Optimize Skin Weights",
            allow_multi=False,
            only_lod0=False,
            exclude_scalp=True
        )
        if not sel_names:
            cmds.warning("[intoZOI] No mesh selected; aborting.")
            return

        mesh = sel_names[0]

        # 4) Find the shape node of that mesh
        shapes = cmds.listRelatives(mesh, shapes=True, fullPath=True) or []
        if not shapes:
            cmds.warning(f"[intoZOI] No shape node under '{mesh}'.")
            return

        # 5) Find the skinCluster in the history of the shape
        history = cmds.listHistory(shapes[0])
        skin_clusters = cmds.ls(history, type='skinCluster') or []
        if not skin_clusters:
            cmds.warning(f"[intoZOI] '{mesh}' has no skinCluster.")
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
        print(f"[intoZOI] Optimized skin weights on '{mesh}'.")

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

        # 2~3) Gather & pick with unified helper (single)
        sel_names = self._pick_mod_direct_mesh_transforms(
            title="Select Mesh to Clear Skin Weights",
            allow_multi=False,
            only_lod0=False,
            exclude_scalp=True
        )
        if not sel_names:
            cmds.warning("[intoZOI] No mesh selected; aborting.")
            return

        mesh = sel_names[0]

        # Begin undo chunk so all operations can be undone in one step
        cmds.undoInfo(openChunk=True)
        try:
            # 4) Zero envelope on any skinClusters to prevent deformation
            shapes = cmds.listRelatives(mesh, shapes=True, fullPath=True) or []
            for shape in shapes:
                history = cmds.listHistory(shape) or []
                for sc in cmds.ls(history, type='skinCluster') or []:
                    try:
                        cmds.setAttr(f"{sc}.envelope", 0)
                    except Exception:
                        cmds.warning(f"[intoZOI] Could not zero envelope on '{sc}'.")

            # 5) Unbind the skinCluster(s) to remove all skin weights
            try:
                cmds.skinCluster(mesh, edit=True, unbind=True)
            except Exception:
                cmds.warning(f"[intoZOI] Failed to unbind skinCluster on '{mesh}'.")

            # 6) Unlock/keyable each transform channel via MEL
            for channel in ["tx", "ty", "tz", "rx", "ry", "rz", "sx", "sy", "sz"]:
                cmds.select(mesh, r=True)  # ensure MEL targets this mesh
                mel.eval(f'CBunlockAttr "{mesh}.{channel}";')
        finally:
            # Close the undo chunk and clear selection
            cmds.undoInfo(closeChunk=True)
            cmds.select(clear=True)

        # 7) Confirmation message
        print(f"[intoZOI] Cleared skin weights and unlocked channels on '{mesh}'.")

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
    def import_animation(self, anim_key: str):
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
            cmds.warning(f"[intoZOI] Animation FBX not found: {fbx_file}")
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
    def _has_direct_mesh_shape(self, transform_full_path):
        """
        Return True if 'transform_full_path' has at least one direct, non-intermediate mesh shape.
        """
        try:
            shapes = []
            try:
                shapes = cmds.listRelatives(transform_full_path, c=True, s=True, ni=True, type="mesh") or []
            except TypeError:
                all_shapes = cmds.listRelatives(transform_full_path, c=True, s=True, type="mesh") or []
                shapes = [s for s in all_shapes if not cmds.getAttr(s + ".intermediateObject")]
            return bool(shapes)
        except Exception:
            return False

    def _mod_direct_mesh_transforms(self, mod_root="MOD", only_lod0=False, exclude_scalp=True):
        """
        Collect short names of transforms UNDER 'mod_root' (any depth) that directly parent
        at least one non-intermediate mesh shape.

        Options:
          - only_lod0: include only names containing '_LOD0'
          - exclude_scalp: exclude names containing '_Scalp'
        """
        if not cmds.objExists(mod_root):
            return []

        # all transforms under MOD (any depth), full paths for robust checks
        transforms = cmds.listRelatives(mod_root, ad=True, type="transform", fullPath=True) or []
        result = []
        seen = set()

        for t_full in transforms:
            short = t_full.split("|")[-1]

            if only_lod0 and "_LOD0" not in short:
                continue
            if exclude_scalp and "_Scalp" in short:
                continue
            if not self._has_direct_mesh_shape(t_full):
                continue

            if short not in seen:
                seen.add(short)
                result.append(short)

        result.sort(key=lambda s: s.lower())
        return result

    def _pick_mod_direct_mesh_transforms(self, title="Select Mesh (Direct Mesh Transform under 'MOD')",
                                         allow_multi=False, only_lod0=False, exclude_scalp=True):
        """
        Show a SelectionDialog with candidates from _mod_direct_mesh_transforms().
        Returns a list of selected short names (empty list if canceled).
        """
        candidates = self._mod_direct_mesh_transforms("MOD", only_lod0=only_lod0, exclude_scalp=exclude_scalp)
        if not candidates:
            try:
                cmds.inViewMessage(statusMessage="No mesh transforms found under 'MOD'.", fade=True,
                                   position="midCenter", fadeStayTime=1800)
            except Exception:
                pass
            return []

        dlg = SelectionDialog(candidates, parent=self)
        dlg.setWindowTitle(title)
        dlg.setModal(True)
        if hasattr(dlg.list_widget, "setSelectionMode"):
            dlg.list_widget.setSelectionMode(
                QtWidgets.QAbstractItemView.ExtendedSelection if allow_multi
                else QtWidgets.QAbstractItemView.SingleSelection
            )

        if dlg.exec_() != QtWidgets.QDialog.Accepted:
            return []

        items = dlg.list_widget.selectedItems()
        return [it.text() for it in items] if items else []

    def _pick_mod_direct_mesh_transforms_combine(
            self,
            title="Select Mesh (Direct Mesh Transform under 'MOD')",
            allow_multi=False,
            only_lod0=False,
            exclude_scalp=True,
            return_combine=False  # ✅ Added: If True, return a tuple (selection_list, checkbox_status)
        ):
        """
        Show a SelectionDialog with candidates from _mod_direct_mesh_transforms().
        Returns:
        - if return_combine == False (기본): [selected_short_names]
        - if return_combine == True : ([selected_short_names], combine_flag)
        """
        candidates = self._mod_direct_mesh_transforms("MOD", only_lod0=only_lod0, exclude_scalp=exclude_scalp)
        if not candidates:
            try:
                cmds.inViewMessage(
                    statusMessage="No mesh transforms found under 'MOD'.",
                    fade=True, position="midCenter", fadeStayTime=1800
                )
            except Exception:
                pass
            return ([], False) if return_combine else []

        dlg = SelectionDialog_export(candidates, parent=self)
        dlg.setWindowTitle(title)
        dlg.setModal(True)

        if hasattr(dlg.list_widget, "setSelectionMode"):
            dlg.list_widget.setSelectionMode(
                QtWidgets.QAbstractItemView.ExtendedSelection if allow_multi
                else QtWidgets.QAbstractItemView.SingleSelection
            )

        if dlg.exec_() != QtWidgets.QDialog.Accepted:
            return ([], False) if return_combine else []

        items = dlg.list_widget.selectedItems()
        selected = [it.text() for it in items] if items else []
        if return_combine:
            combine_flag = dlg.is_single_fbx_checked()  # ✅ Return checkbox status as well
            return selected, combine_flag
        else:
            return selected



    def fix_bifrost_prefs(self):
        """
        Purpose
        -------
        Some Maya environments end up with a corrupted/empty Bifrost UI preference
        stored in the optionVar "vnnUIUserPrefs". When that happens, creating a
        Bifrost Graph can throw errors or the editor can refuse to open.

        This helper safely removes the bad optionVar if it is empty or a blank JSON.
        It uses cmds first (preferred) and falls back to MEL for older setups.
        """
        pref_name = "vnnUIUserPrefs"
        try:
            if cmds.optionVar(exists=pref_name):
                value = cmds.optionVar(query=pref_name)
                # Remove the pref only when it is empty or meaningless
                if not value or value in ["{}", "[]"]:
                    cmds.optionVar(remove=pref_name)
        except Exception:
            # Some environments may fail the Python path above; try MEL as a fallback.
            try:
                mel.eval(f'if (`optionVar -exists "{pref_name}"`) optionVar -remove "{pref_name}";')
            except Exception:
                # If both attempts fail, we ignore the error on purpose.
                pass

    def get_unique_name(self, base_name):
        """
        Return a unique DAG name based on `base_name`.

        If `base_name` doesn't exist, we return it as-is. Otherwise we append a
        number: base_name1, base_name2, ... until a free name is found.
        """
        if not cmds.objExists(base_name):
            return base_name
        i = 1
        while True:
            candidate = f"{base_name}{i}"
            if not cmds.objExists(candidate):
                return candidate
            i += 1

    def _retopo_compat(self, mesh_to_process):
        """
        Try modern polyRetopo flags first. If Maya complains about an invalid flag,
        retry with a minimal, older-compatible argument set (Maya 2022 safe).
        """
        base_kwargs = dict(
            caching=1,
            constructionHistory=0,
            replaceOriginal=1,
            targetFaceCount=500,
        )
        try:
            cmds.polyRetopo(
                mesh_to_process,
                preprocessMesh=1,
                preserveHardEdges=0,
                topologyRegularity=0.5,
                faceUniformity=0,
                anisotropy=0.75,
                targetFaceCount=500,
                targetFaceCountTolerance=10,
                caching=1,
                constructionHistory=0,
                replaceOriginal=1,
            )
        except RuntimeError as e:
            if "Invalid flag" in str(e) or "invalid flag" in str(e):
                cmds.polyRetopo(mesh_to_process, **base_kwargs)
            else:
                raise

    def create_and_configure_bifrost_graph(self, bifrost_graph, proxy_mesh):
        """
        Build a minimal Bifrost graph that:
          1) reads a Maya mesh,
          2) converts it to a signed volume (mesh_to_volume),
          3) converts the volume back to a mesh (volume_to_mesh),
          4) exposes the mesh output on the graph's "meshes" top port.

        This version is robust across Bifrost variants:
        - Tries to create /output port "meshes" as array<Object>,
          and if that doesn't actually create a DAG attribute,
          falls back to array<Amino::Object>.
        """
        maya_version = cmds.about(version=True)

        # Helper: ensure top-level ".meshes" attribute exists on the Bifrost shape
        def _ensure_top_meshes_port():
            # Try types in this order to be friendly to 2024+ and 2023-
            type_candidates = ["array<Object>", "array<Amino::Object>"]
            for t in type_candidates:
                try:
                    # create an input port on /output named "meshes"
                    cmds.vnnNode(bifrost_graph, "/output", createInputPort=("meshes", t))
                    # wire meshes from volume_to_mesh
                    cmds.vnnConnect(bifrost_graph, "/volume_to_mesh.meshes", ".meshes")
                except Exception:
                    pass
                # Did it actually produce a shape attribute?
                if cmds.attributeQuery("meshes", n=bifrost_graph, exists=True):
                    return True
            return False

        # Input port from duplicated proxy mesh's shape
        # (keep two paths only for Autodesk version quirks)
        if maya_version.startswith("2024"):
            cmds.vnnCompound(bifrost_graph, "/", addIONode=1)
            cmds.vnnCompound(bifrost_graph, "/", renameNode=["input1", "ProxyMeshShape"])
            cmds.vnnNode(
                bifrost_graph,
                "/ProxyMeshShape",
                createOutputPort=["mesh", "Object"],
                portOptions=f"pathinfo={{path={proxy_mesh};setOperation=+;active=true}}",
            )

            cmds.vnnCompound(bifrost_graph, "/", addNode="BifrostGraph,Geometry::Converters,mesh_to_volume")
            cmds.vnnCompound(bifrost_graph, "/", addNode="BifrostGraph,Geometry::Converters,volume_to_mesh")

            cmds.vnnConnect(bifrost_graph, ".mesh", "/mesh_to_volume.mesh")
            cmds.vnnNode(bifrost_graph, "/volume_to_mesh", createInputPort=("volumes.volume", "auto"))
            cmds.vnnConnect(bifrost_graph, "/mesh_to_volume.volume", "/volume_to_mesh.volumes.volume")

            # Create /output "meshes" port with fallback
            if not _ensure_top_meshes_port():
                raise RuntimeError("Failed to create top-level '.meshes' port on Bifrost graph.")

            # Useful defaults
            cmds.vnnNode(bifrost_graph, "/mesh_to_volume", setPortDefaultValues=("volume_mode", "1"))
            cmds.vnnNode(bifrost_graph, "/mesh_to_volume", setPortDefaultValues=("detail_size", "0.01"))
            cmds.vnnNode(bifrost_graph, "/volume_to_mesh", setPortDefaultValues=("property_threshold", "0.01"))

        else:
            # Maya 2023 and earlier (same graph, but be careful with port types)
            cmds.vnnCompound(bifrost_graph, "/", addIONode=1)
            cmds.vnnCompound(bifrost_graph, "/", renameNode=["input1", "ProxyMeshShape"])
            cmds.vnnNode(
                bifrost_graph,
                "/ProxyMeshShape",
                createOutputPort=["mesh", "Object"],
                portOptions=f"pathinfo={{path={proxy_mesh};setOperation=+;active=true}}",
            )

            cmds.vnnCompound(bifrost_graph, "/", addNode="BifrostGraph,Geometry::Converters,mesh_to_volume")
            cmds.vnnCompound(bifrost_graph, "/", addNode="BifrostGraph,Geometry::Converters,volume_to_mesh")

            cmds.vnnConnect(bifrost_graph, ".mesh", "/mesh_to_volume.mesh")
            cmds.vnnNode(bifrost_graph, "/volume_to_mesh", createInputPort=("volumes.volume", "auto"))
            cmds.vnnConnect(bifrost_graph, "/mesh_to_volume.volume", "/volume_to_mesh.volumes.volume")

            # Create /output "meshes" port with fallback (tries Object, then Amino::Object)
            if not _ensure_top_meshes_port():
                raise RuntimeError(
                    "Failed to create top-level '.meshes' port on Bifrost graph (2023 path)."
                )

            cmds.vnnNode(bifrost_graph, "/mesh_to_volume", setPortDefaultValues=("volume_mode", "1"))
            cmds.vnnNode(bifrost_graph, "/mesh_to_volume", setPortDefaultValues=("detail_size", "0.01"))
            cmds.vnnNode(bifrost_graph, "/volume_to_mesh", setPortDefaultValues=("property_threshold", "0.01"))

    def make_proxy_mesh(self):
        """
        Entry point called by the UI button.
        Runs a preflight check and proceeds only when all requirements are met.
        On failure, shows detailed reasons and aborts.
        """
        # 1) Optional: clean problematic Bifrost preferences (if your class provides this)
        try:
            if hasattr(self, "fix_bifrost_prefs"):
                self.fix_bifrost_prefs()
        except Exception as e:
            cmds.warning(f"[intoZOI] fix_bifrost_prefs() failed: {e}")

        # 2) Create a new Bifrost Graph via MEL
        try:
            bifrost_graph = mel.eval("createNewBifrostGraphCmd()")
        except Exception as e:
            cmds.error(f"Failed to create a Bifrost Graph: {e}")
            return

        parents = cmds.listRelatives(bifrost_graph, parent=True)
        if not parents:
            cmds.error("Failed to find transform for the newly created Bifrost Graph.")
            return
        bifrost_transform = parents[0]

        # 3) Find source LOD0 mesh transform (exclude names containing '_Scalp')
        meshes = cmds.ls(type="mesh", long=True) or []
        source_mesh_parent = None
        for mesh_path in meshes:
            if not cmds.objExists(mesh_path):
                continue
            parent_path_list = cmds.listRelatives(mesh_path, parent=True, fullPath=True)
            if not parent_path_list:
                continue
            parent_path = parent_path_list[0]
            parent_short_name = parent_path.split("|")[-1]
            if "_LOD0" in parent_short_name and "_Scalp" not in parent_short_name:
                source_mesh_parent = parent_path
                break

        if not source_mesh_parent:
            try:
                cmds.confirmDialog(
                    title="No LOD0 Mesh",
                    message=(
                        "Could not find a transform containing '_LOD0' in its name (and not containing '_Scalp').\n"
                        "Please select or provide a proper LOD0 mesh and try again."
                    ),
                    button=["OK"], ma="left"
                )
            except Exception:
                cmds.warning("[intoZOI] No suitable LOD0 mesh found.")
            if cmds.objExists(bifrost_transform):
                cmds.delete(bifrost_transform)
            return

        # 4) Duplicate input and configure the Bifrost graph
        proxy_input_name = self.get_unique_name("ProxyMesh_TempInput") if hasattr(self,
                                                                                  "get_unique_name") else "ProxyMesh_TempInput"
        proxy_input = cmds.duplicate(source_mesh_parent, name=proxy_input_name)[0]

        try:
            self.create_and_configure_bifrost_graph(bifrost_graph, proxy_input)
        except Exception as e:
            cmds.warning(f"[intoZOI] create_and_configure_bifrost_graph() failed: {e}")

        # 5) Connect Bifrost -> Maya mesh
        geo_to_maya_name = self.get_unique_name("bifrostGeoToMaya") if hasattr(self,
                                                                               "get_unique_name") else "bifrostGeoToMaya"
        geo_to_maya = cmds.createNode("bifrostGeoToMaya", name=geo_to_maya_name)
        cmds.connectAttr(bifrost_graph + ".meshes", geo_to_maya + ".bifrostGeo")

        proxy_output_name = self.get_unique_name("ProxyMesh_TempOutput") if hasattr(self,
                                                                                    "get_unique_name") else "ProxyMesh_TempOutput"
        proxy_output = cmds.duplicate(proxy_input, name=proxy_output_name)[0]
        output_shape = cmds.listRelatives(proxy_output, children=True, type="mesh")[0]
        cmds.connectAttr(geo_to_maya + ".mayaMesh[0]", output_shape + ".inMesh", force=True)

        # 6) Bake and cleanup temporary graph and nodes
        final_proxy_basename = source_mesh_parent.split("|")[-1].replace("_LOD0", "") + "_Proxy"
        temp_final_name = self.get_unique_name("tempFinalProxy") if hasattr(self,
                                                                            "get_unique_name") else "tempFinalProxy"
        temp_final = cmds.duplicate(proxy_output, name=temp_final_name)[0]
        cmds.delete(temp_final, constructionHistory=True)
        cmds.delete(bifrost_transform, geo_to_maya, proxy_input, proxy_output)

        if cmds.window("bifrostGraphEditorControl", exists=True):
            cmds.deleteUI("bifrostGraphEditorControl", window=True)

        parent_group = cmds.listRelatives(temp_final, parent=True)
        if parent_group:
            cmds.parent(temp_final, world=True)
            if cmds.objExists(parent_group[0]) and not cmds.listRelatives(parent_group[0], children=True):
                cmds.delete(parent_group[0])

        # 7) Keep only the largest shell
        mesh_to_process = temp_final
        try:
            separated = cmds.polySeparate(mesh_to_process, ch=False)
            if separated and len(separated) > 1:
                meshes_with_faces = sorted(
                    [(m, cmds.polyEvaluate(m, face=True)) for m in separated],
                    key=lambda x: x[1],
                    reverse=True,
                )
                main_mesh = meshes_with_faces[0][0]
                other_meshes = [item[0] for item in meshes_with_faces[1:]]
                if other_meshes:
                    cmds.delete(other_meshes)
                mesh_to_process = main_mesh
            elif separated:
                mesh_to_process = separated[0]
        except RuntimeError:
            pass

        # 8) Retopology
        cmds.polyRetopo(
            mesh_to_process,
            caching=1,
            constructionHistory=0,
            replaceOriginal=1,
            preprocessMesh=1,
            preserveHardEdges=0,
            topologyRegularity=0.5,
            faceUniformity=0,
            anisotropy=0.75,
            targetFaceCount=500,
            targetFaceCountTolerance=10,
        )

        if cmds.objExists(final_proxy_basename):
            cmds.delete(cmds.ls(final_proxy_basename, long=True))
        final_mesh = cmds.rename(mesh_to_process, final_proxy_basename)

        # 9) Final cleanup
        if cmds.listRelatives(final_mesh, parent=True):
            cmds.parent(final_mesh, world=True)
        if cmds.objExists(temp_final) and temp_final != final_mesh:
            print(f"Info: Found an unnecessary temporary node '{temp_final}' during final cleanup. Deleting it.")
            cmds.delete(temp_final)

        # 10) Assign a simple material
        base_name = self.get_unique_name("Proxy_Mat") if hasattr(self, "get_unique_name") else "Proxy_Mat"
        proxy_mat = cmds.shadingNode("phong", asShader=True, name=base_name)
        sg_name = self.get_unique_name(f"{base_name}SG") if hasattr(self, "get_unique_name") else f"{base_name}SG"
        sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=sg_name)
        cmds.connectAttr(f"{proxy_mat}.outColor", f"{sg}.surfaceShader", force=True)
        cmds.sets(final_mesh, e=True, forceElement=sg)

        # 11) Done
        cmds.select(final_mesh)
        print(f"✅ Proxy mesh '{final_mesh}' has been created, and all temporary nodes have been cleaned up.")

    def get_selected_body_weight(self) -> str:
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
        world_matrix = cmds.getAttr(f'{joint_name}.worldMatrix[0]', time=time)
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
            3. Exports the selected meshes as FBX files (combined or individual).
            """
            # 0) Check character type
            if not getattr(self, 'character_type', None):
                character_type = self.check_initial_conditions()
                if not character_type:
                    print("Could not determine character type.")
                    return
            else:
                character_type = self.character_type

            # 1) Select export directory
            export_dir = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Export Directory")
            if not export_dir:
                return
            export_dir = os.path.normpath(export_dir)

            # 2) Dialog: Get selection + checkbox status
            #    (Assuming _pick_mod_direct_mesh_transforms_combine returns a list of selected "short names")
            selected_names, combine = self._pick_mod_direct_mesh_transforms_combine(
                title="Select Meshes to Export",
                allow_multi=True,
                only_lod0=False,
                exclude_scalp=True,
                return_combine=True,  # ✅ Return checkbox status as well
            )
            if not selected_names:
                try:
                    self.show_msg("Export Canceled", "Nothing selected.")
                except Exception:
                    QtWidgets.QMessageBox.information(self, "Export Canceled", "Nothing selected.")
                return

            # 3) Short name → Restore long path based on |MOD| + validity filter (_has_direct_mesh_shape)
            selected_nodes = []
            seen = set()
            for name in selected_names:
                # Handle defensively in case 'name' is already a long path
                if name.startswith("|"):
                    paths = [name]
                else:
                    paths = cmds.ls(name, long=True) or []

                # Prioritize nodes under |MOD|
                mod_paths = [p for p in paths if p.startswith("|MOD|") or p == "|MOD"]
                paths = mod_paths or paths

                picked = None
                for p in paths:
                    if p not in seen and self._has_direct_mesh_shape(p):
                        picked = p
                        break
                if not picked and paths:
                    picked = paths[0]  # Last resort: use the first item without shape check

                if picked and picked not in seen:
                    selected_nodes.append(picked)
                    seen.add(picked)

            if not selected_nodes:
                try:
                    self.show_msg("Export Canceled", "No valid mesh transforms resolved.")
                except Exception:
                    QtWidgets.QMessageBox.warning(self, "Export Canceled", "No valid mesh transforms resolved.")
                return

            # 4) Loading overlay + execute only once
            self.loading_overlay_active = True
            self.show_overlay_image()
            QtWidgets.QApplication.processEvents()

            try:
                # ✅ Branching for combined/individual export is handled inside perform_export based on 'combine' status
                self.perform_export(selected_nodes=selected_nodes, export_dir=export_dir, combine=combine)
            finally:
                self.hide_overlay_image()
                self.loading_overlay_active = False

        

    # def perform_export(self, selected_nodes, export_dir):
    #     """
    #     Performs the export process for the selected meshes:
    #     - Backs up and then replaces meshes.
    #     - Copies skin weights as needed.
    #     - Exports each mesh as an FBX file.
    #     Finally, restores animation data.
    #     """
    #     export_dir = os.path.normpath(export_dir)
    #     character_type = self.character_type

    #     body_bones_files = {
    #         'Male': MaleBodyBones,
    #         'Female': FemaleBodyBones,
    #         'Child': ChildBodyBones,
    #         'Baby': BabyBodyBones
    #     }

    #     bones_fbx_file = body_bones_files.get(character_type)
    #     if not bones_fbx_file or not os.path.exists(bones_fbx_file):
    #         # # Cannot find FBX file for '{character_type}': {bones_fbx_file}
    #         # print(f"Cannot find FBX file for '{character_type}': {bones_fbx_file}")
    #         return

    #     self.save_animation_data()
    #     self.remove_animation_keys()

    #     if not hasattr(self, 'bones_imported') or not self.bones_imported:
    #         self.import_fbx_file(bones_fbx_file, use_overlay=False)
    #         self.bones_imported = True

    #     exported_files = []

    #     for node in selected_nodes:
    #         if not cmds.objExists(node):
    #             continue

    #         # node는 풀 경로(|MOD|...) 유지, name 인자에만 쓸 짧은 이름 생성
    #         long_path = (cmds.ls(node, long=True) or [node])[0]
    #         short_name = long_path.split('|')[-1].split(':')[-1].lstrip('_')  # 안전화

    #         original_name = short_name
    #         duplicate_name = cmds.duplicate(long_path, name='Temp_' + short_name)[0]
    #         export_name = 'Export_' + short_name

    #         # 타겟 지정은 항상 풀 경로/실제 객체로, 새 "이름"만 short_name/Export_... 사용
    #         cmds.rename(long_path, export_name)
    #         cmds.rename(duplicate_name, short_name)

    #         if self.is_skinned(export_name):
    #             self.copy_skin_weights(export_name, original_name)
    #         else:
    #             self.copy_skin_weights_from_body(original_name)

    #         export_file = os.path.join(export_dir, original_name + '.fbx')
    #         self.export_fbx(export_file, [original_name])

    #         cmds.select(clear=True)
    #         cmds.delete(original_name)
    #         cmds.rename(export_name, original_name)

    #         exported_files.append((original_name, export_file))


    #     self.restore_animation_data()
    #     # # All mesh export operations completed.
    #     # print("All mesh export operations completed.")
    #     self.show_export_results(exported_files)


    def perform_export(self, selected_nodes, export_dir, combine=False, combined_filename=None):
            """
            Export selected meshes.
            - combine=False: Exports each mesh as an individual FBX (original behavior).
            - combine=True : Exports the selected meshes into a single FBX file.
            """
            export_dir = os.path.normpath(export_dir)
            character_type = getattr(self, "character_type", None)

            body_bones_files = {
                'Male': MaleBodyBones,
                'Female': FemaleBodyBones,
                'Child': ChildBodyBones,
                'Baby': BabyBodyBones
            }
            bones_fbx_file = body_bones_files.get(character_type)
            if not bones_fbx_file or not os.path.exists(bones_fbx_file):
                return

            # Animation backup/cleanup
            self.save_animation_data()
            self.remove_animation_keys()

            # Import Bones FBX once (if necessary)
            if not getattr(self, "bones_imported", False):
                self.import_fbx_file(bones_fbx_file, use_overlay=False)
                self.bones_imported = True

            exported_files = []
            rename_book = [] 	 # [(original_name, export_name)]
            to_export_nodes = [] # Targets to export at once when combine=True (short names)

            try:
                for node in selected_nodes:
                    if not cmds.objExists(node):
                        continue

                    # Safely get the long path as the passed value might be a short name
                    long_path = (cmds.ls(node, long=True) or [node])[0]
                    short_name = long_path.split('|')[-1].split(':')[-1].lstrip('_')

                    original_name = short_name
                    duplicate_name = cmds.duplicate(long_path, name='Temp_' + short_name)[0]
                    export_name = 'Export_' + short_name

                    # Rename original to export_* and duplicate to short_name (the working target is always short_name)
                    cmds.rename(long_path, export_name)
                    cmds.rename(duplicate_name, short_name)

                    # Skin weight handling
                    if self.is_skinned(export_name):
                        self.copy_skin_weights(export_name, original_name)
                    else:
                        self.copy_skin_weights_from_body(original_name)

                    # Record for restoration
                    rename_book.append((original_name, export_name))

                    if combine:
                        # Combined mode: only collect targets for now
                        to_export_nodes.append(original_name)
                    else:
                        # Individual mode: export immediately and clean up
                        export_file = os.path.join(export_dir, original_name + '.fbx')
                        self.export_fbx(export_file, [original_name])
                        cmds.select(clear=True)

                        # Delete working copy + restore name
                        if cmds.objExists(original_name):
                            cmds.delete(original_name)
                        if cmds.objExists(export_name):
                            cmds.rename(export_name, original_name)

                        exported_files.append((original_name, export_file))

                # If combined mode, call export_fbx only once
                if combine and to_export_nodes:
                    if not combined_filename:
                        # ✅ Determine filename based on the name of the first selected node
                        # selected_nodes[0] might be a long path, so extract only the short name
                        first_node = (cmds.ls(selected_nodes[0], long=True) or [selected_nodes[0]])[0]
                        first_name = first_node.split('|')[-1].split(':')[-1].lstrip('_')
                        combined_filename = f"{first_name}.fbx"

                    export_file = os.path.join(export_dir, combined_filename)

                    self.export_fbx(export_file, to_export_nodes)
                    cmds.select(clear=True)

                    # Restore all nodes
                    for original_name, export_name in rename_book:
                        if cmds.objExists(original_name):
                            cmds.delete(original_name)
                        if cmds.objExists(export_name):
                            cmds.rename(export_name, original_name)

                    exported_files.append(("COMBINED", export_file))

            finally:
                # Restore animation data under any circumstances
                self.restore_animation_data()

            # Display results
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
                color: #676A7D;
            }
            QPushButton {
                height: 45px;
                min-width: 100px;
            }
        """)

        layout = QtWidgets.QVBoxLayout(dialog)
        layout.setContentsMargins(10, 10, 10, 10)

        info_label = QtWidgets.QLabel("The following FBX files were successfully exported:")
        layout.addWidget(info_label)

        for name, path in exported_files:
            file_label = QtWidgets.QLabel(f"- {path}")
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
                cmds.warning(f"[intoZOI] Error loading fbxmaya plugin: {e}")
                return

        # Clean option stack, apply preset.
        mel.eval("FBXResetExport()")
        if not os.path.exists(FBXExportPreset):
            cmds.warning(f"[intoZOI] Export preset file not found: {FBXExportPreset}")
            return
        preset_posix = FBXExportPreset.replace("\\", "/")
        mel.eval(f'FBXLoadExportPresetFile -f "{preset_posix}"')

        # Restrict export to the requested nodes.
        cmds.select(objects, r=True)

        # Perform the export without any UI.
        fbx_posix = file_path.replace("\\", "/")
        mel.eval(f'FBXExport -f "{fbx_posix}" -s')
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
            cmds.warning(f"'{target_parent_node}' node does not exist.")
            return

        target_meshes = cmds.listRelatives(target_parent_node, children=True, type='transform', fullPath=True) or []
        if not target_meshes:
            cmds.warning(f"No child meshes under '{target_parent_node}'.")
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
                color: #676A7D;
                padding: 10px;
            }
            QListWidget::item {
                padding: 10px;
            }
            QPushButton {
                height: 45px;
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




class SelectionDialog_export(QtWidgets.QDialog):
    """
    A dialog window that displays a list of meshes (child nodes of the MOD node)
    and allows the user to select which meshes to export.
    """

    def __init__(self, child_nodes, parent=None):
        super(SelectionDialog_export, self).__init__(parent)
        self.setWindowTitle("Select Meshes to Export")
        self.setStyleSheet("""
            QDialog {
                background-color: #F3F8FD;
            }
            QListWidget {
                background-color: #FFFFFF;
                color: #676A7D;
                padding: 10px;
            }
            QListWidget::item {
                padding: 10px;
            }
            QPushButton {
                height: 45px;
            }
            QCheckBox {
                color: #2E3146;
                padding: 4px 2px;
            }
        """)

        # Fixed dialog size (disable resizing).
        self.setFixedSize(400, 500)

        # Set layout with 10px margins on all sides.
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # Create and configure the list widget.
        self.list_widget = QtWidgets.QListWidget()
        self.list_widget.setSelectionMode(QtWidgets.QAbstractItemView.MultiSelection)
        for node in child_nodes:
            item = QtWidgets.QListWidgetItem(node)
            self.list_widget.addItem(item)
        self.list_widget.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.list_widget.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        layout.addWidget(self.list_widget)

        # ✅ Add: checkbox to export as a single FBX
        self.combine_checkbox = QtWidgets.QCheckBox("Export All in One File")
        self.combine_checkbox.setToolTip("Exports the selected meshes into a single FBX file.")
        self.combine_checkbox.setChecked(False)  # Default: Export as individual files
        self.combine_checkbox.setStyleSheet("""
            QCheckBox {
                color: #2E3146;
                padding: 4px 2px;
            }
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
            }
            QCheckBox::indicator:unchecked {
                border: 1px solid #aaa;
                background-color: #FFFFFF;
            }
            QCheckBox::indicator:checked {
                border: 1px solid #00aaff;
                background-color: #00aaff;
            }
        """)        
        layout.addWidget(self.combine_checkbox)

        self.adjust_list_widget_size(child_nodes)

        # Buttons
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

        self.ok_button.clicked.connect(self._on_ok_clicked)
        self.cancel_button.clicked.connect(self.reject)

    # (Selection Validation Example: Warning when nothing is selected)
    def _on_ok_clicked(self):
        selected_items = self.get_selected_items()
        if not selected_items:
            QtWidgets.QMessageBox.warning(
                self, "No Selection", "Please select one or more meshes to export."
            )
            return

        self.accept()

    def get_selected_items(self):
        """Return the list of selected mesh names."""
        return [i.text() for i in self.list_widget.selectedItems()]

    def is_single_fbx_checked(self):
        """Return True if 'Export All in One File' is checked."""
        return self.combine_checkbox.isChecked()

    # Existing function, appears to be in use, so we'll keep it as is.
    def adjust_list_widget_size(self, child_nodes):
        # Keep internal implementation if necessary
        pass

    def export_combined_fbx(self, selected_items):
        print("✅ Export to a single FBX:", selected_items)
        # Add actual export logic here

    def export_individual_fbx(self, selected_items):
        """Function to export selected meshes as individual FBX files"""
        print("📦 Export as individual FBX:", selected_items)
        # Add actual export logic here    
        
    


class InstantTooltipStyle(QtWidgets.QProxyStyle):
    """
    Proxy style that shortens the tooltip wake-up delay so hints appear almost instantly.
    """

    def styleHint(self, hint, option=None, widget=None, returnData=None):
        # Wake-up delay: 0 = immediate, 100 = 0.1 s
        if hint == QtWidgets.QStyle.SH_ToolTip_WakeUpDelay:
            return 100
        # Time the tooltip remains after the cursor stops: 1000 ms = 1 s
        if hint == QtWidgets.QStyle.SH_ToolTip_FallAsleepDelay:
            return 1000
        return super().styleHint(hint, option, widget, returnData)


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
    _, _, vdir, sdir, *_ = sys.argv
    intoZOI().ensure_pretendard_fonts(Path(vdir), Path(sdir))
    intoZOI()._safe_exit()


if __name__ == '__main__':
    if '--admin-install' in sys.argv:
        _admin_install_entry()
    else:
        show()