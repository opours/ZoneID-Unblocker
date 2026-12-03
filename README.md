# 🧩 ZoneID Unblocker (Windows)

[![ZoneID-Unblocker CI](https://github.com/opours/ZoneID-Unblocker/actions/workflows/ci.yml/badge.svg)](https://github.com/opours/ZoneID-Unblocker/actions/workflows/ci.yml)

⚠️ **Security Warning**

The removal of the *Zone.Identifier* stream should **only** be performed on files whose origin is **known and trusted**.  
For security reasons, never unblock or alter files from unknown or suspicious sources.  

*Zone.Identifier* streams are a Windows safety mechanism that helps prevent the execution of potentially unsafe files downloaded from the Internet.


## 🧾 Overview
**ZoneID Unblocker** is a Windows utility (GUI + CLI) that detects, logs, and removes the NTFS **Zone.Identifier** Alternate Data Stream (ADS) attached to files downloaded from untrusted sources (e.g. browsers, mail clients).  
It **logs the ADS content first** (like `ZoneId`, `ReferrerUrl`, `HostUrl`) and then **removes** it safely — without altering the main file data — to restore Windows Explorer previews and normal opening behavior.

---

## ✨ Features
- 🖥️ **Dual-mode**: GUI (no arguments) and CLI (with arguments).  
- 🔎 **Scan by extensions**: predefined types (`.pdf`, `.docx`, `.xlsx`, `.pptx`, `.zip`, `.exe`) + custom list.  
- 🔁 **Recursive folder scanning** (optional).  
- 🧰 **Unblock action**: removes `:Zone.Identifier` ADS **after logging** its content.  
- 🧾 **Per-run logs**: timestamped filenames, stored in a configurable `logs/` directory.  
- ⚙️ **INI configuration**: automatically created under `config/<scriptname>.conf` if missing.  
- 🚨 **Log quota management**: warns if total log size exceeds the configured threshold (MB).  
- 🧹 **Automatic log cleanup**: deletes old logs, keeping a minimum number of recent ones.  
- 🔒 **Safe cleanup scope**: only files named `ZoneID_Unblocker_YYYYMMDD_HHMMSS.log` are touched.  
- 🧭 **GUI quick actions**:  
  - **Open last log**  
  - **Open logs folder**  
  - **Clear thumbnail cache now**  
- 🧩 **Automatic thumbnail cache clearing** (optional after unblock).  
- 📖 **Built-in README renderer**: converts the local `README.md` to HTML and opens it in the default browser.  
- ℹ️ **About dialog**: version, author, license, config & log paths, and link to [opours.net](https://www.opours.net).

---

## ⚙️ How It Works
Windows attaches a hidden stream named `Zone.Identifier` to downloaded files.  
Example content:
```
[ZoneTransfer]
ZoneId=3
ReferrerUrl=https://example.com
HostUrl=file://downloads/invoice.pdf
```
**ZoneID Unblocker** detects this hidden ADS, logs its key/value pairs, and removes it.  
The main file remains untouched.

---

## 🕒 Windows Explorer behavior notice

⚠️ **Important:** Even after clearing caches and refreshing Windows Explorer, it may still take  
**several minutes** before thumbnails or file security states update.  
This behavior is normal and caused by internal Windows caching systems  
(Explorer metadata, thumbnail database, SmartScreen, and indexing).  

If thumbnails or previews remain missing, wait a few minutes, press **F5**,  
or use the **“Clear thumbnail cache now”** button in the application to force an update.

---

## 🧰 Installation

There are **two ways** to install *ZoneID Unblocker*, depending on whether you want to **use** the app or **develop** it.

### 🧩 Option 1 — User installation (recommended)

1. Go to the official GitHub page:  
   👉 [https://github.com/opours/ZoneID-Unblocker/releases](https://github.com/opours/ZoneID-Unblocker/releases)

2. Download the latest release `.zip` — it contains:
   ```
   ZoneID-Unblocker/
   ├─ ZoneID-Unblocker.exe          # main executable (GUI)
   ├─ config/
   │  ├─ ZoneID-Unblocker.conf      # configuration file (auto-created if missing)
   │  ├─ ZoneID-Unblocker.ico       # icon (optional)
   │  └─ ZoneID-Unblocker.png       # optional fallback
   └─ README.md
   ```

3. Extract the ZIP to a folder of your choice (e.g. `C:\Tools\ZoneID-Unblocker`).

4. Double-click **`ZoneID-Unblocker.exe`** to launch the program.  
   > 💡 On first run, a `logs/` directory and a default configuration file are automatically created.

5. (Optional) Create a desktop shortcut or pin it to the Start menu for easier access.

#### ⚙️ Requirements
- Windows 10 or later (x64)  
- NTFS file system (required to handle ADS)  
- No installation or admin rights needed — it’s a **portable application**  
- Works in standard Windows environments (including AWS Workspaces and domain-joined PCs)

---

### 🧪 Option 2 — Developer / Source installation

If you prefer to **build, test or customize** *ZoneID Unblocker* yourself, you can clone the repository and follow the developer build instructions.

```bash
git clone https://github.com/opours/ZoneID-Unblocker.git
cd ZoneID-Unblocker
```

Then follow the detailed build steps in the section:  
👉 **[Developer — Build Environment & EXE](#dev-build)**

This section explains how to set up a Python environment, install dependencies (`pillow`, `pyinstaller`), and generate both GUI and CLI executables using PyInstaller.

---


## 🗂️ Folder Structure
At runtime, the app expects or creates this structure:
```
ZoneID-Unblocker/
├─ zoneid-unblocker.py
├─ config/
│  ├─ ZoneID-Unblocker.conf      # auto-created if missing
│  ├─ ZoneID-Unblocker.ico       # window / exe icon (optional)
│  └─ ZoneID-Unblocker.png       # optional fallback
├─ logs/
│  └─ ZoneID-Unblocker_YYYYMMDD_HHMMSS.log
└─ README.md
```

---

## 🖥️ GUI Usage
Run **without arguments** (`ZoneID-Unblocker.exe` or `python ZoneID-Unblocker.py`).

### 🔧 Main options
1. Click **“Choose folder…”** and select the directory to scan.  
2. Choose file types (predefined or custom like `.jpg,.png,.7z`).  
3. Optional toggles:  
   - **Include subfolders**  
   - **Auto-unblock all**  
   - **Also clear thumbnail cache after unblock**
4. Click **“Scan folder”**, then use:  
   - **Unblock selected** — acts only on highlighted files.  
   - **Unblock all (visible)** — acts on all shown blocked files.  

### ⚡ Quick Actions
- **Open last log** → Opens the newest log file.  
- **Open logs folder** → Opens log directory in Explorer.  
- **Clear thumbnail cache now** → Deletes Windows’ cached thumbnails (`thumbcache_*.db`, `iconcache_*.db`) and logs the full list of deleted files.

After any unblock action, the tool logs all file operations and may clear the thumbnail cache automatically (if enabled).  
If thumbnails remain missing, use the **“Clear thumbnail cache now”** button.

### 🆘 Help → About…
Displays:
- version, author, license,  
- config and logs paths,  
- link to <https://www.opours.net>,  
- button to **Open README.md** (HTML rendered).

---

## 💡 CLI Usage
```
python ZoneID-Unblocker.py <path> [--ext .pdf,.docx] [--recurse] [--auto] [--log <file>] [-q] [-V] [-H]
python ZoneID-Unblocker.py -h | --help
```

### Options
| Option | Description |
|--------|--------------|
| `path` | File or folder to scan |
| `--ext` | Comma-separated list of extensions (default = `.pdf,.docx,.xlsx,.pptx,.zip,.exe`) |
| `--recurse` | Include subfolders |
| `--auto` | Automatically remove ADS for all detected files |
| `--log <file>` | Custom log file path |
| `-q, --quiet` | Suppress console output (still logs to file) |
| `-V, --version` | Display version then exit |
| `-H, --hostinfo` | Display host/user & OS info then exit |

### Examples
```bash
# Scan a folder for PDFs only (non-recursive)
python ZoneID-Unblocker.py "C:\Downloads" --ext .pdf

# Recursive scan for PDF + DOCX and auto-unblock
python ZoneID-Unblocker.py "D:\Shared" --recurse --ext .pdf,.docx --auto

# Single file
python ZoneID-Unblocker.py "C:\Reports\report.docx"

# Quiet mode (logs preserved, minimal console output)
python ZoneID-Unblocker.py "C:\Downloads" --ext .pdf --auto -q
```

---

## 🧾 Logs
- Default directory: **`<app_dir>/logs/`** (auto-created).  
- File pattern: `ZoneID-Unblocker_YYYYMMDD_HHMMSS.log`.  
- Displayed in GUI **status bar** + **About dialog**.  
- Includes:
  - scan results (blocked/clean),
  - all unblock operations,
  - detailed thumbnail cache deletions.

---

## 🧩 Configuration (`config/<scriptname>.conf`)
A default INI file is auto-generated on first run.

```ini
[logging]
log_dir = logs
max_total_mb = 200

[cleanup]
enable = true
max_age_days = 30
keep_last = 10
```

### Cleanup Flow
1. At startup, total log folder size is computed.  
2. If it exceeds `max_total_mb`:  
   - A warning appears (popup / console).  
   - If `cleanup.enable = true`, logs older than `max_age_days` are deleted, keeping `keep_last` newest.  
3. Every deletion is logged.  
4. Only files named `ZoneID-Unblocker_????????_??????.log` are affected.

---

<a id="dev-build"></a>
## 🧪 Developer — Build Environment & EXE

### 🪟 Windows Setup
1. **Install Python 3.10+** (x64) → add to PATH.  
2. **Open PowerShell** and create a virtual environment:
   ```powershell
   py -m venv env
   .\env\Scripts\Activate.ps1
   ```
3. **Install dependencies:**
   ```bash
   pip install pillow pyinstaller
   ```
4. **Build the GUI-only executable (recommended):**
   ```powershell
   pyinstaller --onefile --noconsole --icon config/ZoneID-Unblocker.ico ZoneID-Unblocker.py
   ```

   This version launches only the GUI (no command window).

5. **(Optional) Build a console version (for testing):**
   ```powershell
   pyinstaller --onefile --icon config/ZoneID-Unblocker.ico ZoneID-Unblocker.py
   ```

   The console version is **useful for debugging or testing only**, as it opens a terminal window.

Artifacts appear in the `dist/` folder.  
Distribute the `config/` directory alongside the EXE.

> If you lack an `.ico` file, remove `--icon` or convert a PNG to ICO (online converters work fine).

---

## 💻 Developer Notes
### Entry Points
- **GUI:** `App().mainloop()` (default when no CLI args).  
- **CLI:** `run_cli(args)` (fallbacks to GUI if no path).  

### Core Functions
- `iter_candidates(root, exts, recursive)` — file discovery.  
- `has_zone_identifier(path)` — checks for ADS presence.  
- `read_zone_identifier(path)` — parses ADS data.  
- `remove_zone_identifier(path)` — removes ADS safely.  
- `get_filesystem_type(path)` — detects NTFS via Win32 API.  
- `clear_thumbnail_cache()` — deletes Explorer thumbnail DBs.  
- `log(text)` — writes UTF-8 entries to the current log.  
- `_list_log_files()` — enumerates only `ZoneID-Unblocker_*.log`.  
- `cleanup_logs_if_needed(gui_mode)` — size/age-based cleanup.  
- `_open_path_in_os(path)` — opens via Explorer/default app.  
- `get_latest_log_path()` — retrieves newest log.  


---

## 👤 Author & License
**Author:** Mickaël DUBARD — <https://www.opours.net>    
**License:** GNU GPL v3 — <https://www.gnu.org/licenses/gpl-3.0.en.html>  

© 2025 Mickaël DUBARD — This project is released under the GNU GPL v3 license (Copyleft).
