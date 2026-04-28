# dcc_plugins

DCC (Digital Content Creation) plugin package for inZOI ModKit.
Supports inZOI character customization workflows in Blender and Autodesk Maya.

## Included Plugins

| Plugin | Supported Versions | Python |
|--------|--------------------|--------|
| **Blender** | 3.6 LTS / 4.5 LTS / 5.0 / 5.1 | 3.10 ~ 3.13 |
| **Maya** | 2022 / 2023 / 2024 / 2025 | 3.7 ~ 3.11 |

---

## Release Notes

### Blender Plugin

| Version | Date | File | SHA-256 |
|---------|------|------|---------|
| v1.0.0 | 2026-04-28 | `BlenderPlugin.zip` | `c809da64` |

### Maya Plugin

| Version | Date | Notes |
|---------|------|-------|
| v1.0.0 | 2026-04-28 | Initial release |

---

## Installation

> **Supported OS: Windows only**
> Path definitions and font installation routines are Windows-specific.

### Blender

> Administrator privileges may be required on first launch for Pretendard font installation into `C:\Windows\Fonts`. A UAC prompt will appear automatically if needed.

1. Install `BlenderPlugin.zip` via **Edit > Preferences > Add-ons > Install** in Blender.
2. Enable **inZOI ModKit** in the add-on list.
3. PySide6 will be installed automatically on first launch.

### Maya

> Administrator privileges may be required on first launch for Pretendard font installation into `C:\Windows\Fonts`. A UAC prompt will appear automatically if needed.

1. Drag and drop `Maya_intoZOI_Install.py` into the Maya viewport.
2. Restart Maya — an **inZOI ModKit** button will appear on the shelf.

---

## Third-Party License Notices

This software incorporates the following open-source libraries and components.

---

### LGPL-3.0 License Notices

The following libraries are distributed under the **GNU Lesser General Public License v3.0 (LGPL-3.0)**.

Full license text: <https://www.gnu.org/licenses/lgpl-3.0.html>

---

#### PySide6

- **Version**: 6.9.2
- **Used in**: Blender plugin — GUI framework
- **Copyright**: © 2022 The Qt Company Ltd.
- **License**: LGPL-3.0
- **Source code**: <https://code.qt.io/cgit/pyside/pyside-setup.git/>
- **Homepage**: <https://www.qt.io/qt-for-python>

PySide6 is the official Python binding for the Qt framework. Software that links against this library must comply with the terms of LGPL-3.0.

---

#### PySide2

- **Version**: Bundled with Maya (Maya 2022 ~ 2024)
- **Used in**: Maya plugin — GUI framework (Python 3 environment)
- **Copyright**: © 2018 The Qt Company Ltd.
- **License**: LGPL-3.0
- **Source code**: <https://code.qt.io/cgit/pyside/pyside-setup.git/>
- **Homepage**: <https://www.qt.io/qt-for-python>

The PySide2 library bundled with Autodesk Maya 2022–2024 is used for the Maya plugin GUI. Distribution is handled by Autodesk Maya under the terms of LGPL-3.0.

---

#### shiboken6 / shiboken2

- **Version**: Matching version bundled with PySide6 / PySide2
- **Used in**: Qt–C++ binding runtime for PySide
- **Copyright**: © 2022 The Qt Company Ltd.
- **License**: LGPL-3.0
- **Source code**: <https://code.qt.io/cgit/pyside/pyside-setup.git/>

shiboken is the C++ binding generation tool and runtime library distributed alongside PySide.

---

### GPL-3.0 License Notices

The following libraries or modules are distributed under the **GNU General Public License v3.0 (GPL-3.0)**.

Full license text: <https://www.gnu.org/licenses/gpl-3.0.html>

---

#### Qt Framework (GPL-only modules)

- **Version**: Qt 6.x (for PySide6) / Qt 5.x (for PySide2)
- **Copyright**: © 2024 The Qt Company Ltd.
- **License**: GPL-3.0 (for the modules listed below)
- **Source code**: <https://code.qt.io/>
- **Homepage**: <https://www.qt.io/>

Certain Qt framework modules are available exclusively under **GPL-3.0** and are not offered under LGPL-3.0. Any software that directly uses these modules must comply with the full terms of GPL-3.0.

Examples of GPL-3.0-only Qt modules:
- Qt Charts
- Qt Data Visualization
- Qt Virtual Keyboard
- Qt Network Authorization

Full list of GPL-3.0-only modules: <https://www.qt.io/product/features#js-6-3>

---

#### Blender Python API (bpy)

- **Version**: Compatible with Blender 3.6 ~ 5.1
- **Copyright**: © Blender Foundation
- **License**: GPL-2.0-or-later
- **Source code**: <https://projects.blender.org/blender/blender>
- **Homepage**: <https://www.blender.org/>

Blender is distributed under GPL-2.0-or-later. Add-ons that use the Blender Python API (`bpy`) must be distributed under a GPL-compatible license. This Blender plugin complies with that requirement.

---

## Other Open-Source Notices

### Pretendard Font

- **Version**: 1.3.9
- **Copyright**: © 2021 Kil Hyung-jin
- **License**: SIL Open Font License 1.1 (OFL-1.1)
- **Source code**: <https://github.com/orioncactus/pretendard>

---

## Contact

For license-related inquiries, please contact the development team.
