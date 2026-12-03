<div align="center">
  <img src="assets/logo.png" alt="ADHD-Tint Logo" width="84" height="84" />
  <h1>ADHD透卡 · ADHD-Tint Desktop</h1>
  <p><strong>面向 ADHD 与P人的跨平台（macOS & Windows）全屏鼠标穿透阅读透卡</strong></p>
  <p>在 PDF、Word、WPS、微信读书、Notion、浏览器、VS Code 等任意桌面应用上方叠加护眼彩色透卡或通透毛玻璃专注视窗，支持 <strong>2D 空间指纹 1:1 粘字滚动同步</strong>，100% 不影响点击、选字与滚动。</p>

  <p>
    <a href="README.md">中文文档</a> ·
    <a href="README_EN.md">English</a> ·
    <a href="../../releases">下载最新版本 (Releases)</a>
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

## 🎬 实机效果演示

<table>
  <tr>
    <td width="50%" align="center">
      <img src="assets/demo-stripes-scroll.gif" alt="彩色透卡 1:1 粘字滚动演示" width="100%" /><br />
      <strong>彩色透卡 · 1:1 粘字同步滚动 + 可调白分割线</strong><br />
      <sub>森系护眼低饱和暖橘默认配色，滚轮滑动时透卡像印在纸上一样紧贴文字</sub>
    </td>
    <td width="50%" align="center">
      <img src="assets/demo-focus-window.gif" alt="专注视窗通透毛玻璃演示" width="100%" /><br />
      <strong>专注视窗 · 通透原生毛玻璃 60fps 随鼠聚焦</strong><br />
      <sub>周边文字柔和虚化不抢眼，中间阅读槽 100% 水晶清晰，完整保留顶/底留白</sub>
    </td>
  </tr>
</table>

---

## 🎨 全新玻璃白轻盈界面

<div align="center">
  <img src="assets/ui-showcase.png" alt="ADHD-Tint 玻璃白轻盈界面三联展示" width="100%" />
</div>

- **极简玻璃白设计**：纯白轻盈面板 + 1px 精致细边 + 一体式填充滑块条（支持点击、拖拽与滚轮微调），全程零 `px` 视觉干扰。
- **跨分辨率百分比自适应**：默认开启即全屏（`100%`），支持 `20% ~ 100%` 任意宽度与 `0% ~ 100%` 贴边水平移动；透卡行高支持 `4% ~ 68%`（拉到最大在任意 768p / 1080p / 2K / 4K 显示器上均清晰呈现 1–2 块大透卡）。
- **双模式独立浓度**：彩色透卡与专注视窗各自独立记忆 `5% ~ 100%` 浓度（初始化默认均为舒适的 **`40%`**），调整互不干扰。

---

## ✨ 核心特性（macOS & Windows 双平台同步）

### 1. 两大专注阅读模式
- **彩色透卡（Color Stripes）**
  - **2D 8 列空间指纹 1:1 视觉滚动同步**：采用基于 NumPy 水平差分 2D 空间指纹的关键帧锚点追踪，配合次峰唯一性检验、滚轮方向锁与切文档静默冷却——天然免疫水平彩色透卡与白色分割线，有效杜绝跨文档跳变与屏闪。
  - **透卡白色分割线可调**：支持 **`无 / 极细 / 细 / 中 / 粗 / 加粗`** 6 档自由调节，采用色块透气留缝 + 轻柔白光光学处理，清晰区隔色带且绝不遮挡文字。
  - 支持上下微调（精准避开压字）、顶部/底部留白与深色屏幕适配。
- **专注视窗（Focus Window）**
  - **通透原生毛玻璃虚化** + **100% 水晶纯透明阅读槽**（也支持柔和底色或经典暗色压暗模式），高浓度下依然保持通透磨砂轮廓，绝不发白死黑。
  - **完整保留顶部 & 底部留白**：自动避让菜单栏、标签栏与任务栏。
  - 60fps 随鼠标平滑移动，支持一键**定格视窗**与 `上移` / `下移` 逐行步进。

### 2. 默认森系护眼配色 + 内联选色 & 永久收藏
- 5 套高辨识护眼预设：**森系护眼（默认，低饱和暖陶土橘 `#c98a5b`）、冷暖交替、蓝黄双色、晴空撞色、糖果多巴胺**。
- 5 枚集成勾选色块：点右下角圆标启用/禁用（1–5 色自由组合），点色块主体在面板内就地展开极简取色抽屉（14 枚精选护眼色豆 + 水平彩虹色相滑条），支持一键**换序**与内联命名**收藏**。

### 3. 顺手细节 · 全局快捷键 · 100% 本地离线
- **直觉式「开 / 关」按钮**：透卡运行中显示「关」（想关即点关），关闭时高亮显示「开」（想开即点开）。
- **全局快捷键**：
  - **macOS**：`⌥+T` 一键开/关透卡 · `⌥+P` 唤出/收起面板
  - **Windows**：`Alt+T` 一键开/关透卡（冲突时自动顺延 `Ctrl+Alt+T` / `Alt+Shift+T`）
- **macOS 收起变悬浮微标**：面板收起后自动在右上角变为一颗 `38×38` 可拖拽贴边的玻璃白三色微标（单击展开、右键菜单、也可一键藏回菜单栏），彻底解决刘海屏或菜单项较多的应用挤占顶部菜单栏找不到入口的问题。
- **Windows 开发日志一键直达**：面板底部与系统托盘内置「开发日志」入口，快速查看 `%APPDATA%\ADHD-Tint\debug.log`。
- **中 / 英双语一键实时切换**，**100% 本地离线运行，无任何网络请求与数据上传**。

---

## 📊 平台特性对比

| 特性 | macOS 版（`macos/`） | Windows 版（`windows/`） |
| :--- | :--- | :--- |
| **底层技术** | 原生 AppKit + Quartz + NumPy | PySide6 (Qt 6) + Win32 API + mss + NumPy |
| **1:1 画面视觉同步** | `CGWindowListCreateImage` + 2D 8 列空间指纹（需在录屏列表授权一次 `python3`） | 异步 Raw Input + `mss` + 2D 8 列空间指纹（**免授权，0 屏闪，开箱即用**） |
| **专注视窗毛玻璃** | 单层通透原生 `NSVisualEffectView`（60fps 零漂移） | **Win10**：GPU 零延迟 `BLURBEHIND` + 柔和雾色（彻底告别 Win10 移动漂移）<br/>**Win11**：原生双窗 Acrylic 磨砂 |
| **快捷入口** | 紧凑菜单栏图标 + 收起变可拖拽悬浮微标 + `⌥+T` / `⌥+P` | 系统托盘图标 + `Alt+T` 全局热键 + 一键开发日志 |
| **分发形态** | `ADHD-Tint.app`（轻量，依赖本机 Python 3） | 绿色免安装目录包 `ADHD-Tint-Windows-v1.0.0.zip`（解压秒开 `ADHD-Tint.exe`，免装 Python） |
| **配置保存路径** | `~/Library/Application Support/ADHD-Tint/config.json` | `%APPDATA%\ADHD-Tint\config.json` |

---

## 🚀 安装与使用

### 🍎 macOS 版（macOS 12.0+，Apple Silicon & Intel）
1. 从 [Releases](../../releases) 下载 `ADHD-Tint-macOS-v1.0.0.zip`，解压得到 `ADHD-Tint.app`；
2. 安装 Python 3 运行依赖：
   ```bash
   pip3 install -r macos/requirements.txt
   ```
3. 双击启动 `ADHD-Tint.app`（首次打开若提示未识别开发者，右键 → **打开**）。
4. **开启 1:1 画面视觉同步（仅一次）**：前往 **系统设置 → 隐私与安全性 → 录屏与系统录音**，在列表中打开 `python3`（与 `ADHD-Tint`）开关，退出并重启一次应用即可丝滑跟手。

源码运行或本地重新打包：
```bash
python3 macos/src/app.py
# 或一键构建 Ad-Hoc 签名版 .app：
bash macos/scripts/build_app.sh
```

### 🪟 Windows 版（Windows 10 2004+ & Windows 11）
1. 从 [Releases](../../releases) 下载 `ADHD-Tint-Windows-v1.0.0.zip`，解压整个文件夹后直接双击内部的 **`ADHD-Tint.exe`** 即可秒开（无需安装 Python）；
   > 若首次打开出现 Windows Defender SmartScreen 提示，点击「更多信息 → 仍要运行」即可。
2. 无需额外系统授权，开箱即享 1:1 粘字滚动同步与通透毛玻璃；点击右下角系统托盘图标或按 `Alt+T` 随时操控。

源码运行或本地打包绿色目录包：
```powershell
pip install -r windows/requirements.txt
python windows/src/app.py

# 本地打包绿色目录版 ADHD-Tint.exe：
pip install pyinstaller
.\windows\scripts\build_win.ps1
```

---

## 🔐 隐私承诺

画面视觉同步仅在检测到鼠标滚轮滚动后的短暂窗口期（约 0.95 秒）内，于**本地内存**截取一小块正文窄条计算 2D 垂直像素位移。**静止时 0 截屏、0 耗电，绝不录屏、不存图、不收集任何数据、无任何网络请求。**

---

## 📁 项目结构

```text
ADHD-Tint/
├── .github/workflows/
│   └── build-windows.yml        # GitHub Actions 云端自动构建 Windows .exe
├── macos/                       # macOS 原生版源码与 .app 打包脚本
├── windows/                     # Windows 原生版源码与 .exe 打包脚本
├── assets/
│   ├── logo.png                 # 品牌图标
│   ├── cover.png                # 跨平台展示封面
│   ├── ui-showcase.png          # 玻璃白轻盈界面三联展示图
│   ├── demo-stripes-scroll.gif  # 彩色透卡 1:1 粘字滚动动态演示
│   └── demo-focus-window.gif    # 专注视窗通透毛玻璃动态演示
├── README.md
├── README_EN.md
└── LICENSE
```

---

## 📄 开源协议

基于 [MIT License](LICENSE) 开源。如果它帮到了你，欢迎点个 ⭐ Star 或提交 Issue / PR！
