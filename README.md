
<div align="center">

# 📱 RemoteLink 🖥️
**一个基于 Python + Flask 的局域网手机反控电脑系统**

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-2.x-lightgrey.svg)](https://flask.palletsprojects.com/)
[![Android](https://img.shields.io/badge/Android-API%2024%2B-green.svg)](https://developer.android.com/)

告别局域网串流软件的繁琐配置，只需在手机安装 APP，输入电脑 IP或打开浏览器访问链接，即可享受流畅的远程控制体验。

</div>

---

## 🚀 快速开始 (Quick Start)

> 💡 **新手必看**：只需要 3 分钟，按照以下步骤即可体验。

| 步骤 | 操作说明 |
| :--- | :--- |
| **1. 准备** | 下载 Release 中的 `RemoteLink.zip` 和 `RemoteLink.apk`。 |
| **2. 电脑端** | 解压并双击运行 exe，点击“启动控制”，**记住弹窗显示的 IP 地址**。 |
| **3. 手机端** | 手机连接**同一 WiFi**，打开 App 输入 IP 地址，即可开始控制！ |

<details>
<summary><b>👉 点此展开：本地源码运行教程 (开发者)</b></summary>

### 1. 电脑端环境准备
确保电脑已安装 Python 3.8 及以上版本：
`pip install flask flask-cors pyautogui pyperclip pillow waitress`

### 2. 启动电脑控制端
- 运行源码：`python main.py`
- 在弹出的界面中点击 **“启动控制”**，建议设置访问密码保护隐私。
- 记住界面上显示的 IP 地址（例如：`http://192.168.1.100:5000`）。

### 3. 手机网页直连
无需安装 App，手机浏览器直接输入电脑 IP 即可操作。
</details>

---

## ✨ 核心特性 (Features)

<details>
<summary><b>⚡ 超低延迟与性能优化</b></summary>

- 基于 MJPEG 视频流技术，提供高达 **40fps** 的流畅画面。
- 动态请求合并（`requestAnimationFrame` + `sendBeacon`），极大降低操作延迟。
- 服务端使用 `pyautogui` 截屏，`waitress` 作为生产级服务器保障并发。
</details>

<details>
<summary><b>🖱️ 精准触控与手势映射</b></summary>

| 手机操作 | 电脑响应 |
| :--- | :--- |
| 单指轻点屏幕 | 鼠标左键单击 |
| 快速连点两下 | 鼠标左键双击 |
| 长按屏幕 (0.5s) | 鼠标右键单击 |
| 单指按住并滑动 | 鼠标左键拖拽（移动窗口等） |
| 双指上下滑动 | 鼠标滚轮滚动 |
| 点击底部 `⌨` 图标 | 弹出输入框，发送文字至电脑 |
</details>

<details>
<summary><b>👁️ 实时光标与双向文字</b></summary>

- **光标同步**：手机屏幕上实时叠加显示电脑鼠标的真实位置，所见即所得。
- **文字输入**：支持在手机端呼出输入框，直接发送文字到电脑（自动 Ctrl+V），并附带“退格键”功能。
- **UI 设计**：现代化浅色毛玻璃设计，全屏沉浸式体验，无多余干扰。
</details>

---

## 🛠️ 编译与打包 (Build)

<details>
<summary><b>📦 打包电脑端 EXE (PyInstaller)</b></summary>

使用 PyInstaller 将 Python 脚本和图标打包为单文件（无控制台）：
`pyinstaller -w -i icon.ico --add-data "icon.ico;." --collect-all pyautogui main.py`
> 生成的文件位于 `dist/` 目录下。
</details>


---

## ⚠️ 常见问题与注意事项

> **1. 为什么手机连不上电脑？**
> - 请确保手机和电脑连接的是**同一个路由器 (同一局域网)**。
> - 检查 Windows 防火墙，确保允许 Python 或你的 exe 程序通过“专用网络”。
> - 如果是公司或学校 WiFi，可能开启了 AP 隔离（设备间无法互访），建议用手机开热点给电脑连接。

> **2. 杀毒软件报毒怎么办？**
> - 使用 PyInstaller 打包的程序常被误报。请将生成的 exe 加入杀毒软件白名单。

> **3. 安全提示**
> - 请务必在电脑端设置**访问密码**，避免在同一公共网络下被他人恶意控制。

---
<div align="center">
<i>如果这个项目对你有帮助，请点个 ⭐ Star 支持一下！</i>
</div>
