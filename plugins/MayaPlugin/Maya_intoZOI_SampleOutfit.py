# ─────────────────────────────────────────────────────────────────────────────
# Sample Outfit Window for intoZOI ModKit (Maya)
# ─────────────────────────────────────────────────────────────────────────────
import os
import sys

# ─────────────────────────────────────────────────────────────────────────────
# Maya imports
# ─────────────────────────────────────────────────────────────────────────────
try:
    import maya.cmds as cmds
except ImportError:
    cmds = None
    print("[SampleOutfit] Warning: Maya cmds module not available")

# ─────────────────────────────────────────────────────────────────────────────
# PySide imports (try PySide6 first, fallback to PySide2)
# ─────────────────────────────────────────────────────────────────────────────
try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from PySide6.QtUiTools import QUiLoader
    _QT_VER = 6
except ImportError:
    try:
        from PySide2 import QtCore, QtGui, QtWidgets
        from PySide2.QtUiTools import QUiLoader
        _QT_VER = 5
    except ImportError as e:
        raise ImportError(
            "Neither PySide6 nor PySide2 could be imported. "
            "Make sure your Python environment contains Qt for Python."
        ) from e

# ─────────────────────────────────────────────────────────────────────────────
# Get script directory and import Dir package
# ─────────────────────────────────────────────────────────────────────────────
script_dir = os.path.dirname(os.path.abspath(__file__))
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)

try:
    from Dir import (UIDir_intoZOI_SampleOutfit, UIDir_intoZOI_CSS,
                     ClothDataDir_Male, ClothDataDir_Female, ClothDataDir_Child)
except ImportError as e:
    print(f"[SampleOutfit] Failed to import Dir package: {e}")


class SampleOutfitWindow(QtWidgets.QMainWindow):
    """
    Sample Outfit selection window for Maya.
    Allows users to browse and import sample outfits from a library.
    """
    
    def __init__(self, parent=None):
        super(SampleOutfitWindow, self).__init__(parent)
        
        # Window flags
        self.setWindowFlags(QtCore.Qt.Window)
        self.setWindowTitle('Sample Outfit Library')
        
        # ------------------------------------------------------------------
        # Window size settings
        # ------------------------------------------------------------------
        self.initial_width = 740
        self.initial_height = 1095
        
        # Force the window to stay at the designed size
        self.setFixedSize(self.initial_width, self.initial_height)
        self.setMinimumSize(self.initial_width, self.initial_height)
        
        # Load the UI
        self.init_ui()
        
        # Connect signals
        self.create_connections()
        
        # Apply stylesheet if available
        self.apply_stylesheet()
        
        # Load outfit buttons for each page
        self.load_outfit_buttons()
    
    def init_ui(self):
        """
        Load the Sample Outfit UI file and cache important widgets.
        """
        loader = QUiLoader()
        uifile = QtCore.QFile(UIDir_intoZOI_SampleOutfit)
        
        if not uifile.exists():
            print(f"Sample Outfit UI file not found: {UIDir_intoZOI_SampleOutfit}")
            return
        
        uifile.open(QtCore.QFile.ReadOnly)
        self.tool = loader.load(uifile, parentWidget=None)
        uifile.close()
        
        if not self.tool:
            print("Failed to load Sample Outfit UI.")
            return
        
        # Set as central widget
        self.setCentralWidget(self.tool)
        
        # ───────────────────────────────────────────────────────────────
        # Cache important widgets
        # ───────────────────────────────────────────────────────────────
        
        # Radio buttons for character type selection
        self.MaleRadioBtn = self.tool.findChild(QtWidgets.QRadioButton, 'MaleRadioBtn')
        self.FemaleRadioBtn = self.tool.findChild(QtWidgets.QRadioButton, 'FemaleRadioBtn')
        self.ChildRadioBtn = self.tool.findChild(QtWidgets.QRadioButton, 'ChildRadioBtn')
        
        # Replace Outfit checkbox
        self.ReplaceOutfit_CB = self.tool.findChild(QtWidgets.QCheckBox, 'ReplaceOutfit_CB')
        
        # Clear Outfit button
        self.ClearOutfitBtn = self.tool.findChild(QtWidgets.QPushButton, 'ClearOutfitBtn')
        
        # Stacked widget and its pages
        self.stackedWidget = self.tool.findChild(QtWidgets.QStackedWidget, 'stackedWidget')
        self.MaleAreaPage = self.tool.findChild(QtWidgets.QWidget, 'MaleAreaPage')
        self.FemaleAreaPage = self.tool.findChild(QtWidgets.QWidget, 'FemaleAreaPage')
        self.ChildAreaPage = self.tool.findChild(QtWidgets.QWidget, 'ChildAreaPage')
        
        # Set Male as default
        if self.MaleRadioBtn:
            self.MaleRadioBtn.setChecked(True)
        if self.stackedWidget and self.MaleAreaPage:
            self.stackedWidget.setCurrentWidget(self.MaleAreaPage)
        
        # Set ReplaceOutfit_CB as checked by default
        if self.ReplaceOutfit_CB:
            self.ReplaceOutfit_CB.setChecked(True)
        
        # ───────────────────────────────────────────────────────────────
        # Apply UI styling
        # ───────────────────────────────────────────────────────────────
        self.apply_ui_styling()
        
        print("[SampleOutfit] UI initialized successfully")
    
    def apply_ui_styling(self):
        """
        Apply custom styling to UI elements.
        """
        # Style radio buttons
        radio_font = QtGui.QFont('Pretendard', 22)
        radio_font.setWeight(QtGui.QFont.Medium)
        
        radio_style = """
            QRadioButton {
                font-family: 'Pretendard', sans-serif;
                font-size: 22px;
                font-weight: 500;
                spacing: 11px;
                padding: 5px;
                color: #676A7D;
            }
            QRadioButton::indicator {
                width: 27px;
                height: 27px;
                border: 2px solid #CBD3DF;
                border-radius: 13px;
                background: #FFFFFF;
            }
            QRadioButton::indicator:checked {
                border: 2px solid #82C1FA;
                background: qradialgradient(
                    spread:pad,
                    cx:0.5, cy:0.5,
                    fx:0.5, fy:0.5,
                    radius:0.5,
                    stop:0 #82C1FA,
                    stop:0.58 #82C1FA,
                    stop:0.581 #FFFFFF,
                    stop:1 #FFFFFF
                );
            }
        """
        
        if self.MaleRadioBtn:
            self.MaleRadioBtn.setFont(radio_font)
            self.MaleRadioBtn.setStyleSheet(radio_style)
        
        if self.FemaleRadioBtn:
            self.FemaleRadioBtn.setFont(radio_font)
            self.FemaleRadioBtn.setStyleSheet(radio_style)
        
        if self.ChildRadioBtn:
            self.ChildRadioBtn.setFont(radio_font)
            self.ChildRadioBtn.setStyleSheet(radio_style)
        
        # Style checkbox
        if self.ReplaceOutfit_CB:
            checkbox_font = QtGui.QFont('Pretendard', 22)
            checkbox_font.setWeight(QtGui.QFont.Medium)
            self.ReplaceOutfit_CB.setFont(checkbox_font)
            
            checkbox_style = """
                QCheckBox {
                    font-family: 'Pretendard', sans-serif;
                    font-size: 22px;
                    font-weight: 500;
                    spacing: 11px;
                    padding: 5px;
                    color: #676A7D;
                }
                QCheckBox::indicator {
                    width: 27px;
                    height: 27px;
                    border: 2px solid #CBD3DF;
                    border-radius: 5px;
                    background: #FFFFFF;
                }
                QCheckBox::indicator:checked {
                    background: #82C1FA;
                    border: 2px solid #82C1FA;
                }
            """
            self.ReplaceOutfit_CB.setStyleSheet(checkbox_style)
        
        # Style Clear Outfit button
        if self.ClearOutfitBtn:
            clear_font = QtGui.QFont('Pretendard', 22)
            clear_font.setWeight(QtGui.QFont.Medium)
            self.ClearOutfitBtn.setFont(clear_font)
            
            clear_btn_style = """
                QPushButton {
                    font-family: 'Pretendard', sans-serif;
                    font-size: 22px;
                    font-weight: 500;
                    color: #FFFFFF;
                    background-color: #82C1FA;
                    border: 2px solid #6DB0F0;
                    border-radius: 8px;
                    padding: 10px 20px;
                    min-height: 45px;
                }
                QPushButton:hover {
                    background-color: #1B7FF5;
                    border: 2px solid #1B7FF5;
                }
                QPushButton:pressed {
                    background-color: #1B7FF5;
                    border: 2px solid #1B7FF5;
                }
            """
            self.ClearOutfitBtn.setStyleSheet(clear_btn_style)
        
        # Apply background color to main tool widget
        if self.tool:
            self.tool.setStyleSheet("""
                QWidget {
                    background-color: #F3F8FD;
                }
            """)
        
        # Apply background color to pages
        page_style = """
            QWidget {
                background-color: #F3F8FD;
            }
        """
        
        if self.MaleAreaPage:
            self.MaleAreaPage.setStyleSheet(page_style)
        
        if self.FemaleAreaPage:
            self.FemaleAreaPage.setStyleSheet(page_style)
        
        if self.ChildAreaPage:
            self.ChildAreaPage.setStyleSheet(page_style)
        
        # Restore LogoArea and its children styles
        logo_area = self.tool.findChild(QtWidgets.QWidget, 'LogoArea')
        if logo_area:
            logo_area.setStyleSheet("""
                QWidget#LogoArea {
                    background-color: transparent;
                    background-image: url('UI/Source/TitleBG.svg');
                    background-repeat: no-repeat;
                    background-position: left center;
                    background-size: contain;
                    opacity: 0.4;
                }
                QLabel#inZOILogo {
                    background-color: transparent;
                    background-image: url('UI/Source/inZOI_BI_White.svg');
                    background-repeat: no-repeat;
                    background-position: center;
                    background-size: contain;
                    opacity: 1;
                    color: transparent;
                }
                QLabel#DCCToolLogo {
                    image: url('UI/Source/Maya_Icon.svg');
                    padding: 15px 0px 15px 0px;
                    background: transparent;
                }
                QLabel#PlugInLogo {
                    background-color: transparent;
                    opacity: 1;
                    color: #000000;
                    font-family: 'Pretendard', sans-serif;
                    font-size: 24px;
                    font-weight: 700;
                }
            """)

    
    def create_connections(self):
        """
        Connect radio buttons to page switching functionality and Clear Outfit button.
        """
        if self.MaleRadioBtn:
            self.MaleRadioBtn.toggled.connect(self.on_male_selected)
        
        if self.FemaleRadioBtn:
            self.FemaleRadioBtn.toggled.connect(self.on_female_selected)
        
        if self.ChildRadioBtn:
            self.ChildRadioBtn.toggled.connect(self.on_child_selected)
        
        if self.ClearOutfitBtn:
            self.ClearOutfitBtn.clicked.connect(self.on_clear_outfit_clicked)
    
    def on_male_selected(self, checked):
        """
        Switch to Male outfit page when Male radio button is selected.
        """
        if checked and self.stackedWidget and self.MaleAreaPage:
            self.stackedWidget.setCurrentWidget(self.MaleAreaPage)
            print("[SampleOutfit] Switched to Male page")
    
    def on_female_selected(self, checked):
        """
        Switch to Female outfit page when Female radio button is selected.
        """
        if checked and self.stackedWidget and self.FemaleAreaPage:
            self.stackedWidget.setCurrentWidget(self.FemaleAreaPage)
            print("[SampleOutfit] Switched to Female page")
    
    def on_child_selected(self, checked):
        """
        Switch to Child outfit page when Child radio button is selected.
        """
        if checked and self.stackedWidget and self.ChildAreaPage:
            self.stackedWidget.setCurrentWidget(self.ChildAreaPage)
            print("[SampleOutfit] Switched to Child page")
    
    def prompt_character_mismatch(self, target_type, existing_type):
        """
        Show warning when trying to import outfit for different character type.
        No "Keep Scene" option - only Save/Don't Save/Cancel.
        
        Args:
            target_type: Character type selected (Male/Female/Child)
            existing_type: Character type that already exists in scene
            
        Returns:
            "save_and_clear", "no_save_and_clear", or "cancel"
        """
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
        
        msg = QtWidgets.QMessageBox(self)
        msg.setIcon(QtWidgets.QMessageBox.Warning)
        msg.setWindowTitle("Character Type Mismatch")
        msg.setText(
            f"Character type mismatch detected!\n\n"
            f"Existing: {existing_type} outfit\n"
            f"Selected: {target_type} outfit\n\n"
            f"Do you want to save the current file before importing?\n"
            f"Importing will clear the existing scene."
        )
        msg.setStyleSheet(common_css)
        
        # Add buttons: Save, Don't Save, Cancel (NO Keep Scene)
        save_btn = msg.addButton("Save", QtWidgets.QMessageBox.AcceptRole)
        nosave_btn = msg.addButton("Don't Save", QtWidgets.QMessageBox.DestructiveRole)
        cancel_btn = msg.addButton("Cancel", QtWidgets.QMessageBox.RejectRole)
        
        msg.setDefaultButton(None)
        msg.exec_()
        clicked = msg.clickedButton()
        
        if clicked is None or clicked is cancel_btn:
            return "cancel"
        
        if clicked is save_btn:
            # Save then clear
            current_file = cmds.file(query=True, sceneName=True)
            if current_file:
                # File already has a name, just save
                cmds.file(save=True)
            else:
                # Ask for save location
                fd = QtWidgets.QFileDialog(self)
                fd.setWindowTitle("Save Maya File")
                fd.setAcceptMode(QtWidgets.QFileDialog.AcceptSave)
                fd.setNameFilter("Maya Binary (*.mb);;Maya ASCII (*.ma)")
                if not fd.exec_():
                    return "cancel"
                save_path = fd.selectedFiles()[0]
                cmds.file(rename=save_path)
                if save_path.lower().endswith(".ma"):
                    cmds.file(save=True, type="mayaAscii")
                else:
                    cmds.file(save=True, type="mayaBinary")
            # Clear scene
            cmds.file(new=True, force=True)
            return "save_and_clear"
        
        elif clicked is nosave_btn:
            # Clear without saving
            cmds.file(new=True, force=True)
            return "no_save_and_clear"
        
        return "cancel"

    
    def load_outfit_buttons(self):
        """
        Load outfit thumbnails and create buttons for each character type page.
        """
        # Load Male outfits
        if self.MaleAreaPage:
            self.create_outfit_buttons_for_page(
                self.MaleAreaPage,
                ClothDataDir_Male,
                "Male"
            )
        
        # Load Female outfits
        if self.FemaleAreaPage:
            self.create_outfit_buttons_for_page(
                self.FemaleAreaPage,
                ClothDataDir_Female,
                "Female"
            )
        
        # Load Child outfits
        if self.ChildAreaPage:
            self.create_outfit_buttons_for_page(
                self.ChildAreaPage,
                ClothDataDir_Child,
                "Child"
            )
    
    def create_outfit_buttons_for_page(self, page_widget, cloth_dir, character_type):
        """
        Create dynamic outfit buttons for a specific page.
        
        Args:
            page_widget: The QWidget page to add buttons to
            cloth_dir: Directory containing outfit folders
            character_type: "Male", "Female", or "Child"
        """
        if not os.path.exists(cloth_dir):
            print(f"[SampleOutfit] ClothData directory not found: {cloth_dir}")
            return
        
        # Create scroll area
        scroll_area = QtWidgets.QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)  # Disable horizontal scroll
        
        # Create container widget
        container_widget = QtWidgets.QWidget()
        
        # Create grid layout
        grid_layout = QtWidgets.QGridLayout(container_widget)
        grid_layout.setSpacing(10)
        grid_layout.setAlignment(QtCore.Qt.AlignTop | QtCore.Qt.AlignHCenter)
        
        # Button settings
        button_size = 210
        icon_size = 210
        columns = 3
        
        # Scan outfit folders
        outfit_folders = []
        try:
            for item in os.listdir(cloth_dir):
                item_path = os.path.join(cloth_dir, item)
                if os.path.isdir(item_path):
                    thumbnail_path = os.path.join(item_path, "Thumbnail.png")
                    if os.path.exists(thumbnail_path):
                        outfit_folders.append((item, item_path, thumbnail_path))
        except Exception as e:
            print(f"[SampleOutfit] Error scanning {cloth_dir}: {e}")
            return
        
        # Custom sort function: category order first, then alphabetically
        category_order = ['top', 'outer', 'full', 'bottom', 'under', 'shoes', 'acc']
        
        def get_category_priority(outfit_tuple):
            """Extract category from folder name and return its priority."""
            folder_name = outfit_tuple[0]  # First element is the folder name
            folder_lower = folder_name.lower()
            for idx, category in enumerate(category_order):
                if f'_{category}_' in folder_lower or folder_lower.startswith(category):
                    return (idx, folder_name)  # (priority, name)
            return (len(category_order), folder_name)  # Unknown category goes to end
        
        outfit_folders.sort(key=get_category_priority)
        
        print(f"[SampleOutfit] Found {len(outfit_folders)} outfits for {character_type}")
        
        # Create buttons
        for idx, (outfit_folder, outfit_path, thumbnail_path) in enumerate(outfit_folders):
            row = idx // columns
            col = idx % columns
            
            # Create button
            btn = QtWidgets.QPushButton()
            btn.setFixedSize(button_size, button_size)
            btn.setIconSize(QtCore.QSize(icon_size, icon_size))
            
            # Set thumbnail icon
            icon = QtGui.QIcon(thumbnail_path)
            btn.setIcon(icon)
            
            # Style button
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #FFFFFF;
                    border: none;
                    border-radius: 10px;
                }
                QPushButton:hover {
                    background-color: #D6EEFF;
                }
                QPushButton:pressed {
                    background-color: #A9D6FF;
                }
            """)
            
            # Connect button click
            btn.clicked.connect(
                lambda checked=False, path=outfit_path, folder=outfit_folder: 
                self.on_outfit_button_clicked(path, folder)
            )
            
            grid_layout.addWidget(btn, row, col)
        
        # Set container as scroll area widget
        scroll_area.setWidget(container_widget)
        
        # Set scroll area as page layout
        page_layout = QtWidgets.QVBoxLayout(page_widget)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.addWidget(scroll_area)
    
    def on_outfit_button_clicked(self, outfit_path, outfit_folder):
        """
        Import the selected outfit FBX file.
        
        Args:
            outfit_path: Full path to the outfit folder
            outfit_folder: Name of the outfit folder
        """
        # Determine character type from currently selected radio button
        character_type = None
        if self.MaleRadioBtn and self.MaleRadioBtn.isChecked():
            character_type = "Male"
        elif self.FemaleRadioBtn and self.FemaleRadioBtn.isChecked():
            character_type = "Female"
        elif self.ChildRadioBtn and self.ChildRadioBtn.isChecked():
            character_type = "Child"
        
        # Check for different character type joint
        if character_type:
            # Step 1: Check if SAME type body exists (by Body_Onemesh name)
            same_type_body = None
            
            # Find all meshes in scene
            all_meshes = cmds.ls(type='mesh')
            body_meshes = []
            
            for mesh in all_meshes:
                # Get transform node
                transform = cmds.listRelatives(mesh, parent=True, fullPath=True)
                if transform:
                    transform_name = transform[0].split('|')[-1]  # Get short name
                    if '_Body_Onemesh' in transform_name:
                        body_meshes.append(transform_name)
            
            print(f"[SampleOutfit] Found body meshes: {body_meshes}")
            
            # Check for same gender body
            same_type_body_name = f"{character_type}_Body_Onemesh"
            if same_type_body_name in body_meshes:
                same_type_body = same_type_body_name
                print(f"[SampleOutfit] Same type body '{same_type_body}' found - no warning needed")
            
            # Step 2: Only show warning if SAME type doesn't exist AND different type exists
            if not same_type_body:
                valid_types = {'Male', 'Female', 'Child', 'Baby'}
                different_type_bodies = []
                
                for body_mesh in body_meshes:
                    # Extract gender from body mesh name (e.g., "Male_Body_Onemesh" -> "Male")
                    for vtype in valid_types:
                        if body_mesh.startswith(vtype + '_Body_Onemesh'):
                            if vtype != character_type:
                                different_type_bodies.append(vtype)
                            break
                
                if different_type_bodies:
                    # Different character type exists and NO same type - show warning
                    print(f"[SampleOutfit] Different type body found: {different_type_bodies[0]}")
                    choice = self.prompt_character_mismatch(character_type, different_type_bodies[0])
                    
                    if choice == "cancel":
                        print(f"[SampleOutfit] Import cancelled by user")
                        return
                    elif choice == "save_and_clear":
                        print(f"[SampleOutfit] Save and clear selected")
                        # Scene will be cleared by prompt_character_mismatch
                    elif choice == "no_save_and_clear":
                        print(f"[SampleOutfit] Don't save and clear selected")
                        # Scene is already cleared by prompt_character_mismatch
        
        # Construct FBX file path: SKM_ + folder_name + .fbx
        fbx_filename = f"SKM_{outfit_folder}.fbx"
        fbx_file_path = os.path.join(outfit_path, fbx_filename)
        
        if not os.path.exists(fbx_file_path):
            print(f"[SampleOutfit] FBX file not found: {fbx_file_path}")
            cmds.warning(f"FBX file not found: {fbx_filename}")
            return
        
        print(f"[SampleOutfit] Importing outfit: {fbx_filename}")
        
        # Check Replace mode
        replace_mode = self.ReplaceOutfit_CB.isChecked() if self.ReplaceOutfit_CB else False
        
        # If Replace mode, delete existing outfits in CLOTH_SAMPLE group
        if replace_mode:
            if cmds.objExists("CLOTH_SAMPLE"):
                # Get all children of CLOTH_SAMPLE group
                children = cmds.listRelatives("CLOTH_SAMPLE", children=True, fullPath=True) or []
                for child in children:
                    if cmds.objExists(child):
                        cmds.delete(child)
                        print(f"[SampleOutfit] Deleted existing outfit: {child}")
                print(f"[SampleOutfit] Replace mode: Deleted {len(children)} existing outfit(s)")
            else:
                print("[SampleOutfit] Replace mode: No CLOTH_SAMPLE group found, nothing to replace")
        
        try:
            # Temporarily rename existing MOD group to prevent Maya from merging into it
            existing_mod = None
            if cmds.objExists("MOD"):
                existing_mod = "MOD"
                temp_mod_name = cmds.rename("MOD", "MOD_TEMP_KEEP")
                print(f"[SampleOutfit] Temporarily renamed existing MOD to {temp_mod_name}")
            
            # Import FBX file
            before = set(cmds.ls(assemblies=True))
            self.import_fbx_file(fbx_file_path)
            after = set(cmds.ls(assemblies=True))
            
            new_objs = list(after - before)
            if not new_objs:
                print("[SampleOutfit] No new objects imported")
                # Restore MOD if it was renamed
                if existing_mod and cmds.objExists("MOD_TEMP_KEEP"):
                    cmds.rename("MOD_TEMP_KEEP", "MOD")
                return
            
            print(f"[SampleOutfit] Imported {len(new_objs)} top-level object(s)")
            print(f"[SampleOutfit] DEBUG - New objects: {new_objs}")
            
            # Handle MOD group - merge into existing CLOTH_SAMPLE or rename
            # Find the MOD group that was just imported (should be in new_objs)
            mod_group = None
            for obj in list(new_objs):
                obj_short_name = obj.split('|')[-1]  # Get short name without path
                print(f"[SampleOutfit] DEBUG - Checking object: {obj} (short: {obj_short_name})")
                if cmds.objExists(obj) and (obj_short_name == "MOD" or obj_short_name.startswith("MOD")):
                    # This is the newly imported MOD group (or MOD1, MOD2 if renamed by Maya)
                    mod_group = obj
                    print(f"[SampleOutfit] DEBUG - Found MOD group: {mod_group}")
                    break
            
            if mod_group:
                # Check if CLOTH_SAMPLE group already exists
                if cmds.objExists("CLOTH_SAMPLE"):
                    # CLOTH_SAMPLE exists - move MOD's children into CLOTH_SAMPLE, then delete MOD
                    mod_children = cmds.listRelatives(mod_group, children=True, fullPath=True) or []
                    print(f"[SampleOutfit] DEBUG - MOD children: {mod_children}")
                    for child in mod_children:
                        cmds.parent(child, "CLOTH_SAMPLE")
                    cmds.delete(mod_group)
                    print(f"[SampleOutfit] Merged newly imported MOD contents into existing CLOTH_SAMPLE group")
                    cloth_group = "CLOTH_SAMPLE"
                else:
                    # CLOTH_SAMPLE doesn't exist - rename MOD to CLOTH_SAMPLE
                    cloth_group = cmds.rename(mod_group, "CLOTH_SAMPLE")
                    print(f"[SampleOutfit] Renamed newly imported '{mod_group}' to '{cloth_group}'")
                
                new_objs.remove(mod_group)
                
                # Get children from CLOTH_SAMPLE group
                children = cmds.listRelatives(cloth_group, children=True, fullPath=True) or []
                
                # Find imported joint and meshes from CLOTH_SAMPLE group children
                imported_joint = None
                imported_meshes = []
                
                for child in children:
                    if cmds.objExists(child):
                        if cmds.objectType(child) == "joint":
                            imported_joint = child
                        elif cmds.objectType(child) == "transform":
                            # Check if it has mesh shape
                            shapes = cmds.listRelatives(child, shapes=True, fullPath=True) or []
                            if shapes and cmds.objectType(shapes[0]) == "mesh":
                                imported_meshes.append(child)
            
            # Restore the temporarily renamed MOD group AFTER processing the new MOD
            if existing_mod and cmds.objExists("MOD_TEMP_KEEP"):
                cmds.rename("MOD_TEMP_KEEP", "MOD")
                print(f"[SampleOutfit] Restored original MOD group")
            
            if not mod_group:
                # No MOD group, find objects directly
                imported_joint = None
                imported_meshes = []
                
                for obj in new_objs:
                    if cmds.objExists(obj):
                        if cmds.objectType(obj) == "joint":
                            imported_joint = obj
                        elif cmds.objectType(obj) == "transform":
                            # Check if it has mesh shape
                            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
                            if shapes and cmds.objectType(shapes[0]) == "mesh":
                                imported_meshes.append(obj)
            
            print(f"[SampleOutfit] Found joint: {imported_joint}")
            print(f"[SampleOutfit] Found {len(imported_meshes)} mesh(es)")
            
            # Handle joint (armature) - outfits always have joints
            if imported_joint and character_type:
                # Check if same character type joint exists in scene
                same_type_joint = None
                if cmds.objExists(character_type):
                    obj_type = cmds.objectType(character_type)
                    if obj_type == "joint":
                        same_type_joint = character_type
                        print(f"[SampleOutfit] Same type joint '{character_type}' found - will merge")
                
                if same_type_joint:
                    # Merge: re-parent meshes to existing joint, then delete imported joint
                    for mesh in imported_meshes:
                        if cmds.objExists(mesh):
                            cmds.parent(mesh, same_type_joint)
                    # Delete imported joint
                    if cmds.objExists(imported_joint):
                        cmds.delete(imported_joint)
                    print(f"[SampleOutfit] Merged into existing joint '{same_type_joint}'")
                else:
                    # No matching joint exists - rename imported joint to character type
                    if cmds.objExists(imported_joint):
                        cmds.rename(imported_joint, character_type)
                        print(f"[SampleOutfit] Renamed joint to '{character_type}'")
            elif imported_joint:
                print(f"[SampleOutfit] Warning: Joint found but character_type not determined")
            else:
                print(f"[SampleOutfit] Warning: No joint found in imported outfit")
            
            # TODO: Stage 3 - Add group management (equivalent to Blender collections)
            
            print(f"[SampleOutfit] Successfully imported: {fbx_filename}")
            
        except Exception as e:
            print(f"[SampleOutfit] Error importing outfit: {e}")
            import traceback
            traceback.print_exc()
            cmds.warning(f"Failed to import outfit: {str(e)}")
    
    def import_fbx_file(self, fbx_path):
        """
        Import FBX file using Maya's FBX importer with preset.
        Based on Maya_intoZOI.py's import_fbx_file method.
        
        Args:
            fbx_path: Full path to the FBX file
        """
        try:
            import maya.mel as mel
        except ImportError:
            print("[SampleOutfit] Maya mel module not available")
            return
        
        # Get FBX preset path from Dir
        try:
            from Dir import FBXImportPreset
        except ImportError:
            print("[SampleOutfit] Failed to import FBXImportPreset")
            return
        
        mel.eval("FBXImportShowUI -v false")
        
        # Load fbxmaya plugin
        if not cmds.pluginInfo("fbxmaya", q=True, loaded=True):
            try:
                cmds.loadPlugin("fbxmaya")
            except Exception as e:
                print(f"[SampleOutfit] Cannot load fbxmaya: {e}")
                return
        
        # Reset and load import preset
        mel.eval("FBXResetImport()")
        if not os.path.exists(FBXImportPreset):
            print("[SampleOutfit] Import preset not found")
            return
        
        preset_posix = FBXImportPreset.replace("\\", "/")
        mel.eval(f'FBXLoadImportPresetFile -f "{preset_posix}"')
        mel.eval('FBXImportSetTake -takeIndex -1')
        
        # Import FBX
        try:
            fbx_posix = fbx_path.replace("\\", "/")
            mel.eval(f'FBXImport -f "{fbx_posix}"')
            print(f"[SampleOutfit] Imported FBX: {fbx_posix}")
        except Exception as e:
            print(f"[SampleOutfit] FBX import failed: {e}")
            raise
        finally:
            mel.eval("FBXResetImport()")

    def on_clear_outfit_clicked(self):
        """
        Clear all outfits from CLOTH_SAMPLE group.
        If no body exists (no *_Body_Onemesh), also delete root joints.
        """
        if not cmds:
            print("[SampleOutfit] Error: Maya cmds module not available")
            return
        
        print("[SampleOutfit] Clearing sample outfits...")
        
        # Check if body exists (by looking for *_Body_Onemesh)
        all_meshes = cmds.ls(type='mesh')
        body_meshes = []
        
        for mesh in all_meshes:
            transform = cmds.listRelatives(mesh, parent=True, fullPath=True)
            if transform:
                transform_name = transform[0].split('|')[-1]
                if '_Body_Onemesh' in transform_name:
                    body_meshes.append(transform_name)
        
        body_exists = len(body_meshes) > 0
        print(f"[SampleOutfit] Body exists: {body_exists} (found {len(body_meshes)} body mesh(es))")
        
        # Delete CLOTH_SAMPLE group
        if cmds.objExists("CLOTH_SAMPLE"):
            cmds.delete("CLOTH_SAMPLE")
            print("[SampleOutfit] Deleted CLOTH_SAMPLE group and all sample outfits")
        else:
            print("[SampleOutfit] No CLOTH_SAMPLE group found")
        
        # If no body exists, also delete root joints
        if not body_exists:
            # Find all root joints
            all_joints = cmds.ls(type='joint')
            root_joints = [j for j in all_joints if not cmds.listRelatives(j, parent=True, type='joint')]
            
            for root_joint in root_joints:
                if cmds.objExists(root_joint):
                    cmds.delete(root_joint)
                    print(f"[SampleOutfit] Deleted root joint: {root_joint}")
            
            if root_joints:
                print(f"[SampleOutfit] Deleted {len(root_joints)} root joint(s) (no body found)")
        else:
            print(f"[SampleOutfit] Kept root joints (body exists)")

    
    def apply_stylesheet(self):
        """
        Apply the same CSS stylesheet as the main window.
        """
        try:
            if os.path.exists(UIDir_intoZOI_CSS):
                with open(UIDir_intoZOI_CSS, 'r', encoding='utf-8') as f:
                    stylesheet = f.read()
                self.setStyleSheet(stylesheet)
                print("[SampleOutfit] Stylesheet applied successfully")
        except Exception as e:
            print(f"[SampleOutfit] Failed to apply stylesheet: {e}")
