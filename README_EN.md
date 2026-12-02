<div align="center">
  <img src="assets/logo.png" alt="ADHD-Tint Logo" width="84" height="84" />
  <h1>ADHD-Tint Desktop (macOS & Windows)</h1>
  <p><strong>Native Click-Through Reading Overlay & Frosted Focus Window for macOS and Windows</strong></p>
  <p>Add translucent color stripes or a real-time frosted-glass focus window over <strong>any desktop app</strong> — PDFs, Word, Notion, browsers, e-readers, and code editors — with <strong>1:1 local visual scroll sync</strong> and zero interference with clicks or text selection.</p>

  <p>
    <a href="README.md">中文文档</a> ·
    <a href="README_EN.md">English</a>
  </p>

  <p>
    <img src="https://img.shields.io/badge/macOS-12.0%2B%20(Apple%20Silicon%20%26%20Intel)-18181b?style=flat-square&logo=apple&logoColor=white" alt="macOS 12+" />
    <img src="https://img.shields.io/badge/Windows-10%20(2004%2B)%20%26%2011-0078d4?style=flat-square&logo=windows&logoColor=white" alt="Windows 10/11" />
    <img src="https://img.shields.io/badge/Privacy-100%25%20Local%20%26%20Offline-10b981?style=flat-square" alt="100% Local" />
    <img src="https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square" alt="MIT License" />
  </p>

  <br />
  <img src="assets/cover.png" alt="ADHD-Tint Desktop Preview Banner" width="100%" />
</div>

---

## ✨ Why ADHD-Tint Desktop?

Dense walls of black-and-white text in PDFs, contracts, e-books, and long technical documents frequently cause visual stress, line skipping, and losing track of your place for ADHD and easily distracted readers.

**ADHD-Tint Desktop** brings click-through translucent reading overlays and a frosted-glass focus window to **both macOS and Windows**, working across every desktop application completely offline.

---

## 🎯 Key Features

### 1. Two Focused Reading Modes
- **Color Stripes**
  - Translucent evenly spaced color bands that anchor your eyes line by line without breaking document layout.
  - **1:1 Local Visual Scroll Sync**: Powered by an anchor-based 1D Normalized Cross-Correlation (NCC) tracker (~0.4ms per frame in NumPy). Stripes lock 1:1 to scrolling text inside PDFs, browsers, Word, Notion, and e-readers — halting cleanly at page bounds and supporting split-screen reading.
  - Adjustable stripe height (`32px–360px`), opacity, and vertical alignment.
- **Focus Window**
  - Real-time **frosted-glass peripheral blur** paired with a **100% crystal-clear reading slot** (optional soft tint or classic dark dim mode) and subtle 22px gradient edge shadows.
  - Smooth 60fps mouse tracking, one-click **Lock Window**, and `↑ Up` / `↓ Down` stepping.

### 2. Inline Color Drawer & Saved Custom Palettes
- 5 curated eye-friendly palettes: **Warm & Cool, Blue & Amber, Clear Sky, Soft Dopamine, Forest Calm**.
- Click any color chip to open an **inline color drawer** (14 quick swatches + rainbow hue bar), toggle 1–5 active colors, and shuffle order instantly.
- Click **`+ Save`** to permanently name and store custom palettes locally.

### 3. Ergonomic & 100% Offline
- **Full Click-Through**: Never blocks clicks, text selection, or keyboard input; Per-Monitor DPI aware.
- **Menu Bar / System Tray Resident**: Runs quietly without cluttering your Dock or Taskbar.
- **Instant Bilingual UI (`EN / 中文`)** with zero network requests and zero telemetry.

---

## 📊 Platform Comparison

| Feature | macOS (`macos/`) | Windows (`windows/`) |
| :--- | :--- | :--- |
| **Native Stack** | AppKit + Quartz + NumPy | PySide6 (Qt 6) + Win32 API + mss + NumPy |
| **1:1 Visual Scroll Sync** | `CGWindowListCreateImage` (one-time Screen Recording toggle for `python3`) | `WDA_EXCLUDEFROMCAPTURE` + `mss` (**works out of the box, no prompt**) |
| **Frosted Focus Window** | Native `NSVisualEffectView` | Dual Acrylic blur overlay windows (best on Win11; dim mode always available) |
| **Distribution** | `ADHD-Tint.app` (requires Python 3 deps) | Standalone `ADHD-Tint.exe` (auto-built via GitHub Actions, no Python needed) |
| **Config Path** | `~/Library/Application Support/ADHD-Tint/config.json` | `%APPDATA%\ADHD-Tint\config.json` |

---

## 🚀 Installation & Usage

### 🍎 macOS
1. Download `ADHD-Tint-macOS-v1.0.0.zip` from [Releases](../../releases) and unzip `ADHD-Tint.app`.
2. Install Python 3 runtime dependencies:
   ```bash
   pip3 install -r macos/requirements.txt
   ```
3. Launch `ADHD-Tint.app`. To enable 1:1 visual scroll sync, open **System Settings → Privacy & Security → Screen & System Audio Recording**, toggle **`python3`** (and `ADHD-Tint`) ON in the top list, and reopen the app.

Build from source:
```bash
python3 macos/src/app.py
bash macos/scripts/build_app.sh
```

### 🪟 Windows (Windows 10 2004+ / Windows 11)
1. Download `ADHD-Tint-Windows-v1.0.0.zip` from [Releases](../../releases), unzip, and run **`ADHD-Tint.exe`** (standalone executable, no Python installation required).
2. Works out of the box with 1:1 visual scroll sync; click the system tray icon anytime to reopen controls.

Run or build from source:
```powershell
pip install -r windows/requirements.txt
python windows/src/app.py

pip install pyinstaller
.\windows\scripts\build_win.ps1
```

---

## 🔐 Privacy Guarantee

Visual scroll sync samples a small vertical strip purely in **local RAM** only during active scrolling (~1.25s window, 0 captures when idle). Nothing is ever recorded, saved to disk, or transmitted over the network.

---

## 📄 License

Released under the [MIT License](LICENSE). Contributions and feedback are welcome!
