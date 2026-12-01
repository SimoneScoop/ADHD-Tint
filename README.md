<div align="center">
  <img src="assets/icon.png" alt="ADHD-Tint Logo" width="84" height="84" />
  <h1>ADHD透卡 · ADHD-Tint Desktop</h1>
  <p><strong>面向 ADHD 与神经多样性读者的跨平台（macOS & Windows）全屏鼠标穿透阅读透卡</strong></p>
  <p>在 PDF、Word、WPS、微信读书、Notion、浏览器、VS Code 等任意桌面应用上方叠加护眼彩色透卡或柔光毛玻璃专注视窗，支持 <strong>1:1 本地画面视觉滚动同步</strong>，100% 不影响点击、选字与滚动。</p>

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
  <img src="assets/banner.png" alt="ADHD-Tint Desktop Preview Banner" width="100%" />
</div>

---

## ✨ 为什么做 ADHD-Tint 桌面版？

当你面对密密麻麻的黑白 PDF 论文、合同长文、电子书或技术文档时，视觉过载极易引发**串行、跳行、反复重读同一段却读不进脑子**。

在 Chrome 扩展版的基础上，**ADHD-Tint Desktop** 将这套轻量护眼透卡能力延伸到了 **macOS 与 Windows 整台桌面**：不再局限于浏览器，PDF 阅读器、Word、WPS、微信读书、Notion、代码编辑器都能获得丝滑的视觉锚定。

---

## 🎯 核心特性（macOS & Windows 双平台同步）

### 1. 极简两大核心模式（二选一）
- **彩色透卡（Color Stripes）**
  - 等高多色半透明横纹，为眼球提供清晰的空间锚点，有效防止阅读串行。
  - **1:1 本地画面视觉同步**：内置基于 **NumPy 1D 行边缘互相关（NCC）** 的关键帧锚点追踪引擎（单帧约 **0.4ms**）。在任意软件中滚动滚轮或拖动滚动条时，透卡 1:1 粘住文字同步移动，滚至页顶/页底自动停住，切窗口静默防跳。
  - 支持调节透卡行高（`32px ~ 360px`）、浓度、上下微调（避开压字）及左右分屏自动锁定当前窗口。
- **专注视窗（Focus Window）**
  - **柔光毛玻璃虚化周边** + **100% 纯透明水晶阅读槽**（也支持柔和底色或经典暗色压暗模式），带 22px 渐变柔边投影与 1px 精致边线。
  - 60fps 随鼠标平滑移动，支持一键**定格视窗**与 `↑ 上移` / `↓ 下移` 逐行步进。

### 2. 内联极简选色 + 永久收藏自定义配色
- 5 套高辨识护眼预设：**冷暖交替、蓝黄双色、晴空撞色、糖果多巴胺、森系护眼**。
- **点击任意色块**在面板内就地展开极简选色抽屉（14 枚精选护眼色豆 + 水平彩虹色相滑条），自由勾选 1~5 色与一键换序。
- 点击 **`+ 收藏`** 在面板内联命名保存，随时在下拉菜单切换、编辑或删除。

### 3. 100% 全局穿透 · 轻量离线
- **鼠标与键盘全穿透**：不拦截任何点击、划词与输入；支持多桌面空间与高分屏 DPI 缩放。
- **菜单栏 / 系统托盘常驻**：不占 Dock / 任务栏，一键收起「仅留透卡」，随时唤醒。
- **中 / 英双语一键实时切换**，**100% 本地离线运行，无任何网络请求**。

---

## 📊 平台特性对比

| 特性 | macOS 版（`macos/`） | Windows 版（`windows/`） |
| :--- | :--- | :--- |
| **底层技术** | 原生 AppKit + Quartz + NumPy | PySide6 (Qt 6) + Win32 API + mss + NumPy |
| **1:1 画面视觉同步** | `CGWindowListCreateImage`（需在录屏列表授权一次 `python3`） | `WDA_EXCLUDEFROMCAPTURE` + `mss`（**免手动授权，开箱即用**） |
| **专注视窗毛玻璃** | 原生 `NSVisualEffectView`（极其丝滑） | 双独立 Win32 Acrylic 毛玻璃窗（Win11 推荐，Win10 可切暗色压暗） |
| **分发形态** | `ADHD-Tint.app`（轻量，依赖本机 Python 3） | 独立绿色免安装 `ADHD-Tint.exe`（GitHub Actions 自动构建，免装 Python） |
| **配置保存路径** | `~/Library/Application Support/ADHD-Tint/config.json` | `%APPDATA%\ADHD-Tint\config.json` |

---

## 🚀 安装与使用

### 🍎 macOS 版
1. 从 [Releases](../../releases) 下载 `ADHD-Tint-macOS-v1.0.0.zip` 解压得到 `ADHD-Tint.app`；
2. 确保已安装 Python 3 依赖：
   ```bash
   pip3 install -r macos/requirements.txt
   ```
3. 双击启动 `ADHD-Tint.app`（首次打开若提示未识别开发者，右键 → **打开**）。
4. **开启 1:1 画面视觉同步（仅一次）**：前往 **系统设置 → 隐私与安全性 → 录屏与系统录音**，在**上方**列表打开 `python3`（与 `ADHD-Tint`）开关，退出并重启一次应用即可生效。

源码运行或本地重新打包：
```bash
python3 macos/src/app.py
# 或一键构建签名版 .app：
bash macos/scripts/build_app.sh
```

### 🪟 Windows 版（Windows 10 2004+ / Windows 11）
1. 从 [Releases](../../releases) 下载 `ADHD-Tint-Windows-v1.0.0.zip`，解压后直接双击 **`ADHD-Tint.exe`** 运行（无需安装 Python）；
   > 若首次打开出现 Windows Defender SmartScreen 提示，点击「更多信息 → 仍要运行」即可。
2. 无需额外授权，打开即享 1:1 画面视觉同步与全局鼠标穿透，点击右下角系统托盘图标可随时唤醒面板。

源码运行或本地打包 `.exe`：
```powershell
pip install -r windows/requirements.txt
python windows/src/app.py

# 本地打包单文件 ADHD-Tint.exe：
pip install pyinstaller
.\windows\scripts\build_win.ps1
```

---

## 🔐 隐私承诺

画面视觉同步仅在检测到滚轮或拖动滚动条后的短暂窗口期（约 1.25 秒）内，于**本地内存**截取一小块正文窄条计算 1D 垂直像素位移。**静止时 0 截屏、0 耗电，绝不录屏、不存图、不收集任何数据、无任何网络请求。**

---

## 📁 项目结构

```text
adhd-tint-desktop/
├── .github/workflows/
│   └── build-windows.yml    # GitHub Actions 云端自动构建 Windows .exe
├── macos/                   # macOS 原生版源码与 .app 打包脚本
├── windows/                 # Windows 原生版源码与 .exe 打包脚本
├── assets/
│   ├── icon.png             # 品牌图标
│   └── banner.png           # 跨平台展示封面
├── README.md
├── README_EN.md
└── LICENSE
```

---

## 📄 开源协议

基于 [MIT License](LICENSE) 开源。欢迎提交 Issue 或 PR！
