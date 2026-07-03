# dcc_plugins

DCC (Digital Content Creation) plugin package for inZOI ModKit.
Supports inZOI character customization workflows in Blender and Autodesk Maya.

## Included Plugins

| Plugin | Supported Versions | Python |
|--------|--------------------|--------|
| **Blender** | 3.6 LTS / 4.5 LTS / 5.0 / 5.1 | 3.10 ~ 3.13 |
| **Maya** | 2022 / 2023 / 2024 / 2025 | 3.7 ~ 3.11 |

> **Supported OS: Windows only**

---

## Release Notes

### Blender Plugin

| Version | Date | File | SHA-256 | Notes |
|---------|------|------|---------|-------|
| 202606 | 2026-07-02 | `BlenderPlugin.zip` | `d1171747ee46c3e30ca2f6c1d6ced626922aafebc4cddfa9824f8ce07ce2df82` | Added **Face** tab (MetaHuman eyebrow/beard modding support):<br>• **Face Import** — import MetaHuman face FBX<br>• **Attach to Face** — auto-rig facial parts such as eyebrows and beard<br>• **Material Cleanup** — auto-clean face, eyebrow, and beard materials<br>• **Apply NeckLine Skin Weights** — auto-apply neck seam skin weights (face modding only)<br>• **Open ModKit Assets** — quick shortcut to the ModKit sample asset folder |
| 202603 | 2026-04-28 | `BlenderPlugin.zip` | `d1171747ee46c3e30ca2f6c1d6ced626922aafebc4cddfa9824f8ce07ce2df82` | Initial release |

> The SHA-256 above is updated automatically at publish time. The same checksum is also written to `plugins/SHA256SUMS.txt`.

### Maya Plugin

| Version | Date | Notes |
|---------|------|-------|
| 202606 | 2026-07-02 | Added **Face** tab (MetaHuman eyebrow/beard modding support):<br>• **Face Import** — import MetaHuman face FBX<br>• **Attach to Face** — auto-rig facial parts such as eyebrows and beard<br>• **Material Cleanup** — auto-clean face, eyebrow, and beard materials<br>• **Apply NeckLine Skin Weights** — auto-apply neck seam skin weights (face modding only)<br>• **Open ModKit Assets** — quick shortcut to the ModKit sample asset folder |
| 202603 | 2026-04-28 | Initial release |

---

## Installation

### Blender

1. Install `BlenderPlugin.zip` via **Edit > Preferences > Add-ons > Install** in Blender.
2. Enable **inZOI ModKit** in the add-on list.
3. PySide6 will be installed automatically on first launch. Administrator privileges may be required.

### Maya

1. Drag and drop `Maya_intoZOI_Install.py` into the Maya viewport.
2. Restart Maya — an **inZOI ModKit** button will appear on the shelf.

---

## Licenses

### This Software

| Target | License |
|--------|---------|
| Plugin source code (`plugins/`) | MIT License |
| All included assets (3D assets, FBX, preset files, etc.) | CC0 1.0 Universal |

See [`LICENSE`](./LICENSE) for the full MIT license text.

Included assets are released under **CC0 1.0 Universal**.
The copyright holder waives all copyright and related rights to these works worldwide.
They may be used, copied, modified, distributed, or commercialized without permission.
Full text: <https://creativecommons.org/publicdomain/zero/1.0/>

---

## Third-Party License Notices

### LGPL-3.0

Full license text: <https://www.gnu.org/licenses/lgpl-3.0.html>

#### PySide6

- **Version**: 6.9.2
- **Used in**: Blender plugin — GUI framework
- **Copyright**: © 2022 The Qt Company Ltd.
- **Source**: <https://code.qt.io/cgit/pyside/pyside-setup.git/>

#### PySide2

- **Version**: Bundled with Autodesk Maya (Maya 2022 ~ 2024)
- **Used in**: Maya plugin — GUI framework
- **Copyright**: © 2018 The Qt Company Ltd.
- **Source**: <https://code.qt.io/cgit/pyside/pyside-setup.git/>

#### shiboken6 / shiboken2

- **Version**: Bundled with PySide6 / PySide2 respectively
- **Used in**: Qt–C++ binding runtime
- **Copyright**: © 2022 The Qt Company Ltd.
- **Source**: <https://code.qt.io/cgit/pyside/pyside-setup.git/>

---

### GPL-2.0-or-later

#### Blender Python API (bpy)

- **Version**: Compatible with Blender 3.6 ~ 5.1
- **Copyright**: © Blender Foundation
- **Source**: <https://projects.blender.org/blender/blender>

---

### SIL Open Font License 1.1

#### Pretendard

- **Version**: 1.3.9
- **Copyright**: © 2021 Kil Hyung-jin
- **Source**: <https://github.com/orioncactus/pretendard>

---

## Contact

For bug reports and inquiries, please open a **GitHub Issue**.
