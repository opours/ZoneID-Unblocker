#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NAME
	ZoneID Unblocker (Windows) — GUI + CLI

AUTHOR
	Mickaël DUBARD (www.opours.net) — Assisted by AI

CODE REPOSITORY
	https://github.com/opours/ZoneID-Unblocker

VERSION
	0.1 - 2025-11-03

LICENSE
	GPL v3 - https://www.gnu.org/licenses/gpl-3.0.en.html

SYNOPSIS
	A Windows utility that scans files for the NTFS Alternate Data Stream
	"Zone.Identifier", logs its content (ZoneId, ReferrerUrl, HostUrl, ...),
	and removes it to unblock files. Runs either with a GUI (no args) or as
	a CLI tool (when arguments are provided).
"""

import os
import sys
import socket
import getpass
import platform
import datetime
import argparse
import configparser
import webbrowser
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import re
import html
from pathlib import Path
from typing import List, Optional, Tuple

# --- Win shell notify for Explorer refresh ---
import ctypes
from ctypes import wintypes

APP_VERSION = "0.1"
APP_RELEASE_DATE = "November 2025"





def shell_notify_file_update(path: str):
	"""Ask Windows Shell to refresh metadata/preview for a path."""
	try:
		SHCNE_UPDATEITEM = 0x00002000
		SHCNF_PATHW = 0x0005
		ctypes.windll.shell32.SHChangeNotify(SHCNE_UPDATEITEM, SHCNF_PATHW, wintypes.LPCWSTR(path), None)
	except Exception:
		pass


def shell_refresh_all():
	"""Tells Windows to refresh all Explorer views."""
	try:
		SHCNE_ASSOCCHANGED = 0x08000000  # "general" notification
		SHCNF_IDLIST = 0x0000           # empty params
		ctypes.windll.shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None)
	except Exception:
		pass


def shell_refresh_dir(path: str):
	"""Refreshes the parent folder in Explorer (useful after extensive modifications)."""
	try:
		SHCNE_UPDATEDIR = 0x00001000
		SHCNF_PATHW = 0x0005
		parent = os.path.dirname(os.path.abspath(path))
		ctypes.windll.shell32.SHChangeNotify(SHCNE_UPDATEDIR, SHCNF_PATHW, wintypes.LPCWSTR(parent), None)
	except Exception:
		pass


# ----- Minimal Markdown to HTML (no external deps) -----
def _md_escape(text: str) -> str:
	return html.escape(text, quote=False)


def _md_inline(text: str) -> str:
	# Links: [text](url)
	text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>', text)
	# Bold: **text**
	text = re.sub(r'\*\*([^\*]+)\*\*', r'<strong>\1</strong>', text)
	# Italic: *text*
	text = re.sub(r'(?<!\*)\*([^\*]+)\*(?!\*)', r'<em>\1</em>', text)
	return text


def markdown_to_html(md: str, title: str = "README") -> str:
	lines = md.splitlines()
	html_parts: List[str] = []
	in_ul = False
	in_ol = False
	in_code = False

	def close_lists():
		nonlocal in_ul, in_ol
		if in_ul:
			html_parts.append("</ul>")
			in_ul = False
		if in_ol:
			html_parts.append("</ol>")
			in_ol = False

	for raw in lines:
		line = raw.rstrip("\n")
		if line.strip().startswith("```"):
			if in_code:
				html_parts.append("</code></pre>")
				in_code = False
			else:
				close_lists()
				html_parts.append('<pre><code>')
				in_code = True
			continue
		if in_code:
			html_parts.append(_md_escape(line))
			continue

		# Headings
		if re.match(r'^\s*#{1,6}\s', line):
			close_lists()
			level = len(line) - len(line.lstrip('#'))
			level = max(1, min(level, 6))
			text = line[level:].strip()
			html_parts.append(f"<h{level}>" + _md_inline(_md_escape(text)) + f"</h{level}>")
			continue

		# Unordered list
		if re.match(r'^\s*[-\*\+]\s+', line):
			if not in_ul:
				close_lists()
				in_ul = True
				html_parts.append("<ul>")
			item = re.sub(r'^\s*[-\*\+]\s+', '', line)
			html_parts.append("<li>" + _md_inline(_md_escape(item)) + "</li>")
			continue

		# Ordered list
		if re.match(r'^\s*\d+\.\s+', line):
			if not in_ol:
				close_lists()
				in_ol = True
				html_parts.append("<ol>")
			item = re.sub(r'^\s*\d+\.\s+', '', line)
			html_parts.append("<li>" + _md_inline(_md_escape(item)) + "</li>")
			continue

		# Horizontal rule
		if re.match(r'^\s*[-*_]{3,}\s*$', line):
			close_lists()
			html_parts.append("<hr/>")
			continue

		# Paragraph or blank
		if line.strip() == "":
			close_lists()
			html_parts.append("")
		else:
			close_lists()
			html_parts.append("<p>" + _md_inline(_md_escape(line.strip())) + "</p>")

	# Close any open blocks
	if in_code:
		html_parts.append("</code></pre>")
	if in_ul:
		html_parts.append("</ul>")
	if in_ol:
		html_parts.append("</ol>")

	body = "\n".join(html_parts)
	style = """
	<style>
	  body{font-family:Segoe UI,Arial,Helvetica,sans-serif;max-width:980px;margin:24px auto;padding:0 16px;line-height:1.6}
	  code,pre{font-family:Consolas,Menlo,monospace}
	  pre{background:#f6f8fa;padding:12px;border-radius:8px;overflow:auto}
	  h1,h2,h3{margin-top:1.2em}
	  a{color:#0b66c3;text-decoration:none}
	  a:hover{text-decoration:underline}
	  ul,ol{padding-left:1.4em}
	  hr{border:none;border-top:1px solid #e5e7eb;margin:1.5em 0}
	</style>
	"""
	return f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{_md_escape(title)}</title>{style}</head><body>{body}</body></html>"


# ---------- App directory ----------
def get_app_dir() -> str:
	if getattr(sys, 'frozen', False):
		return os.path.dirname(sys.executable)
	return os.path.dirname(os.path.abspath(__file__))

APP_DIR = get_app_dir()

# --- Script + Config/Icons naming ---
SCRIPT_PATH = os.path.abspath(sys.argv[0])
SCRIPT_NAME = os.path.splitext(os.path.basename(SCRIPT_PATH))[0]

CONFIG_DIR = os.path.join(APP_DIR, "config")
CONFIG_FILE = os.path.join(CONFIG_DIR, f"{SCRIPT_NAME}.conf")
ICON_FILE_ICO = os.path.join(CONFIG_DIR, f"{SCRIPT_NAME}.ico")
ICON_FILE_PNG = os.path.join(CONFIG_DIR, f"{SCRIPT_NAME}.png")


def _ensure_config_presence() -> bool:
	"""
	Ensure that the configuration file exists, creating it with comments if missing.
	Returns True if it was created.
	"""
	created = False
	try:
		os.makedirs(CONFIG_DIR, exist_ok=True)
		if not os.path.isfile(CONFIG_FILE):
			default_conf = (
				"[logging]\n"
				"# Absolute or relative to the script/exe directory\n"
				"log_dir = logs\n\n"
				"# Warn/trigger cleanup when total size of log_dir exceeds this (in MB)\n"
				"max_total_mb = 200\n\n"
				"[cleanup]\n"
				"# Enable automatic cleanup when quota is exceeded\n"
				"enable = true\n\n"
				"# Delete logs older than this number of days (except for the most recent protected by keep_last)\n"
				"max_age_days = 30\n\n"
				"# Always keep at least N newest logs regardless of age\n"
				"keep_last = 10\n"
			)
			Path(CONFIG_FILE).write_text(default_conf, encoding="utf-8")
			created = True
	except Exception as e:
		log(f"Failed to create config file: {e}")
	return created


def load_config():
	cfg = configparser.ConfigParser()
	cfg['logging'] = {'log_dir': 'logs', 'max_total_mb': '200'}
	cfg['cleanup'] = {'enable': 'true', 'max_age_days': '30', 'keep_last': '10'}
	first_run_created = _ensure_config_presence()
	try:
		if os.path.isfile(CONFIG_FILE):
			cfg.read(CONFIG_FILE, encoding='utf-8')
	except Exception:
		pass
	cfg.first_run_created = first_run_created  # type: ignore[attr-defined]
	return cfg

CONFIG = load_config()


# ---------- Logging ----------
def resolve_log_dir() -> str:
	log_dir = CONFIG.get('logging', 'log_dir', fallback='logs').strip()
	if not os.path.isabs(log_dir):
		log_dir = os.path.join(APP_DIR, log_dir)
	try:
		os.makedirs(log_dir, exist_ok=True)
	except Exception:
		log_dir = APP_DIR
	return log_dir

LOG_DIR = resolve_log_dir()


def default_log_path() -> str:
	ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
	return os.path.join(LOG_DIR, f"ZoneID_Unblocker_{ts}.log")

LOG_FILE = default_log_path()


def set_log_path(custom: Optional[str]):
	global LOG_FILE
	if custom:
		parent = os.path.dirname(os.path.abspath(custom))
		if parent and not os.path.isdir(parent):
			os.makedirs(parent, exist_ok=True)
		LOG_FILE = custom


def log(line: str):
	stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
	text = f"[{stamp}] {line}"
	try:
		with open(LOG_FILE, "a", encoding="utf-8") as f:
			f.write(text + "\n")
	except Exception:
		pass
	print(text, flush=True)


def format_duration(sec: float) -> str:
	try:
		sec = int(round(sec))
		h = sec // 3600
		m = (sec % 3600) // 60
		s = sec % 60
		return f"{h:02d}:{m:02d}:{s:02d}"
	except Exception:
		return "00:00:00"


def _open_path_in_os(path: str):
	try:
		if hasattr(os, 'startfile'):
			os.startfile(path)  # type: ignore[attr-defined]
			return True
		import webbrowser as _wb
		_wb.open(Path(path).as_uri())
		return True
	except Exception:
		return False


def get_dir_size_bytes(path: str) -> int:
	total = 0
	try:
		for root, _, files in os.walk(path):
			for fn in files:
				fp = os.path.join(root, fn)
				try:
					total += os.path.getsize(fp)
				except OSError:
					pass
	except Exception:
		pass
	return total


def _list_log_files() -> List[str]:
	import fnmatch
	try:
		files = []
		for f in os.listdir(LOG_DIR):
			if fnmatch.fnmatch(f, "ZoneID_Unblocker_????????_??????.log"):
				files.append(os.path.join(LOG_DIR, f))
		files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
		return files
	except Exception:
		return []


def get_latest_log_path() -> Optional[str]:
	files = _list_log_files()
	return files[0] if files else None


def cleanup_logs_if_needed(gui_mode: bool = False) -> List[str]:
	try:
		max_mb = float(CONFIG.get('logging', 'max_total_mb', fallback='200'))
	except Exception:
		max_mb = 200.0

	enable = CONFIG.getboolean('cleanup', 'enable', fallback=True)
	try:
		max_age_days = int(CONFIG.get('cleanup', 'max_age_days', fallback='30'))
	except Exception:
		max_age_days = 30
	try:
		keep_last = int(CONFIG.get('cleanup', 'keep_last', fallback='10'))
	except Exception:
		keep_last = 10

	total_bytes = get_dir_size_bytes(LOG_DIR)
	total_mb = total_bytes / (1024 * 1024)

	deleted: List[str] = []
	if total_mb <= max_mb:
		return deleted

	warn_msg = (f"WARNING: logs directory size is {total_mb:.1f} MB, which exceeds the configured limit "
				f"({max_mb:.1f} MB). Location: {LOG_DIR}")
	log(warn_msg)
	if gui_mode:
		try:
			messagebox.showwarning("ZoneID Unblocker — Logs quota", warn_msg)
		except Exception:
			pass
	else:
		print(warn_msg, flush=True)

	if not enable:
		log("Cleanup disabled by configuration. No log files were deleted.")
		return deleted

	now = datetime.datetime.now()
	cutoff = now - datetime.timedelta(days=max_age_days)
	files = _list_log_files()
	protected = set(files[:max(keep_last, 0)])

	for fp in files:
		if fp in protected:
			continue
		try:
			mtime = datetime.datetime.fromtimestamp(os.path.getmtime(fp))
		except Exception:
			mtime = now
		if mtime < cutoff:
			try:
				os.remove(fp)
				deleted.append(fp)
			except Exception as e:
				log(f"FAILED to delete log '{fp}': {e.__class__.__name__}")

	if deleted:
		log(f"Auto-cleanup removed {len(deleted)} log file(s):")
		for d in deleted:
			log(f" - {d}")
		msg = "Auto-cleanup removed the following log file(s):\n" + "\n".join([Path(p).name for p in deleted])
		if gui_mode:
			try:
				messagebox.showinfo("ZoneID Unblocker — Logs cleanup", msg)
			except Exception:
				pass
		else:
			print(msg, flush=True)
	else:
		log("Auto-cleanup executed, but no files matched the cleanup criteria.")

	return deleted


def check_log_dir_quota_and_cleanup(gui_mode: bool = False) -> List[str]:
	deleted = cleanup_logs_if_needed(gui_mode=gui_mode)
	return deleted


# ---------- Filesystem type (NTFS detection) ----------
def get_filesystem_type(path: str) -> str:
	try:
		GetVolumePathNameW = ctypes.windll.kernel32.GetVolumePathNameW
		GetVolumePathNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
		GetVolumePathNameW.restype = wintypes.BOOL
		buf = ctypes.create_unicode_buffer(261)
		if not GetVolumePathNameW(path, buf, 260):
			return "UNKNOWN"
		volume_path = buf.value
		GetVolumeInformationW = ctypes.windll.kernel32.GetVolumeInformationW
		GetVolumeInformationW.argtypes = [
			wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD,
			ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
			ctypes.POINTER(wintypes.DWORD), wintypes.LPWSTR, wintypes.DWORD
		]
		fs_name_buf = ctypes.create_unicode_buffer(261)
		serial = wintypes.DWORD()
		max_comp_len = wintypes.DWORD()
		fs_flags = wintypes.DWORD()
		ok = GetVolumeInformationW(
			volume_path, None, 0,
			ctypes.byref(serial), ctypes.byref(max_comp_len),
			ctypes.byref(fs_flags), fs_name_buf, 260
		)
		if not ok:
			return "UNKNOWN"
		return fs_name_buf.value or "UNKNOWN"
	except Exception:
		return "UNKNOWN"


def is_ntfs(path: str) -> bool:
	return get_filesystem_type(path).upper() == "NTFS"


# ---------- Zone.Identifier ADS helpers ----------
def ads_path(path: str, stream: str = "Zone.Identifier") -> str:
	return f"{path}:{stream}"


def read_zone_identifier(path: str) -> dict:
	meta: dict = {}
	try:
		with open(ads_path(path), "r", encoding="utf-8", errors="ignore") as f:
			for line in f:
				line = line.strip()
				if not line or line.startswith("["):
					continue
				if "=" in line:
					k, v = line.split("=", 1)
					meta[k.strip()] = v.strip()
	except FileNotFoundError:
		return {}
	except PermissionError:
		meta["__error__"] = "PermissionDenied"
	except OSError as e:
		meta["__error__"] = f"OSError:{e.__class__.__name__}"
	return meta


def has_zone_identifier(path: str) -> bool:
	"""
	Return True only when we can actually read a non-empty Zone.Identifier stream.
	Avoid false positives on PermissionError/unsupported filesystems.
	"""
	try:
		with open(ads_path(path), "r", encoding="utf-8", errors="ignore") as f:
			data = f.read(64)
			return "ZoneId=" in data or len(data) > 0
	except FileNotFoundError:
		return False
	except PermissionError:
		return False
	except OSError:
		return False


def remove_zone_identifier(path: str) -> Tuple[bool, str]:
	"""
	Delete :Zone.Identifier if present, then re-check.
	Returns (ok, message). ok=False if the stream still exists.
	"""
	try:
		had = has_zone_identifier(path)
		if had:
			try:
				os.remove(ads_path(path))
			except FileNotFoundError:
				pass
		still = has_zone_identifier(path)
		if still:
			return False, "FAILED: Stream still present"
		return True, "UNBLOCKED" if had else "ALREADY_OK"
	except PermissionError:
		return False, "FAILED: Permission denied"
	except OSError as e:
		return False, f"FAILED: {e.__class__.__name__}"


# ---------- File discovery ----------
def normalize_ext_list(exts_csv: Optional[str], defaults: Optional[List[str]] = None) -> List[str]:
	if exts_csv:
		parts = [e.strip() for e in exts_csv.split(",") if e.strip()]
		out: List[str] = []
		for p in parts:
			if not p.startswith("."):
				p = "." + p
			out.append(p.lower())
		return sorted({*out})
	return list(defaults or [])


def iter_candidates(root: str, exts: List[str], recursive: bool = True):
	exts_lc = {e.lower() for e in exts}
	if os.path.isfile(root):
		if os.path.splitext(root)[1].lower() in exts_lc or not exts_lc:
			yield os.path.abspath(root)
		return
	if recursive:
		for dirpath, _, filenames in os.walk(root):
			for fn in filenames:
				if os.path.splitext(fn)[1].lower() in exts_lc or not exts_lc:
					yield os.path.join(dirpath, fn)
	else:
		for fn in os.listdir(root):
			if os.path.splitext(fn)[1].lower() in exts_lc or not exts_lc:
				yield os.path.join(root, fn)


# ---------- Thumbnail cache helpers ----------
def get_thumbcache_dir() -> Path:
	local = os.environ.get("LOCALAPPDATA")
	if not local:
		# Fallback to userprofile\AppData\Local
		userp = os.environ.get("USERPROFILE", "")
		local = os.path.join(userp, "AppData", "Local")
	return Path(local) / "Microsoft" / "Windows" / "Explorer"


def clear_thumbnail_cache() -> Tuple[int, List[str], List[str]]:
	r"""
	Delete thumbcache_*.db from %LOCALAPPDATA%\Microsoft\Windows\Explorer.
	Returns (deleted_count, deleted_paths, failed_paths).
	"""
	base = get_thumbcache_dir()
	deleted, failed = [], []
	patterns = ["thumbcache_*.db", "iconcache_*.db"]  # be a bit broader
	try:
		if not base.exists():
			return 0, deleted, failed
		for pat in patterns:
			for p in base.glob(pat):
				try:
					p.unlink()
					deleted.append(str(p))
				except Exception:
					failed.append(str(p))
	except Exception:
		pass
	return len(deleted), deleted, failed


# ---------- GUI ----------
class App(tk.Tk):
	DEFAULT_EXTS = [".pdf", ".docx", ".xlsx", ".pptx", ".zip", ".exe"]

	def __init__(self):
		super().__init__()
		# Try to set icon from config folder
		try:
			if os.path.isfile(ICON_FILE_ICO):
				self.iconbitmap(ICON_FILE_ICO)
			elif os.path.isfile(ICON_FILE_PNG):
				try:
					from PIL import Image, ImageTk  # optional
					img = Image.open(ICON_FILE_PNG)
					self.iconphoto(False, ImageTk.PhotoImage(img))
				except Exception:
					pass
		except Exception:
			pass

		self.title(f"ZoneID Unblocker - v{APP_VERSION}")
		self.geometry("1080x880")
		self.minsize(920, 760)

		# First-run popup if config created
		try:
			if getattr(CONFIG, 'first_run_created', False):
				messagebox.showinfo(
					"ZoneID Unblocker — First run",
					f"A new configuration file was created:\n{CONFIG_FILE}\n\nYou can edit it to customize log settings."
				)
		except Exception:
			pass

		# State
		self.selected_folder = tk.StringVar(value="No folder selected")
		self.include_sub = tk.BooleanVar(value=True)
		self.auto_unblock = tk.BooleanVar(value=False)

		# File type checkboxes
		self.var_ext = {ext: tk.BooleanVar(value=(ext == ".pdf")) for ext in self.DEFAULT_EXTS}
		self.custom_exts = tk.StringVar(value="")  # e.g. ".jpg,.png,.7z"

		# Logging header
		self.write_start_log()

		# Menu
		self.create_header_bar()  # Right-aligned Help menu
		
		# Security warning label (top of the window)
		warn_frame = tk.Frame(self, bg="#fff8e1")
		warn_frame.pack(fill="x", padx=12, pady=(4, 6))
		tk.Label(
			warn_frame,
			text="⚠️ For your security: only unblock files from known and trusted sources.\n"
				 "Do NOT remove Zone.Identifier from files of unknown origin.",
			fg="#b22222",
			bg="#fff8e1",
			justify="center",
			font=("Segoe UI", 9, "bold"),
		).pack(fill="x", padx=8, pady=4)

		# In-memory results + filter
		self.scan_results: List[Tuple[str, bool]] = []  # list[(path, is_blocked)]
		self.filter_mode = tk.StringVar(value="All")  # All | Blocked only | OK only
		# Totals of last scan
		self.total_count = 0
		self.blocked_count = 0
		self.clean_count = 0

		# Top controls
		top = tk.Frame(self); top.pack(fill="x", padx=12, pady=10)
		tk.Button(top, text="Choose folder...", command=self.choose_folder).pack(side="left")
		tk.Checkbutton(top, text="Include subfolders", variable=self.include_sub).pack(side="left", padx=10)
		tk.Checkbutton(top, text="Auto-unblock all", variable=self.auto_unblock).pack(side="left", padx=10)

		# Analyzed path
		ap = tk.Frame(self); ap.pack(fill="x", padx=12, pady=(0, 6))
		tk.Label(ap, text="Analyzed path:", font=("Segoe UI", 9, "bold")).pack(side="left")
		tk.Label(ap, textvariable=self.selected_folder, anchor="w").pack(side="left", padx=8)

		# File type selectors
		types = tk.LabelFrame(self, text="File types to scan (extensions)")
		types.pack(fill="x", padx=12, pady=(6, 6))
		row = tk.Frame(types); row.pack(fill="x", padx=8, pady=6)
		for i, ext in enumerate(self.DEFAULT_EXTS):
			tk.Checkbutton(row, text=ext.upper(), variable=self.var_ext[ext]).grid(row=0, column=i, padx=6, sticky="w")
		row2 = tk.Frame(types); row2.pack(fill="x", padx=8, pady=(4, 8))
		tk.Label(row2, text="Custom (comma-separated, include dot):").pack(side="left")
		tk.Entry(row2, textvariable=self.custom_exts, width=40).pack(side="left", padx=8)

		# Filter controls
		filt = tk.LabelFrame(self, text="Display filter"); filt.pack(fill="x", padx=12, pady=(4, 0))
		tk.Label(filt, text="Show:").pack(side="left", padx=(8, 4), pady=6)
		self.filter_combo = ttk.Combobox(filt, textvariable=self.filter_mode, state="readonly",
										 values=("All", "Blocked only", "OK only"), width=16)
		self.filter_combo.pack(side="left", padx=8, pady=6)
		self.filter_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_tree())

		# Middle: Treeview with per-row color + scrollbar
		mid = tk.Frame(self); mid.pack(fill="both", expand=True, padx=12, pady=10)
		self.tree = ttk.Treeview(mid, columns=("status",), show="tree headings", selectmode="extended")
		self.tree.bind("<<TreeviewSelect>>", lambda e: self.update_selected_counter())
		self.tree.heading("#0", text="File path")
		self.tree.heading("status", text="Status")
		self.tree.column("#0", stretch=True, width=720)
		self.tree.column("status", width=120, anchor="center")

		style = ttk.Style(self)
		try:
			style.theme_use(style.theme_use())
		except Exception:
			pass
		self.tree.tag_configure("blocked", foreground="red")
		self.tree.tag_configure("ok", foreground="green")
		self.tree.tag_configure("info", foreground="gray")

		yscroll = tk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
		self.tree.configure(yscrollcommand=yscroll.set)
		self.tree.pack(side="left", fill="both", expand=True)
		yscroll.pack(side="right", fill="y")

		# --- Bottom frame (actions) ---
		bottom = tk.Frame(self)
		bottom.pack(fill="x", padx=12, pady=(8, 10))

		# --- Selection helpers ---
		sel_box = tk.LabelFrame(bottom, text="Selection helpers")
		sel_box.pack(side="top", fill="x", pady=(0, 6))
		tk.Button(sel_box, text="Scan folder", command=self.scan).pack(side="left", padx=6, pady=4)
		tk.Button(sel_box, text="Select all", command=self.select_all).pack(side="left", padx=6, pady=4)
		tk.Button(sel_box, text="Clear selection", command=self.clear_selection).pack(side="left", padx=6, pady=4)
		tk.Button(sel_box, text="Select blocked (visible)", command=self.select_blocked_visible).pack(side="left", padx=6, pady=4)

		# --- Quick actions ---
		quick_box = tk.LabelFrame(bottom, text="Quick actions")
		quick_box.pack(side="top", fill="x", pady=(0, 6))
		tk.Button(quick_box, text="Open last log", command=self.open_last_log).pack(side="left", padx=6, pady=4)
		tk.Button(quick_box, text="Open logs folder", command=self.open_logs_folder).pack(side="left", padx=6, pady=4)
		tk.Button(quick_box, text="Clear thumbnail cache now", command=self.clear_thumbnail_cache_now).pack(side="left", padx=6, pady=4)

		# --- Unblock (write actions) ---
		unb_box = tk.LabelFrame(bottom, text="Unblock (write actions)")
		unb_box.pack(side="top", fill="x", pady=(0, 6))

		# Ligne de contrôles
		row_unb = tk.Frame(unb_box)
		row_unb.pack(fill="x")
		self.auto_clear_cache = tk.BooleanVar(value=True)
		tk.Checkbutton(
			row_unb,
			text="Also clear thumbnail cache after unblock",
			variable=self.auto_clear_cache
		).pack(side="left", padx=6, pady=4)
		tk.Button(row_unb, text="Unblock selected", bg="#d9534f", fg="white",
				  command=self.unblock_selected).pack(side="left", padx=8, pady=4)
		tk.Button(row_unb, text="Unblock all (visible)", bg="#d9534f", fg="white",
				  command=self.unblock_all).pack(side="left", padx=8, pady=4)

		# Disclaimer (under the buttons)
		tk.Label(
			unb_box,
			text=("⚠️ Note: Even after clearing caches and refreshing Windows Explorer, "
				  "it may still take several minutes before thumbnails or security states update. "
				  "This delay is caused by internal Windows caching systems "
				  "(Explorer metadata, thumbnail database, SmartScreen, and indexing). "
				  "If previews remain missing, please wait a few minutes, press F5, "
				  "or use “Clear thumbnail cache now”."),
			fg="#1d4ed8",  # 🔵 bright blue
			justify="left",
			wraplength=880,
			font=("Segoe UI", 10, "italic")  # ✅ bigger and clearer
		).pack(anchor="w", padx=8, pady=(4, 6))

		# Status bar (colored counters + message line)
		self.status = tk.StringVar(value="")
		status_wrap = tk.Frame(self)
		status_wrap.pack(fill="x", padx=12, pady=(0, 8))
		self.status_bar = tk.Frame(status_wrap); self.status_bar.pack(fill="x")
		self.lbl_shown   = tk.Label(self.status_bar, text="Shown: 0"); self.lbl_shown.pack(side="left")
		self.lbl_blocked = tk.Label(self.status_bar, text="  |  Blocked: 🔴 0", fg="#c0392b"); self.lbl_blocked.pack(side="left")
		self.lbl_clean   = tk.Label(self.status_bar, text="  |  Clean: 🟢 0",  fg="#27ae60"); self.lbl_clean.pack(side="left")
		self.lbl_total   = tk.Label(self.status_bar, text="  |  Total: 0",    fg="#7f8c8d"); self.lbl_total.pack(side="left")
		self.lbl_selected= tk.Label(self.status_bar, text="  |  Selected: 0", fg="#2c3e50"); self.lbl_selected.pack(side="left")
		self.lbl_log     = tk.Label(self.status_bar, text=f"  —  Log: {os.path.basename(LOG_FILE)}", fg="#7f8c8d"); self.lbl_log.pack(side="left")
		tk.Label(status_wrap, textvariable=self.status, anchor="w").pack(fill="x")

		# Scan overlay (centered message)
		self._scan_overlay: Optional[tk.Toplevel] = None

	# ----- Menu & About -----
	def create_header_bar(self):
		"""Custom header with Help on the right (instead of OS menubar on the left)."""
		hdr = tk.Frame(self, bd=0)
		hdr.pack(fill="x", side="top")

		# Left spacer grows to push Help to the right
		tk.Frame(hdr).pack(side="left", expand=True, fill="x")

		help_btn = tk.Menubutton(hdr, text="Help", relief="flat", cursor="hand2", underline=0)
		m = tk.Menu(help_btn, tearoff=0)
		m.add_command(label="About…", command=self.show_about)
		help_btn.configure(menu=m)
		help_btn.pack(side="right", padx=10, pady=4)


	def show_about(self):
		about = tk.Toplevel(self)
		about.title("About ZoneID Unblocker")
		about.geometry("520x300")
		about.resizable(False, False)

		tk.Label(about, text=f"ZoneID Unblocker - v{APP_VERSION}", font=("Segoe UI", 12, "bold")).pack(pady=8)
		tk.Label(about, text=f"Version {APP_VERSION} - {APP_RELEASE_DATE}").pack()
		tk.Label(about, text="Author: Mickaël DUBARD").pack()

		# --- Links ---
		link_site = tk.Label(about, text="Website: www.opours.net", fg="blue", cursor="hand2")
		link_site.pack()
		link_site.bind("<Button-1>", lambda e: webbrowser.open("https://www.opours.net"))

		link_repo = tk.Label(about, text="Code repository: github.com/opours/ZoneID-Unblocker", fg="blue", cursor="hand2")
		link_repo.pack()
		link_repo.bind("<Button-1>", lambda e: webbrowser.open("https://github.com/opours/ZoneID-Unblocker"))

		# --- Other info ---
		tk.Label(about, text="License: GPL v3").pack(pady=(2, 2))
		tk.Label(about, text=f"Config: {CONFIG_FILE}").pack()
		tk.Label(about, text=f"Logs dir: {LOG_DIR}").pack()

		# --- Buttons ---
		tk.Button(about, text="Open README.md", command=self.open_readme).pack(pady=8)
		tk.Button(about, text="Close", command=about.destroy).pack(pady=(6, 6))

		about.transient(self)
		about.grab_set()
		about.focus_set()


	def open_readme(self):
		try:
			readme = os.path.join(APP_DIR, "README.md")
			if not os.path.isfile(readme):
				messagebox.showerror("Error", f"README.md not found in {APP_DIR}")
				return
			md_text = Path(readme).read_text(encoding="utf-8", errors="ignore")
			html_text = markdown_to_html(md_text, title="README - ZoneID Unblocker")
			out_html = os.path.join(APP_DIR, "README_rendered.html")
			Path(out_html).write_text(html_text, encoding="utf-8")
			webbrowser.open(Path(out_html).as_uri())
		except Exception as e:
			messagebox.showerror("Error", f"Unable to render README.md: {e}")

	# ----- Logging header -----
	def write_start_log(self):
		log("=== ZoneID Unblocker start ===")
		log(f"App dir: {APP_DIR}")
		log(f"Config: {CONFIG_FILE}")
		log(f"Logs dir: {LOG_DIR}")
		log(f"Host: {socket.gethostname()} | User: {getpass.getuser()}")
		log(f"OS: {platform.platform()} | Python: {platform.python_version()}")
		check_log_dir_quota_and_cleanup(gui_mode=True)

	# ----- Quick access -----
	def open_last_log(self):
		last = get_latest_log_path()
		if not last:
			messagebox.showinfo("ZoneID Unblocker", "No log file found in the logs directory.")
			return
		if not _open_path_in_os(last):
			messagebox.showerror("ZoneID Unblocker", f"Unable to open log file:\n{last}")

	def open_logs_folder(self):
		if not _open_path_in_os(LOG_DIR):
			messagebox.showerror("ZoneID Unblocker", f"Unable to open logs folder:\n{LOG_DIR}")
	
	# ----- Clear thumbnail cache -----
	def clear_thumbnail_cache_now(self):
		"""Manually clear Windows thumbnail cache, with concise UI and detailed logging."""
		deleted_count, deleted_paths, failed_paths = clear_thumbnail_cache()

		# Log tout le détail (liste complète des fichiers)
		if deleted_paths:
			log("Thumbnail cache — deleted files:")
			for p in deleted_paths:
				log(f" - {p}")
		if failed_paths:
			log("Thumbnail cache — failed to delete:")
			for p in failed_paths:
				log(f" - {p}")

		# UI concise seulement
		if deleted_count and not failed_paths:
			messagebox.showinfo("ZoneID Unblocker", f"Thumbnail cache cleared ({deleted_count} file(s)). See log for details.")
		elif deleted_count and failed_paths:
			messagebox.showwarning(
				"ZoneID Unblocker",
				f"Thumbnail cache partially cleared ({deleted_count} deleted, {len(failed_paths)} failed). See log for details."
			)
		elif failed_paths:
			messagebox.showwarning(
				"ZoneID Unblocker",
				f"No files deleted ({len(failed_paths)} failed). Close File Explorer windows and try again.\nSee log for details."
			)
		else:
			messagebox.showinfo("ZoneID Unblocker", "No thumbnail cache files were found to delete.")
		
		# Force a full refresh of Explorer views
		shell_refresh_all()
		log("Shell refresh broadcast after thumbnail cache clear.")

	
	def on_clear_thumbs_now(self):
		count, deleted, failed = clear_thumbnail_cache()
		if count == 0 and not failed:
			messagebox.showinfo("Thumbnail cache", "No thumbnail cache files were found.")
		else:
			msg = f"Deleted {count} thumbnail cache file(s)."
			if failed:
				msg += f"\nFailed to delete {len(failed)} file(s) (locked?):\n" + "\n".join(Path(p).name for p in failed)
			messagebox.showinfo("Thumbnail cache", msg)
		log(f"Thumbnail cache — deleted={count}, failed={len(failed)}")

	# ----- Scan overlay -----
	def _show_scan_overlay(self, text: str = "Scan in progress… please wait."):
		try:
			if self._scan_overlay is not None:
				return
			ov = tk.Toplevel(self)
			ov.title("")
			ov.overrideredirect(True)
			ov.attributes("-topmost", True)
			# center over parent
			self.update_idletasks()
			x = self.winfo_rootx() + (self.winfo_width() // 2) - 180
			y = self.winfo_rooty() + (self.winfo_height() // 2) - 40
			ov.geometry(f"360x80+{x}+{y}")
			frm = tk.Frame(ov, bd=2, relief="ridge")
			frm.pack(fill="both", expand=True)
			tk.Label(frm, text=text, font=("Segoe UI", 11, "bold")).pack(pady=(16, 6))
			tk.Label(frm, text="(You can continue to adjust filters; results are streaming)").pack()
			self._scan_overlay = ov
			ov.update_idletasks()
		except Exception:
			self._scan_overlay = None

	def _hide_scan_overlay(self):
		try:
			if self._scan_overlay is not None:
				self._scan_overlay.destroy()
		except Exception:
			pass
		self._scan_overlay = None

	# ----- Actions -----
	def choose_folder(self):
		path = filedialog.askdirectory()
		if not path:
			return

		self.selected_folder.set(path)
		fs = get_filesystem_type(path)
		chosen_exts = self.get_selected_extensions()
		log(f"Selected folder: {path}")
		log(f"Filesystem type: {fs} | Recursive={self.include_sub.get()} | Auto={self.auto_unblock.get()}")
		log(f"Extensions: {','.join(chosen_exts) if chosen_exts else '<none>'}")
		if fs.upper() != "NTFS":
			log("WARNING: Filesystem is not NTFS (ADS may be unsupported on this path).")

		self.scan()

		# --- Auto-unblock sequence ---
		if self.auto_unblock.get() and len(self.tree.get_children()) > 0 and not self._tree_shows_none():
			if messagebox.askyesno("Confirmation", "Auto-unblock is ON. Unblock ALL blocked files now?"):
				import time
				blocked_paths = self._all_blocked_items()
				if not blocked_paths:
					self.status.set("Nothing to unblock (no blocked files in current view).")
					return

				win = tk.Toplevel(self)
				win.title("Processing…")
				win.geometry("420x140")
				win.resizable(False, False)
				tk.Label(win, text="Auto-unblocking…").pack(pady=(10, 4))
				pbar = ttk.Progressbar(win, mode="determinate", length=360)
				pbar.pack(pady=4)
				info = tk.Label(win, text="")
				info.pack()
				win.transient(self)
				win.grab_set()
				win.focus_set()

				total_n = len(blocked_paths)
				pbar['maximum'] = total_n if total_n > 0 else 1
				done = 0
				t0 = time.time()

				try:
					for p in blocked_paths:
						meta = read_zone_identifier(p)
						if meta:
							kv = ";".join([f"{k}={v}" for k, v in meta.items()])
							log(f"ADS BEFORE DELETE: {p} | {kv}")
						else:
							log(f"ADS BEFORE DELETE: {p} | <empty or unreadable>")

						ok, msg = remove_zone_identifier(p)
						if ok and msg == "UNBLOCKED":
							shell_notify_file_update(p)
						if not ok:
							log(f"Verification failed — stream still present: {p}")
						log(f"{msg}: {p}")
						if ok:
							done += 1
						pbar['value'] = done
						info.config(text=f"Processed {done}/{total_n} — Remaining {total_n - done}")
						win.update_idletasks()
				finally:
					try:
						win.destroy()
					except Exception:
						pass

				# --- Duration and logging ---
				dt = format_duration(time.time() - t0)

				# --- Optional thumbnail cache clearing ---
				cache_msg = ""
				if self.auto_clear_cache.get():
					c, deleted_paths, failed_paths = clear_thumbnail_cache()
					cache_msg = f" | Thumbnail cache cleared: {c} deleted"
					if deleted_paths:
						log("Thumbnail cache — deleted files (auto):")
						for p in deleted_paths:
							log(f" - {p}")
					if failed_paths:
						log("Thumbnail cache — failed to delete (auto):")
						for p in failed_paths:
							log(f" - {p}")

				else:
					cache_msg = ""

				# --- Final UI feedback ---
				self.status.set(f"Processed: {done} file(s) in {dt}. Log: {os.path.basename(LOG_FILE)}{cache_msg}")
				log(f"Auto-unblock done: processed={done} duration={dt}{cache_msg}")

				if not self.auto_clear_cache.get():
					messagebox.showinfo(
						"Unblock completed",
						"If you still do not see thumbnails for unblocked files, use the\n“Clear thumbnail cache now” button (Quick actions)."
					)
				
				# Refresh Explorer (global + folder)
				shell_refresh_all()
				if blocked_paths:
					shell_refresh_dir(blocked_paths[0])
				log("Shell refresh broadcast after auto-unblock in choose_folder.")

				self.scan()
				

	def get_selected_extensions(self) -> List[str]:
		exts = [ext for ext, var in self.var_ext.items() if var.get()]
		custom = [e.strip() for e in self.custom_exts.get().split(",") if e.strip()]
		for e in custom:
			if not e.startswith("."):
				e = "." + e
			exts.append(e.lower())
		return sorted({e.lower() for e in exts})

	def _insert_info(self, text: str):
		self.tree.insert("", "end", text=text, values=("—",), tags=("info",))

	def _insert_file(self, path: str, blocked: bool):
		tag = "blocked" if blocked else "ok"
		status = "BLOCKED" if blocked else "OK"
		self.tree.insert("", "end", text=path, values=(status,), tags=(tag,))

	def set_status_counts(self, shown: int, shown_blocked: int, shown_clean: int, selected: Optional[int] = None):
		try:
			self.lbl_shown.config(text=f"Shown: {shown}")
			self.lbl_blocked.config(text=f"  |  Blocked: 🔴 {shown_blocked}", fg="#c0392b")
			self.lbl_clean.config(text=f"  |  Clean: 🟢 {shown_clean}", fg="#27ae60")
			self.lbl_total.config(text=f"  |  Total: {self.total_count}", fg="#7f8c8d")
			if selected is None:
				try:
					selected = len(self.tree.selection())
				except Exception:
					selected = 0
			self.lbl_selected.config(text=f"  |  Selected: {selected}", fg="#2c3e50")
			self.lbl_log.config(text=f"  —  Log: {os.path.basename(LOG_FILE)}", fg="#7f8c8d")
		except Exception:
			pass

	def update_selected_counter(self):
		try:
			sel = len(self.tree.selection())
		except Exception:
			sel = 0
		try:
			self.lbl_selected.config(text=f"  |  Selected: {sel}")
		except Exception:
			pass

	def refresh_tree(self):
		for item in self.tree.get_children():
			self.tree.delete(item)
		mode = self.filter_mode.get()
		shown = 0
		shown_blocked = 0
		shown_clean = 0
		for path, is_blocked in self.scan_results:
			if mode == "Blocked only" and not is_blocked:
				continue
			if mode == "OK only" and is_blocked:
				continue
			self._insert_file(path, blocked=is_blocked)
			shown += 1
			if is_blocked:
				shown_blocked += 1
			else:
				shown_clean += 1
		if shown == 0:
			self._insert_info("No items match the current filter.")
		self.set_status_counts(shown, shown_blocked, shown_clean, selected=0)

	def scan(self):
		# Reset tree
		for item in self.tree.get_children():
			self.tree.delete(item)

		root = self.selected_folder.get()
		if not root or root == "No folder selected" or not os.path.isdir(root):
			self.status.set("Please choose a folder.")
			return

		selected_exts = self.get_selected_extensions()
		if not selected_exts:
			self.status.set("Please select at least one file type (extension).")
			return

		# show overlay
		self._show_scan_overlay("Scan in progress… please wait.")
		self.status.set("Scanning...")
		self.update_idletasks()

		import time
		t0 = time.time()
		total = 0
		blocked = 0
		clean = 0
		results: List[Tuple[str, bool]] = []
		shown = 0
		mode = self.filter_mode.get()

		for p in iter_candidates(root, selected_exts, recursive=self.include_sub.get()):
			total += 1
			try:
				is_blocked = has_zone_identifier(p)
			except Exception:
				is_blocked = False
			results.append((p, is_blocked))
			if is_blocked:
				blocked += 1
			else:
				clean += 1

			# Stream into tree if matches current filter
			if (mode == "Blocked only" and not is_blocked) or (mode == "OK only" and is_blocked):
				pass
			else:
				self._insert_file(p, blocked=is_blocked)
				shown += 1

			if total % 50 == 0:
				# compute shown breakdown
				if mode == "All":
					shown_blocked = sum(1 for _p, _b in results if _b)
					shown_clean = shown - shown_blocked
				elif mode == "Blocked only":
					shown_blocked = shown
					shown_clean = 0
				else:
					shown_blocked = 0
					shown_clean = shown
				self.set_status_counts(shown, shown_blocked, shown_clean)
				self.update_idletasks()

		# Finalize
		self.scan_results = results
		self.total_count = total
		self.blocked_count = blocked
		self.clean_count = clean
		self._hide_scan_overlay()

		if total == 0:
			self.scan_results = []
			self._insert_info("No candidate file found with the selected extensions.")
			self.set_status_counts(0, 0, 0)
			self.status.set("No files found for the selected extensions.")
			log("Scan: 0 candidates")
		else:
			self.refresh_tree()
			self.set_status_counts(shown=(self.blocked_count + self.clean_count),
								   shown_blocked=self.blocked_count,
								   shown_clean=self.clean_count,
								   selected=0)
			dt = format_duration(time.time() - t0)
			log(f"Scan: {total} candidates | blocked: {blocked} | clean: {clean} | duration={dt}")
			self.status.set(f"Scan completed — Blocked: {blocked} | Clean: {clean} | Total: {total} | Time: {dt}")

	def select_all(self):
		for iid in self.tree.get_children():
			self.tree.selection_add(iid)
		self.update_selected_counter()

	def clear_selection(self):
		self.tree.selection_remove(self.tree.selection())
		self.update_selected_counter()

	def select_blocked_visible(self):
		self.clear_selection()
		for iid in self.tree.get_children():
			if "blocked" in self.tree.item(iid, "tags"):
				self.tree.selection_add(iid)
		self.update_selected_counter()

	def _post_unblock_cache_hint(self):
		if not self.auto_clear_cache.get():
			messagebox.showinfo(
				"Thumbnails",
				"If you still do not see thumbnails for unblocked files, click\n"
				"“Clear thumbnail cache now” (Quick actions)."
			)

	def unblock_selected(self):
		items = self.tree.selection()
		if not items or self._tree_shows_none():
			self.status.set("No item selected.")
			return
		paths: List[str] = []
		for iid in items:
			tags = self.tree.item(iid, "tags")
			if "blocked" in tags:
				paths.append(self.tree.item(iid, "text"))
		if not paths:
			self.status.set("No blocked file selected.")
			return

		import time
		win = tk.Toplevel(self); win.title("Processing…"); win.geometry("420x140"); win.resizable(False, False)
		tk.Label(win, text="Unblocking selected files…").pack(pady=(10,4))
		pbar = ttk.Progressbar(win, mode="determinate", length=360); pbar.pack(pady=4)
		info = tk.Label(win, text=""); info.pack()
		win.transient(self); win.grab_set(); win.focus_set()

		total_n = len(paths); pbar['maximum'] = total_n if total_n>0 else 1
		done = 0; t0 = time.time()
		for p in paths:
			meta = read_zone_identifier(p)
			if meta:
				kv = ";".join([f"{k}={v}" for k, v in meta.items()])
				log(f"ADS BEFORE DELETE: {p} | {kv}")
			else:
				log(f"ADS BEFORE DELETE: {p} | <empty or unreadable>")
			ok, msg = remove_zone_identifier(p)
			if ok and msg == "UNBLOCKED":
				shell_notify_file_update(p)
			if not ok:
				log(f"Verification failed — stream still present: {p}")
			log(f"{msg}: {p}")
			if ok: done += 1
			pbar['value'] = done
			info.config(text=f"Processed {done}/{total_n} — Remaining {total_n-done}")
			win.update_idletasks()

		dt = format_duration(time.time() - t0)
		try: win.destroy()
		except Exception: pass

		# Optional cache clear
		cache_msg = ""
		if self.auto_clear_cache.get():
			c, deleted_paths, failed_paths = clear_thumbnail_cache()
			cache_msg = f" | Thumbnail cache cleared: {c} deleted"
			# log détaillé
			if deleted_paths:
				log("Thumbnail cache — deleted files (auto):")
				for p in deleted_paths: log(f" - {p}")
			if failed_paths:
				log("Thumbnail cache — failed to delete (auto):")
				for p in failed_paths: log(f" - {p}")
		else:
			cache_msg = ""


		self.status.set(f"Processed: {done} file(s) in {dt}. Log: {os.path.basename(LOG_FILE)}{cache_msg}")
		log(f"Session summary — processed={done} duration={dt}{cache_msg}")

		self._post_unblock_cache_hint()
		
		# Refresh Explorer (global + folder)
		shell_refresh_all()
		if paths:
			shell_refresh_dir(paths[0])
		log("Shell refresh broadcast after unblock_selected.")

		self.scan()

	def unblock_all(self):
		if self._tree_shows_none():
			self.status.set("Nothing to unblock.")
			return
		blocked_paths = self._all_blocked_items()
		if not blocked_paths:
			self.status.set("Nothing to unblock.")
			return
		if not messagebox.askyesno("Confirmation", f"Unblock ALL blocked files? ({len(blocked_paths)} files)"):
			return

		import time
		win = tk.Toplevel(self); win.title("Processing…"); win.geometry("420x140"); win.resizable(False, False)
		tk.Label(win, text="Unblocking all visible blocked files…").pack(pady=(10,4))
		pbar = ttk.Progressbar(win, mode="determinate", length=360); pbar.pack(pady=4)
		info = tk.Label(win, text=""); info.pack()
		win.transient(self); win.grab_set(); win.focus_set()

		total_n = len(blocked_paths); pbar['maximum'] = total_n if total_n>0 else 1
		done = 0; t0 = time.time()
		for p in blocked_paths:
			meta = read_zone_identifier(p)
			if meta:
				kv = ";".join([f"{k}={v}" for k, v in meta.items()])
				log(f"ADS BEFORE DELETE: {p} | {kv}")
			else:
				log(f"ADS BEFORE DELETE: {p} | <empty or unreadable>")
			ok, msg = remove_zone_identifier(p)
			if ok and msg == "UNBLOCKED":
				shell_notify_file_update(p)
			if not ok:
				log(f"Verification failed — stream still present: {p}")
			log(f"{msg}: {p}")
			if ok: done += 1
			pbar['value'] = done
			info.config(text=f"Processed {done}/{total_n} — Remaining {total_n-done}")
			win.update_idletasks()

		dt = format_duration(time.time() - t0)
		try: win.destroy()
		except Exception: pass

		# Optional cache clear
		cache_msg = ""
		if self.auto_clear_cache.get():
			c, deleted_paths, failed_paths = clear_thumbnail_cache()
			cache_msg = f" | Thumbnail cache cleared: {c} deleted"
			# log détaillé
			if deleted_paths:
				log("Thumbnail cache — deleted files (auto):")
				for p in deleted_paths: log(f" - {p}")
			if failed_paths:
				log("Thumbnail cache — failed to delete (auto):")
				for p in failed_paths: log(f" - {p}")
		else:
			cache_msg = ""

		self.status.set(f"Processed: {done} file(s) in {dt}. Log: {os.path.basename(LOG_FILE)}{cache_msg}")
		log(f"Unblock-all done: processed={done} duration={dt}{cache_msg}")

		self._post_unblock_cache_hint()
		
		# Refresh Explorer (global + folder)
		shell_refresh_all()
		if blocked_paths:
			shell_refresh_dir(blocked_paths[0])
		log("Shell refresh broadcast after unblock_all.")

		self.scan()

	# ----- Utils -----
	def _tree_shows_none(self) -> bool:
		children = self.tree.get_children()
		if len(children) != 1:
			return False
		iid = children[0]
		return "info" in self.tree.item(iid, "tags")

	def _all_blocked_items(self) -> List[str]:
		paths: List[str] = []
		for iid in self.tree.get_children():
			if "blocked" in self.tree.item(iid, "tags"):
				paths.append(self.tree.item(iid, "text"))
		return paths


# ---------- CLI mode ----------
DEFAULT_CLI_EXTS = [".pdf", ".docx", ".xlsx", ".pptx", ".zip", ".exe"]


def run_cli(args: List[str]) -> int:
	parser = argparse.ArgumentParser(
		prog="zoneid_unblocker.py",
		description="Scan and remove NTFS ADS 'Zone.Identifier' (logs content first). Works on folders or single files."
	)
	parser.add_argument("path", nargs="?", help="Target file or folder path")
	parser.add_argument("--ext", dest="exts", default=None,
						help="Comma-separated extensions to include (e.g. .pdf,.docx). Default: .pdf,.docx,.xlsx,.pptx,.zip,.exe")
	parser.add_argument("--recurse", action="store_true", help="Recurse into subdirectories when path is a folder")
	parser.add_argument("--auto", action="store_true", help="Automatically remove ADS for all detected files")
	parser.add_argument("--log", dest="log_path", default=None, help="Custom log file path")
	parser.add_argument("-q", "--quiet", action="store_true", help="Less verbose console output (still logs to file)")
	parser.add_argument("-V", "--version", action="store_true", help="Show version and exit")
	parser.add_argument("-H", "--hostinfo", action="store_true", help="Print host/user and filesystem info then exit")

	ns = parser.parse_args(args)

	if ns.version:
		print(f"ZoneID Unblocker version {APP_VERSION} ({APP_RELEASE_DATE})")
		return 0

	if ns.hostinfo:
		print(f"Host: {socket.gethostname()} | User: {getpass.getuser()}")
		print(f"OS: {platform.platform()} | Python: {platform.python_version()}")
		return 0

	if not ns.path:
		return 2

	set_log_path(ns.log_path)

	log("=== ZoneID Unblocker CLI start ===")
	log(f"App dir: {APP_DIR}")
	log(f"Config: {CONFIG_FILE}")
	log(f"Logs dir: {LOG_DIR}")
	log(f"Host: {socket.gethostname()} | User: {getpass.getuser()}")
	log(f"OS: {platform.platform()} | Python: {platform.python_version()}")

	check_log_dir_quota_and_cleanup(gui_mode=False)

	target = os.path.abspath(ns.path)
	if not os.path.exists(target):
		print(f"ERROR: Path not found: {target}")
		return 1

	exts = normalize_ext_list(ns.exts, defaults=DEFAULT_CLI_EXTS)
	if not exts:
		print("WARNING: No extensions selected; nothing to scan.")
		return 0

	fs = get_filesystem_type(target)
	log(f"Selected path: {target}")
	log(f"Filesystem type: {fs} | Recurse={ns.recurse} | Auto={ns.auto}")
	log(f"Extensions: {','.join(exts)}")
	if not ns.quiet:
		print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] Scanning: {target}")
		print(f"[i] FS: {fs} | Recurse={ns.recurse} | Auto={ns.auto} | Ext={','.join(exts)}")

	total = 0
	blocked = 0
	clean = 0
	for p in iter_candidates(target, exts, recursive=ns.recurse):
		total += 1
		try:
			is_blocked = has_zone_identifier(p)
		except Exception:
			is_blocked = False
		if is_blocked:
			blocked += 1
		else:
			clean += 1
		if not ns.quiet:
			label = "BLOCKED" if is_blocked else "OK"
			print(f"[{label}] {p}")

	log(f"Scan: {total} candidates | blocked: {blocked} | clean: {clean}")

	processed = 0
	if ns.auto and blocked:
		import time
		t0 = time.time()
		for p in iter_candidates(target, exts, recursive=ns.recurse):
			try:
				if not has_zone_identifier(p):
					continue
			except Exception:
				continue
			meta = read_zone_identifier(p)
			if meta:
				kv = ";".join([f"{k}={v}" for k, v in meta.items()])
				log(f"ADS BEFORE DELETE: {p} | {kv}")
			else:
				log(f"ADS BEFORE DELETE: {p} | <empty or unreadable>")
			ok, msg = remove_zone_identifier(p)
			if ok and msg == "UNBLOCKED":
				shell_notify_file_update(p)
			if not ok:
				log(f"Verification failed — stream still present: {p}")
			log(f"{msg}: {p}")
			if not ns.quiet:
				print(f"{msg}: {p}")
			if ok:
				processed += 1

		dt = format_duration(time.time() - t0)
		if not ns.quiet:
			print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] Done. {processed} file(s) processed in {dt}. Log: {LOG_FILE}")
		log(f"CLI auto-unblock done: processed={processed} duration={dt}")

	else:
		if not ns.quiet and blocked:
			print("\nRun again with --auto to unblock detected files automatically.")
		elif not ns.quiet and not blocked:
			print("No blocked file found.")

	log("=== ZoneID Unblocker CLI end ===")
	return 0


# ---------- Entrypoint ----------
if __name__ == "__main__":
	args = sys.argv[1:]
	if args:
		rc = run_cli(args)
		if rc == 2:
			app = App()
			try:
				app.mainloop()
			finally:
				log("=== ZoneID Unblocker end ===")
		else:
			sys.exit(rc)
	else:
		app = App()
		try:
			app.mainloop()
		finally:
			log("=== ZoneID Unblocker end ===")
