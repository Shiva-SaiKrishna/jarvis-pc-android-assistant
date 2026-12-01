<div align="center">

<img src="docs/images/jarvis-banner.svg" alt="J.A.R.V.I.S. PC & Android AI Assistant Core Banner" width="100%"/>

<br/>

# J.A.R.V.I.S. — PC & Android AI Assistant Core

**Just A Rather Very Intelligent System** — A futuristic, voice-activated Iron Man–inspired HUD desktop & web assistant for **Windows PC automation**, **Android ADB device control**, **real-time system telemetry**, and **dual-engine AI conversation**.

<p>
  <img src="https://img.shields.io/badge/Python-3.10%2B-00f0ff?style=for-the-badge&logo=python&logoColor=white&labelColor=061224" alt="Python"/>
  <img src="https://img.shields.io/badge/Flask-3.0-00f0ff?style=for-the-badge&logo=flask&logoColor=white&labelColor=061224" alt="Flask"/>
  <img src="https://img.shields.io/badge/Three.js-3D%20WebGL%20HUD-00f0ff?style=for-the-badge&logo=threedotjs&logoColor=white&labelColor=061224" alt="Three.js"/>
  <img src="https://img.shields.io/badge/Android-ADB%20Bridge-ff6c00?style=for-the-badge&logo=android&logoColor=white&labelColor=061224" alt="Android ADB"/>
  <img src="https://img.shields.io/badge/AI-Gemini%20%2B%20Ollama-9966ff?style=for-the-badge&logo=googlegemini&logoColor=white&labelColor=061224" alt="Gemini and Ollama"/>
  <img src="https://img.shields.io/badge/Desktop-PyWebView-00f0ff?style=for-the-badge&labelColor=061224" alt="PyWebView"/>
</p>

[Capabilities](#-core-capabilities) •
[Visual Showcase](#-visual-showcase) •
[Architecture](#-system-architecture) •
[Quick Start](#-quick-start) •
[Command Matrix](#-voice--text-command-matrix) •
[Configuration](#-configuration--security)

</div>

---

## ⚡ Core Capabilities

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>🎙️ 3D Holographic HUD & Voice Engine</h3>
      <ul>
        <li><b>Interactive 3D Arc Reactor:</b> Real-time Three.js particle core and cyber-grid reacting to idle, listening, reasoning, and speaking states.</li>
        <li><b>Hands-Free Wake Word:</b> Continuous Web Speech API recognition triggered by <code>"Jarvis"</code> or <code>"Wake up"</code> with spoken TTS feedback.</li>
        <li><b>Native Desktop Window:</b> Launch in any browser or as a standalone desktop window via <code>pywebview</code> (<code>gui.py</code>).</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🖥️ Windows PC Automation & Telemetry</h3>
      <ul>
        <li><b>Live Hardware Diagnostics:</b> Real-time CPU load, RAM allocation, disk capacity, OS platform, uptime, and battery/AC status via <code>psutil</code>.</li>
        <li><b>Smart App & Input Control:</b> Launch/close Windows apps (resolved via <code>PATH</code> & Windows Registry App Paths), type text, click, send hotkeys, and adjust volume.</li>
        <li><b>Screen Capture & Timers:</b> Instant PC screenshots rendered inline plus background reminder/timer scheduling.</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>📱 Android ADB & WhatsApp Bridge</h3>
      <ul>
        <li><b>USB & Wireless Wi-Fi ADB:</b> Auto-reconnects to saved phone IP (port <code>5555</code>) using Android Platform Tools.</li>
        <li><b>Remote Device Control:</b> Lock/unlock screen, check phone battery & model, adjust brightness, capture mobile screenshots, launch apps, and dial calls.</li>
        <li><b>Contact Sync & WhatsApp:</b> Sync Android contacts into <code>contacts.json</code> and dispatch WhatsApp messages/calls via ADB, WhatsApp Desktop, or WhatsApp Web.</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🧠 Dual AI Intelligence & Media Core</h3>
      <ul>
        <li><b>Google Gemini REST Core:</b> Primary conversational intelligence with multi-model fallback (<code>gemini-2.5-flash</code> → <code>gemini-2.0-flash</code>).</li>
        <li><b>Local Ollama Fallback:</b> Automatically routes queries to a local Ollama server (<code>127.0.0.1:11434</code>) when offline or rate-limited.</li>
        <li><b>Built-In Playback Core:</b> Searches YouTube and streams videos inside a floating HUD media player, plus Google & Amazon quick searches.</li>
      </ul>
    </td>
  </tr>
</table>

---

## 🖼️ Visual Showcase

<table>
  <tr>
    <th width="50%">Core Initialization Sequence</th>
    <th width="50%">Main HUD Telemetry & Command Console</th>
  </tr>
  <tr>
    <td align="center">
      <img src="docs/images/hud-init.png" alt="J.A.R.V.I.S. Core Initialization Screen" width="100%"/>
      <br/>
      <sub><i>Glitch-styled boot overlay with animated cyan loader ring and core activation trigger.</i></sub>
    </td>
    <td align="center">
      <img src="docs/images/hud-dashboard.png" alt="J.A.R.V.I.S. Main HUD Dashboard" width="100%"/>
      <br/>
      <sub><i>Live CPU/RAM/Disk gauges, 3D particle Arc Reactor, audio waveform, and Command Console.</i></sub>
    </td>
  </tr>
</table>

---

## 🏗️ System Architecture

<div align="center">
  <img src="docs/images/jarvis-architecture.svg" alt="J.A.R.V.I.S. System Architecture Diagram" width="100%"/>
</div>

<details>
<summary><b>View Request & Execution Flow (Mermaid)</b></summary>

```mermaid
flowchart LR
    User["🎙️ Voice / Text Input"] --> HUD["3D HUD Frontend<br/>(index.html + main.js)"]
    HUD -->|POST /api/command| Flask["Flask Core<br/>(app.py :5055)"]
    HUD -->|GET /api/stats| Stats["psutil Telemetry +<br/>Reminder Queue"]

    Flask --> Router{"Intent & Command Router"}
    Router -->|PC Tasks| PC["Windows Automation<br/>(App Paths, PyAutoGUI, Screenshot)"]
    Router -->|Web / Media| Web["Browser & YouTube<br/>Playback Core"]
    Router -->|Phone / WhatsApp| ADB["Android ADB Bridge<br/>(USB / Wi-Fi :5555)"]
    Router -->|Conversation| AI["Gemini REST API<br/>→ Local Ollama → Fallback"]
```

</details>

---

## 📁 Project Structure

```text
jarvis-pc-android-assistant/
├── app.py                        # Flask server, intent router, PC/ADB/AI handlers (port 5055)
├── gui.py                        # PyWebView native desktop wrapper launching localhost:5055
├── setup_adb.py                  # Automated downloader for Android platform-tools (ADB)
├── requirements.txt              # Python dependencies
├── contacts.example.json         # Sample contacts schema (copy/sync to contacts.json)
├── setup.bat                     # Windows venv creation & dependency installer
├── run.bat / run_app.bat         # One-click desktop app launchers
├── create_desktop_shortcut.bat   # Optional Windows Desktop shortcut generator
├── install_startup.bat           # Optional Windows Startup registration script
├── templates/
│   └── index.html                # JARVIS System HUD markup & settings modal
├── static/
│   ├── main.js                   # Three.js 3D reactor, Web Speech API, HUD & API client
│   ├── style.css                 # Cybernetic glassmorphic HUD styling & animations
│   └── screenshots/              # Runtime PC & phone screen captures (gitignored)
└── docs/
    └── images/                   # README banner, architecture diagram & HUD screenshots
```

---

## 🚀 Quick Start

### Prerequisites
- **Windows 10 / 11** with **Python 3.10+** installed and added to `PATH`
- **Google Chrome** or **Microsoft Edge** (for Web Speech API voice recognition)
- *(Optional)* **Android phone** with USB / Wireless Debugging enabled for ADB phone control
- *(Optional)* **Google Gemini API key** or local **Ollama** instance for AI conversation

### 1. Clone & Install

```powershell
git clone https://github.com/Shiva-SaiKrishna/jarvis-pc-android-assistant.git
cd jarvis-pc-android-assistant
```

Run the automated Windows setup script:

```bat
setup.bat
```

Or set up the virtual environment manually:

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. *(Optional)* Install Android ADB Platform Tools

```powershell
python setup_adb.py
```

This downloads and extracts `platform-tools/adb.exe` locally for phone & WhatsApp automation.

### 3. Launch J.A.R.V.I.S.

- **Native Desktop App (`PyWebView`):**
  ```bat
  run.bat
  ```
- **Web Server Only (Browser Mode):**
  ```powershell
  .\.venv\Scripts\python.exe app.py
  ```
  Then open **http://127.0.0.1:5055** in Chrome or Edge and click **INITIALIZE CORE**.

---

## 🎯 Voice & Text Command Matrix

Prefix any command with `"Jarvis ..."`, `"Hey Jarvis ..."`, or `"Please ..."`, or type directly in the Command Console:

| Category | Example Commands | Action Performed |
| :--- | :--- | :--- |
| **🖥️ Windows Apps** | `open chrome` · `open notepad` · `close calculator` | Launches or terminates desktop applications |
| **⌨️ Compound & Input** | `open notepad and type Hello Shiva` · `press ctrl s` · `double click` | Opens app & types text, sends hotkeys, or clicks |
| **🔊 Audio & Screen** | `volume up` · `volume down` · `mute` · `take a screenshot` | Adjusts system audio or captures PC display inline |
| **📺 Media & Search** | `play lofi beats` · `open youtube` · `search google for AI` · `search amazon for SSD` | Plays YouTube in HUD player or opens search results |
| **⏱️ Timers** | `set a timer for 5 minutes` · `remind me in 30 seconds to stretch` | Schedules background spoken HUD alerts |
| **📱 Android ADB** | `connect phone wirelessly` · `unlock phone` · `lock phone` · `phone status` · `phone screenshot` | Controls connected Android device over USB/Wi-Fi |
| **📞 Calls & Contacts** | `sync contacts` · `show my contacts` · `call <name>` · `dial <number>` | Syncs phonebook & places calls via ADB |
| **💬 WhatsApp** | `send whatsapp message to <name> saying <text>` · `open whatsapp` | Dispatches messages via ADB, Desktop, or Web |
| **🧠 AI Assistant** | *Any natural-language question* | Answered by Gemini, local Ollama, or standby core |

---

## ⚙️ Configuration & Security

| File / Variable | Purpose | Git Status |
| :--- | :--- | :--- |
| `api_key.txt` / `GEMINI_API_KEY` | Stores your Google Gemini API key (can be set via the HUD **⚙ Settings** modal) | **Gitignored** |
| `contacts.json` | Stores synced or manually saved name-to-phone mappings (see [`contacts.example.json`](contacts.example.json)) | **Gitignored** |
| `phone_ip.txt` | Caches last wireless ADB device IP for auto-reconnect on startup | **Gitignored** |
| `platform-tools/` | Standalone Android SDK ADB binaries installed by `setup_adb.py` | **Gitignored** |
| `static/screenshots/` | Runtime PC and mobile screen captures | **Gitignored** |

---

<div align="center">
  <sub>Built with ❤️ for seamless human–PC–Android interaction • <b>J.A.R.V.I.S. Core</b></sub>
</div>
