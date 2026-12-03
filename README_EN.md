<div align="center">
  <img src="assets/logo.png" alt="ADHD-Tint Logo" width="84" height="84" />
  <h1>ADHD-Tint Desktop (macOS & Windows)</h1>
  <p><strong>Native Click-Through Reading Overlay & Translucent Frosted Focus Window for ADHD & Easily Distracted Readers</strong></p>
  <p>Overlay translucent eye-friendly color stripes or a real-time frosted-glass focus window over <strong>any desktop app</strong> — PDFs, Word, WPS, Notion, browsers, e-readers, and code editors — with <strong>2D visual 1:1 scroll sync</strong> and zero interference with clicks or text selection.</p>

  <p>
    <a href="README.md">中文文档</a> ·
    <a href="README_EN.md">English</a> ·
    <a href="../../releases">Download Latest (Releases)</a>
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

## 🎬 Live Demos

<table>
  <tr>
    <td width="50%" align="center">
      <img src="assets/demo-stripes-scroll.gif" alt="Color Stripes 1:1 Visual Scroll Sync Demo" width="100%" /><br />
      <strong>Color Stripes · 1:1 Visual Scroll Sync + Adjustable White Divider</strong><br />
      <sub>Forest Calm default palette locks seamlessly to scrolling text like tinted highlights printed on paper</sub>
    </td>
    <td width="50%" align="center">
      <img src="assets/demo-focus-window.gif" alt="Frosted Focus Window 60fps Demo" width="100%" /><br />
      <strong>Focus Window · Translucent Native Frosted Blur at 60fps</strong><br />
      <sub>Softly blurs peripheral clutter while keeping a 100% crystal-clear reading slot with top & bottom margins</sub>
    </td>
  </tr>
</table>

---

## 🎨 Glass-White Minimalist Interface

<div align="center">
  <img src="assets/ui-showcase.png" alt="ADHD-Tint Glass-White UI Showcase" width="100%" />
</div>

- **Light, Crisp Glass-White UI**: Compact top bar + integrated fill-slider bars (click, drag, or scroll) with **zero `px` clutter**.
- **Resolution-Independent Ratios**: Opens full-screen (`100%`) by default with `20%–100%` width & `0%–100%` edge-to-edge horizontal positioning. Stripe height (`4%–68%`) guarantees 1–2 large blocks at maximum on any monitor (768p / 1080p / 2K / 4K).
- **Independent Dual-Mode Opacity**: Color Stripes and Focus Window each store their own `5%–100%` opacity (both defaulting to a comfortable **`40%`**).

---

## ✨ Key Features

### 1. Two Focused Reading Modes
- **Color Stripes**
  - **2D 8-Column Spatial Fingerprint 1:1 Scroll Sync**: Anchor-based horizontal-diff NCC tracking with secondary-peak uniqueness checks, scroll-direction locking, and click-to-switch-document cooldown — mathematically immune to horizontal stripes & white dividers, eliminating flicker and false jumps.
  - **Adjustable White Stripe Divider**: 6 smooth levels (**`Off / Hair / Thin / Med / Thick / Bold`**) rendered with subtle airy spacing so text crossing stripe boundaries remains crisp and legible.
  - Vertical micro-alignment, top/bottom margins, and dark screen mode.
- **Focus Window**
  - **Translucent Native Frosted Blur** paired with a **100% crystal-clear reading slot** (optional soft slot tint or classic dark dim mode) — stays airy and readable in outline even at high opacity without turning solid white/black.
  - Preserves both **Top Margin & Bottom Margin** to stay clear of menu bars, tabs, and taskbars.
  - Smooth 60fps cursor tracking, one-click **Lock Slot**, and `Up` / `Down` stepping.

### 2. Forest Calm Default + Inline Picker & Saved Palettes
- 5 curated eye-friendly palettes: **Forest Calm (default, muted terracotta `#c98a5b`), Warm & Cool, Blue & Amber, Clear Sky, Soft Dopamine**.
- 5 integrated swatch chips: click the corner badge to toggle 1–5 active colors, click any chip body to open the inline color drawer (14 curated swatches + rainbow hue strip), shuffle order, or save custom named palettes locally.

### 3. Ergonomic & 100% Offline
- **Action-First `On / Off` Button**: Shows `Off` while active (click to turn off) and highlights `On` while paused.
- **Global Hotkeys**:
  - **macOS**: `⌥+T` toggle overlay · `⌥+P` show/hide panel
  - **Windows**: `Alt+T` toggle overlay (auto-fallback `Ctrl+Alt+T` / `Alt+Shift+T`)
- **macOS Floating Mini Pill**: Collapsing the panel docks a draggable `38×38` glass-white mini pill in the top-right corner (click to reopen, right-click for menu) — never lose access even on notched MacBooks or apps with crowded menu bars.
- **Windows One-Click Debug Log**: Built-in rotating diagnostic log (`%APPDATA%\ADHD-Tint\debug.log`) accessible directly from the panel and tray menu.
- **Instant Bilingual UI (`EN / 中文`)** with zero network requests and zero telemetry.

---

## 📊 Platform Comparison

| Feature | macOS (`macos/`) | Windows (`windows/`) |
| :--- | :--- | :--- |
| **Native Stack** | AppKit + Quartz + NumPy | PySide6 (Qt 6) + Win32 API + mss + NumPy |
| **1:1 Visual Scroll Sync** | `CGWindowListCreateImage` + 2D 8-col fingerprint (one-time Screen Recording toggle for `python3`) | Async Raw Input + `mss` + 2D 8-col fingerprint (**out of the box, zero flicker**) |
| **Frosted Focus Window** | Single-layer translucent `NSVisualEffectView` (60fps zero drift) | **Win10**: Zero-lag GPU `BLURBEHIND` + soft tint (eliminates Win10 Acrylic move lag)<br/>**Win11**: Dual native Acrylic blur windows |
| **Quick Access** | Compact menu bar icon + draggable floating mini pill + `⌥+T` / `⌥+P` | System tray icon + `Alt+T` global hotkey + Debug Log |
| **Distribution** | `ADHD-Tint.app` (requires Python 3 deps) | Portable folder `ADHD-Tint-Windows-v1.0.0.zip` (fast startup `ADHD-Tint.exe`, no Python needed) |
| **Config Path** | `~/Library/Application Support/ADHD-Tint/config.json` | `%APPDATA%\ADHD-Tint\config.json` |

---

## 🚀 Installation & Usage

### 🍎 macOS (macOS 12.0+, Apple Silicon & Intel)
1. Download `ADHD-Tint-macOS-v1.0.0.zip` from [Releases](../../releases) and unzip `ADHD-Tint.app`.
2. Install Python 3 runtime dependencies:
   ```bash
   pip3 install -r macos/requirements.txt
   ```
3. Launch `ADHD-Tint.app` (right-click → **Open** on first launch if prompted).
4. **Enable 1:1 Visual Scroll Sync (one-time)**: Open **System Settings → Privacy & Security → Screen & System Audio Recording**, toggle **`python3`** (and `ADHD-Tint`) ON, then restart the app.

Run or build from source:
```bash
python3 macos/src/app.py
bash macos/scripts/build_app.sh
```

### 🪟 Windows (Windows 10 2004+ & Windows 11)
1. Download `ADHD-Tint-Windows-v1.0.0.zip` from [Releases](../../releases), extract the folder, and double-click **`ADHD-Tint.exe`** (no Python required).
   > If Windows SmartScreen appears on first launch, click **More info → Run anyway**.
2. Works out of the box with 1:1 visual scroll sync; use the system tray icon or `Alt+T` anytime.

Run or build from source:
```powershell
pip install -r windows/requirements.txt
python windows/src/app.py

pip install pyinstaller
.\windows\scripts\build_win.ps1
```

---

## 🔐 Privacy Guarantee

Visual scroll sync samples a small vertical strip purely in **local RAM** only during active wheel scrolling (~0.95s window, 0 captures when idle). Nothing is ever recorded, saved to disk, or transmitted over the network.

---

## 📄 License

Released under the [MIT License](LICENSE). Stars ⭐, issues, and pull requests are always welcome!
