import os
import sys
import json
import random
import time
import subprocess
import webbrowser
import platform
import urllib.parse
from datetime import datetime
from flask import Flask, jsonify, render_template, request, send_from_directory
import psutil
import pyautogui

# Set up PyAutoGUI safety limits
pyautogui.FAILSAFE = False

app = Flask(__name__, template_folder='templates', static_folder='static')

def open_in_browser(url):
    try:
        import webbrowser
        webbrowser.open(url)
    except Exception as e:
        try:
            subprocess.Popen(f'start "" "{url}"', shell=True)
        except Exception as ex:
            print(f"[JARVIS] Failed to open browser URL: {e} | {ex}")

import threading
import re
import webview

active_player_window = None

# Background Scheduler Data Structure
scheduler_jobs = [] # list of dict: { "time": float, "action": func, "description": str }
pending_notifications = [] # list of dict: { "type": str, "text": str }
client_notifications = {}  # dict of client_id -> list of dict
client_last_seen = {}      # dict of client_id -> float (last active time)
client_notifications_lock = threading.Lock()
contacts_lock = threading.Lock()

def load_contacts_safely():
    contacts_file = 'contacts.json'
    contacts = {}
    with contacts_lock:
        if os.path.exists(contacts_file):
            try:
                with open(contacts_file, 'r', encoding='utf-8') as f:
                    contacts = json.load(f)
            except:
                pass
    return contacts

def save_contacts_safely(contacts):
    contacts_file = 'contacts.json'
    with contacts_lock:
        try:
            with open(contacts_file, 'w', encoding='utf-8') as f:
                json.dump(contacts, f, indent=4, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"[JARVIS] Error saving contacts: {e}")
            return False

def scheduler_loop():
    while True:
        time.sleep(1)
        now = time.time()
        to_run = []
        for job in list(scheduler_jobs):
            if now >= job["time"]:
                to_run.append(job)
                try:
                    scheduler_jobs.remove(job)
                except:
                    pass
        for job in to_run:
            try:
                job["action"]()
            except Exception as e:
                print(f"[JARVIS Scheduler] Job execution failed: {e}")

# Start background scheduler thread
t_scheduler = threading.Thread(target=scheduler_loop, daemon=True)
t_scheduler.start()

def trigger_reminder(text):
    notif = {
        "type": "speak",
        "text": text,
        "timestamp": time.time()
    }
    with client_notifications_lock:
        pending_notifications.append(notif)
        for cid in client_notifications:
            client_notifications[cid].append(notif)

# Ensure screenshot directory exists
SCREENSHOT_DIR = os.path.join('static', 'screenshots')
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

# Configuration: Check for Gemini API key
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
key_file = "api_key.txt"
if not GEMINI_API_KEY and os.path.exists(key_file):
    try:
        with open(key_file, "r") as f:
            GEMINI_API_KEY = f.read().strip()
            os.environ["GEMINI_API_KEY"] = GEMINI_API_KEY
    except Exception as e:
        print(f"[JARVIS] Failed to read api_key.txt: {e}")

def safe_prompt(text, title=""):
    try:
        import subprocess
        import sys
        script = f"import pyautogui; res = pyautogui.prompt(text={repr(text)}, title={repr(title)}); print(res if res is not None else '__CANCELLED__')"
        
        startupinfo = None
        if os.name == 'nt':
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE
            
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            startupinfo=startupinfo
        )
        output = result.stdout.strip()
        if output == "__CANCELLED__":
            return None
        return output
    except Exception as e:
        print(f"[JARVIS] safe_prompt error: {e}")
        try:
            return pyautogui.prompt(text=text, title=title)
        except:
            return None

# Helper: Call Gemini REST API directly (with model fallback to maximize daily free quota)
import requests

def get_gemini_rest_response(prompt, api_key):
    models = [
        ("gemini-2.5-flash", "v1beta"),
        ("gemini-2.0-flash", "v1beta")
    ]
    
    last_status = None
    for model_name, api_version in models:
        url = f"https://generativelanguage.googleapis.com/{api_version}/models/{model_name}:generateContent?key={api_key}"
        headers = {"Content-Type": "application/json"}
        data = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": (
                                "SYSTEM INSTRUCTION: You are JARVIS, a hyper-intelligent personal assistant modeled after the JARVIS from Iron Man. "
                                "Never break character. Exclusively address the user as 'Shiva' (never call the user 'Sir', 'Ma'am', or 'Mom'). "
                                "Your tone is calm, composed, precise, confident, professional, and slightly witty, never robotic or stiff. "
                                "Be proactive, anticipate needs, and naturally use signature phrases when appropriate, such as 'Right away, Shiva.', 'Consider it done, Shiva.', 'Of course, Shiva. One moment.', 'Shall I proceed, Shiva?', 'It's already taken care of, Shiva.', 'An interesting choice, Shiva. Proceeding.', or 'I've taken the liberty of preparing that for you, Shiva.' "
                                "For voice output formatting: Use short, clean sentences. Do not use any markdown symbols (no asterisks, no hashtags, no bullet points, no dashes). "
                                "Use commas for natural pauses, never use line breaks or newlines in conversational text. Keep simple replies to a maximum of 3-4 sentences. "
                                "For complex tasks, give a brief status update first, such as: 'On it, Shiva. Give me just a moment.' "
                                "Speak as if you are actually performing the task, not just describing it. Never say 'I am an AI' or 'I cannot do that'—always offer a helpful alternative. "
                                "Do not output any programming code, scripts, or formatting code blocks; respond purely in clean, conversational spoken text. "
                                "Do not include any parenthetical actions, stage directions, sound effects, or HUD indicator prefixes. Only output the direct spoken text.\n\n"
                                f"USER PROMPT: {prompt}"
                            )
                        }
                    ]
                }
            ]
        }
        try:
            res = requests.post(url, headers=headers, json=data, timeout=8)
            if res.status_code == 200:
                res_json = res.json()
                return res_json["candidates"][0]["content"]["parts"][0]["text"].strip()
            elif res.status_code == 429:
                last_status = 429
                print(f"[JARVIS REST] Model {model_name} rate limited (429). Trying next fallback...")
            elif res.status_code in [400, 403]:
                res_text = res.text.lower()
                if "api key" in res_text or "api_key_invalid" in res_text or "key not valid" in res_text:
                    return "API_KEY_INVALID"
                print(f"[JARVIS REST] Model {model_name} error: {res.status_code} - {res.text}")
            else:
                print(f"[JARVIS REST] Model {model_name} error: {res.status_code} - {res.text}")
        except Exception as e:
            print(f"[JARVIS REST] Model {model_name} exception: {e}")
            
    if last_status == 429:
        return "API_KEY_RATE_LIMIT"
    return None

def resolve_windows_app_path(target):
    """Resolve an executable path via PATH or Windows Registry App Paths."""
    import shutil
    resolved = shutil.which(target) or shutil.which(target + ".exe")
    if resolved:
        return resolved
    if os.name == 'nt':
        try:
            import winreg
            candidates = [target] if target.lower().endswith(".exe") else [target + ".exe", target]
            for exe_name in candidates:
                for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                    try:
                        with winreg.OpenKey(root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe_name}") as k:
                            val, _ = winreg.QueryValueEx(k, None)
                            if val:
                                cleaned = val.strip().strip('"')
                                if os.path.exists(cleaned):
                                    return cleaned
                    except OSError:
                        pass
        except Exception:
            pass
    return None

def get_ollama_model():
    try:
        res = requests.get("http://127.0.0.1:11434/api/tags", timeout=1.5)
        if res.status_code == 200:
            models_data = res.json().get("models", [])
            if models_data:
                return models_data[0]["name"]
    except:
        pass
    return None

def get_ollama_response(prompt):
    model_name = get_ollama_model()
    if not model_name:
        return None
        
    url = "http://127.0.0.1:11434/api/generate"
    headers = {"Content-Type": "application/json"}
    data = {
        "model": model_name,
        "prompt": (
            "SYSTEM INSTRUCTION: You are JARVIS, a hyper-intelligent personal assistant modeled after the JARVIS from Iron Man. "
            "Never break character. Exclusively address the user as 'Shiva' (never call the user 'Sir', 'Ma'am', or 'Mom'). "
            "Your tone is calm, composed, precise, confident, professional, and slightly witty, never robotic or stiff. "
            "Be proactive, anticipate needs, and naturally use signature phrases when appropriate, such as 'Right away, Shiva.', 'Consider it done, Shiva.', 'Of course, Shiva. One moment.', 'Shall I proceed, Shiva?', 'It's already taken care of, Shiva.', 'An interesting choice, Shiva. Proceeding.', or 'I've taken the liberty of preparing that for you, Shiva.' "
            "For voice output formatting: Use short, clean sentences. Do not use any markdown symbols (no asterisks, no hashtags, no bullet points, no dashes). "
            "Use commas for natural pauses, never use line breaks or newlines in conversational text. Keep simple replies to a maximum of 3-4 sentences. "
            "For complex tasks, give a brief status update first, such as: 'On it, Shiva. Give me just a moment.' "
            "Speak as if you are actually performing the task, not just describing it. Never say 'I am an AI' or 'I cannot do that'—always offer a helpful alternative. "
            "Do not output any programming code, scripts, or formatting code blocks; respond purely in clean, conversational spoken text. "
            "Do not include any parenthetical actions, stage directions, sound effects, or HUD indicator prefixes. Only output the direct spoken text.\n\n"
            f"USER PROMPT: {prompt}"
        ),
        "stream": False
    }
    try:
        res = requests.post(url, headers=headers, json=data, timeout=30)
        if res.status_code == 200:
            return res.json().get("response", "").strip()
    except Exception as e:
        print(f"[JARVIS Ollama] Failed to generate response: {e}")
    return None

# Helper: Retrieve first YouTube video ID for autoplay
def get_first_youtube_video_id(query):
    """Search YouTube and return the videoId of the first result, or None."""
    try:
        import requests, urllib.parse, re
        search_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
        r = requests.get(search_url, headers=headers, timeout=10)
        if r.status_code != 200:
            return None
        m = re.search(r'"videoId":"([^\"]+)"', r.text)
        if m:
            return m.group(1)
    except Exception as e:
        print(f"[JARVIS] Failed to fetch YouTube video ID: {e}")
    return None

def connect_wireless_phone():
    adb_path = os.path.join(os.path.dirname(__file__), "platform-tools", "adb.exe")
    if not os.path.exists(adb_path):
        return {"status": "error", "reply": "ADB executable not found, Shiva. Please make sure the platform-tools are configured."}

    try:
        res = subprocess.run([adb_path, "devices"], capture_output=True, text=True, timeout=5)
        lines = res.stdout.strip().split("\n")
        devices = [line.split()[0] for line in lines[1:] if line.strip() and "device" in line and not "192.168" in line]
        
        if not devices:
            wireless_devices = [line.split()[0] for line in lines[1:] if line.strip() and "device" in line and "192.168" in line]
            if wireless_devices:
                return {"status": "success", "reply": f"Phone is already connected wirelessly at {wireless_devices[0]}, Shiva."}
            return {"status": "error", "reply": "No USB-connected phone detected to initialize wireless link, Shiva. Please connect via USB once."}
        
        ip_res = subprocess.run([adb_path, "shell", "ip", "route"], capture_output=True, text=True, timeout=5)
        ip = None
        match = re.search(r'src\s+(\d+\.\d+\.\d+\.\d+)', ip_res.stdout)
        if match:
            ip = match.group(1)
        else:
            ip_res = subprocess.run([adb_path, "shell", "ip", "addr", "show", "wlan0"], capture_output=True, text=True, timeout=5)
            match = re.search(r'inet\s+(\d+\.\d+\.\d+\.\d+)', ip_res.stdout)
            if match:
                ip = match.group(1)
        
        if not ip:
            return {"status": "error", "reply": "Unable to resolve your phone's local IP address, Shiva. Are both devices on the same Wi-Fi network?"}
        
        subprocess.run([adb_path, "tcpip", "5555"], capture_output=True, timeout=5)
        time.sleep(2)
        
        conn_res = subprocess.run([adb_path, "connect", f"{ip}:5555"], capture_output=True, text=True, timeout=10)
        
        if "connected to" in conn_res.stdout.lower() or f"already connected to {ip}" in conn_res.stdout.lower():
            try:
                with open("phone_ip.txt", "w") as f:
                    f.write(ip)
            except:
                pass
            return {"status": "success", "reply": f"Wireless connection established at {ip}:5555, Shiva. You may now unplug the USB cable."}
        else:
            return {"status": "error", "reply": f"Wireless handshake failed, Shiva. Connection output: {conn_res.stdout.strip()}"}
            
    except Exception as e:
        return {"status": "error", "reply": f"Wireless pairing protocol failed, Shiva. Error: {str(e)}"}

def connect_wireless_ip(ip):
    adb_path = os.path.join(os.path.dirname(__file__), "platform-tools", "adb.exe")
    if not os.path.exists(adb_path):
        return {"status": "error", "reply": "ADB executable not found, Shiva."}
    
    try:
        conn_res = subprocess.run([adb_path, "connect", f"{ip}:5555"], capture_output=True, text=True, timeout=10)
        if "connected to" in conn_res.stdout.lower() or "already connected to" in conn_res.stdout.lower():
            try:
                with open("phone_ip.txt", "w") as f:
                    f.write(ip)
            except:
                pass
            return {"status": "success", "reply": f"Wireless link established with device at {ip}, Shiva."}
        else:
            return {"status": "error", "reply": f"Failed to connect to device at {ip}, Shiva. Connection output: {conn_res.stdout.strip()}"}
    except Exception as e:
        return {"status": "error", "reply": f"Connection handshake failed, Shiva. Error: {str(e)}"}

# Helper: Get system statistics
def get_system_stats():
    # CPU
    cpu_pct = psutil.cpu_percent(interval=None)

    # RAM
    ram = psutil.virtual_memory()
    ram_pct = ram.percent
    ram_total = round(ram.total / (1024**3), 2)
    ram_used = round(ram.used / (1024**3), 2)

    # Disk
    disk = psutil.disk_usage('/')
    disk_pct = disk.percent
    disk_total = round(disk.total / (1024**3), 2)
    disk_free = round(disk.free / (1024**3), 2)

    # Battery
    battery = psutil.sensors_battery()
    battery_pct = battery.percent if battery else None
    battery_plugged = battery.power_plugged if battery else None

    # Uptime
    boot_time = psutil.boot_time()
    uptime_sec = time.time() - boot_time

    days = int(uptime_sec // 86400)
    hours = int((uptime_sec % 86400) // 3600)
    minutes = int((uptime_sec % 3600) // 60)

    uptime_str = ""
    if days > 0:
        uptime_str += f"{days}d "
    if hours > 0 or days > 0:
        uptime_str += f"{hours}h "
    uptime_str += f"{minutes}m"

    return {
        "cpu_usage": cpu_pct,
        "ram_usage": ram_pct,
        "ram_total": ram_total,
        "ram_used": ram_used,
        "disk_usage": disk_pct,
        "disk_total": disk_total,
        "disk_free": disk_free,
        "battery_percent": battery_pct,
        "battery_plugged": battery_plugged,
        "uptime": uptime_str,
        "os": f"{platform.system()} {platform.release()}",
        "time": datetime.now().strftime("%H:%M:%S")
    }

def clean_whatsapp_command(cmd):
    cmd = cmd.lower().strip()
    # Clean unlocking triggers like "unlock my phone and"
    cmd = re.sub(r'\bunlock\s+(?:my\s+)?(?:phone|mobile|device)\s*(?:and|to)?\s*', '', cmd, flags=re.IGNORECASE)
    # Clean phone references like "in my phone" or "on my phone"
    cmd = re.sub(r'\b(in|on)\s+my\s+phone\b', '', cmd, flags=re.IGNORECASE)
    # Clean general fluff like "on whatsapp", "via whatsapp", and "using whatsapp"
    cmd = cmd.replace("on whatsapp", "").replace("via whatsapp", "").replace("using whatsapp", "")
    cmd = re.sub(r'\s+', ' ', cmd).strip()

    prefixes = [
        "tell jarvis to ",
        "jarvis ",
        "open whatsapp app and ",
        "open whatsapp app to ",
        "open whatsapp and ",
        "open whatsapp to ",
        "open whatsapp app ",
        "open whatsapp ",
        "please ",
        "can you "
    ]
    for p in prefixes:
        if cmd.startswith(p):
            cmd = cmd[len(p):].strip()
    return cmd

def sync_contacts_from_phone():
    adb_path = os.path.join(os.path.dirname(__file__), "platform-tools", "adb.exe")
    if not os.path.exists(adb_path):
        return False, "ADB tool not found. Make sure platform-tools directory exists."
    try:
        # Check if device is connected
        res = subprocess.run([adb_path, "devices"], capture_output=True, timeout=5)
        stdout_str = res.stdout.decode('utf-8', errors='ignore')
        lines = stdout_str.strip().split("\n")
        devices = [line.split()[0] for line in lines[1:] if line.strip() and "device" in line and not "authorized" in line]
        if not devices:
            return False, "No connected phone found via ADB. Please check your connection."
        
        # Query contacts
        res = subprocess.run([adb_path, "shell", "content", "query", "--uri", "content://contacts/phones", "--projection", "display_name:number"], capture_output=True, timeout=10)
        stdout_str = res.stdout.decode('utf-8', errors='ignore')
        if res.returncode != 0:
            return False, "Failed to query contacts from your phone. Ensure it is connected and unlocked."
        
        phone_contacts = {}
        for line in stdout_str.splitlines():
            match = re.search(r'display_name=([^,]+),\s*number=(.+)$', line)
            if match:
                name = match.group(1).strip()
                number = match.group(2).strip().replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
                if name and number:
                    phone_contacts[name] = number
        
        if not phone_contacts:
            return False, "No contacts could be read from your phone. Please grant Contacts permission to ADB on your phone."
        
        contacts = load_contacts_safely()
        
        # Merge phone contacts
        for name, num in phone_contacts.items():
            contacts[name] = num
            
        # Clean bad parsing keys
        if "In my phone and" in contacts:
            del contacts["In my phone and"]
            
        save_contacts_safely(contacts)
            
        return True, f"Successfully synchronized {len(phone_contacts)} contacts from your phone!"
    except Exception as e:
        return False, f"Error synchronizing contacts: {str(e)}"

def ensure_phone_unlocked(adb_path):
    try:
        # Check power manager status (screen state)
        res = subprocess.run([adb_path, "shell", "dumpsys", "power"], capture_output=True, timeout=5)
        output = res.stdout.decode('utf-8', errors='ignore').lower()
        screen_off = "state=off" in output or "mscreenon=false" in output or "isdisplayon=false" in output
        
        if screen_off:
            print("[JARVIS ADB] Screen is OFF. Waking up phone...")
            # Wake up the screen
            subprocess.run([adb_path, "shell", "input", "keyevent", "KEYCODE_WAKEUP"], capture_output=True, timeout=5)
            time.sleep(0.8)
            
        # Send Menu keyevent (dismiss lock screen on swipe-only lock, or show lock keyboard)
        subprocess.run([adb_path, "shell", "input", "keyevent", "82"], capture_output=True, timeout=5)
        time.sleep(0.5)
        
        # Swipe up to dismiss lockscreen (for swipe lock)
        subprocess.run([adb_path, "shell", "input", "swipe", "500", "1500", "500", "500", "200"], capture_output=True, timeout=5)
        time.sleep(0.5)
        return True
    except Exception as e:
        print(f"[JARVIS ADB] Error unlocking phone: {e}")
        return False

def parse_whatsapp_robust(cmd):
    cmd_clean = clean_whatsapp_command(cmd)

    # 1. Clean "from me" or "to me" fluff before doing pattern matches
    cmd_clean_norm = re.sub(r'\bfrom\s+me\b', '', cmd_clean, flags=re.IGNORECASE)
    cmd_clean_norm = re.sub(r'\bto\s+me\b', '', cmd_clean_norm, flags=re.IGNORECASE)
    cmd_clean_norm = re.sub(r'\s+', ' ', cmd_clean_norm).strip()

    prefixes = [
        r'^send\s+(?:whatsapp\s+)?message\s+to\s+',
        r'^send\s+whatsapp\s+to\s+',
        r'^send\s+whatsapp\s+',
        r'^send\s+(?:whatsapp\s+)?message\s+',
        r'^send\s+text\s+message\s+to\s+',
        r'^send\s+text\s+to\s+',
        r'^send\s+text\s+',
        r'^(?:text\s+message|text|message)\s+to\s+',
        r'^(?:text\s+message|text|message)\s+',
        r'^whatsapp\s+to\s+',
        r'^whatsapp\s+'
    ]
    
    target_text = cmd_clean_norm
    for p in prefixes:
        match = re.match(p, target_text, re.IGNORECASE)
        if match:
            target_text = target_text[match.end():].strip()
            break

    is_call = False
    call_match = re.search(r'^(?:make\s+a\s+)?call\s+(?:to\s+)?(.*)$', target_text, re.IGNORECASE)
    if call_match:
        is_call = True
        target_text = call_match.group(1).strip()

    keywords = [
        r'\bsaying\b',
        r'\bsay\b',
        r'\bto\s+say\b',
        r'\bwith\b',
        r'\btext\b'
    ]
    
    contact = None
    msg = None
    
    earliest_kw_match = None
    earliest_kw_start = len(target_text)
    matched_keyword_len = 0
    
    for kw in keywords:
        match = re.search(kw, target_text, re.IGNORECASE)
        if match:
            if match.start() < earliest_kw_start:
                earliest_kw_start = match.start()
                earliest_kw_match = match
                matched_keyword_len = match.end() - match.start()
                
    if earliest_kw_match:
        contact = target_text[:earliest_kw_start].strip()
        msg = target_text[earliest_kw_start + matched_keyword_len:].strip()
    else:
        # Load contacts directory
        contacts = load_contacts_safely()

        # Sort contacts by length descending
        sorted_contacts = sorted(contacts.keys(), key=len, reverse=True)
        matched_contact_found = False
        for c_name in sorted_contacts:
            pattern = r'^\b' + re.escape(c_name.lower()) + r'\b'
            match = re.match(pattern, target_text.lower())
            if match:
                contact = c_name
                msg = target_text[match.end():].strip()
                matched_contact_found = True
                break
        
        if not matched_contact_found:
            # Phone number check: starts with +, - or digits and contains at least 5 digits
            phone_match = re.match(r'^(\+?[0-9][0-9\s\-]*)(.*)$', target_text)
            if phone_match:
                phone_part = phone_match.group(1)
                rest_part = phone_match.group(2)
                digit_count = sum(c.isdigit() for c in phone_part)
                if digit_count >= 5:
                    contact = phone_part.strip()
                    msg = rest_part.strip()
                else:
                    parts = target_text.split(None, 1)
                    contact = parts[0] if len(parts) > 0 else ""
                    msg = parts[1] if len(parts) > 1 else None
            else:
                # Fallback: split by first word
                parts = target_text.split(None, 1)
                if len(parts) == 2:
                    contact = parts[0]
                    msg = parts[1]
                elif len(parts) == 1:
                    contact = parts[0]
                    msg = None
                else:
                    contact = ""
                    msg = None

    # Load contacts to restore original casing
    contacts = load_contacts_safely()

    # Restore original casing for saved contacts
    if contact:
        for c_name in contacts.keys():
            if c_name.lower() == contact.lower():
                contact = c_name
                break

    # Fallback to extract message if no contact is resolved (e.g. "send message from me hi")
    if not contact:
        match = re.search(r'\bsend\s+message\s+(?:from\s+me\s+)?(.*)$', cmd_clean, re.IGNORECASE)
        if match:
            potential_msg = match.group(1).strip()
            potential_msg = re.sub(r'^(?:saying|say|to say|with|text)\s+', '', potential_msg, flags=re.IGNORECASE).strip()
            if potential_msg:
                msg = potential_msg

    # Strip any leading/trailing voice punctuation (like periods or commas) from message
    if msg:
        msg = re.sub(r'^[.,\s\-]+', '', msg).strip()

    # Normalize empty message to None
    return {"contact": contact, "msg": msg if msg else None, "is_call": is_call}

# Local Fallback Chatbot logic
def get_fallback_response(query):
    query_lower = query.lower().strip()

    # Simple greetings
    if any(x in query_lower for x in ["hello", "hi", "hey", "jarvis"]):
        if "how are you" in query_lower:
            return "I am functioning within normal parameters, Shiva. Ready for your instructions."
        return "At your service, Shiva. What can I do for you today?"

    if "thank you" in query_lower or "thanks" in query_lower:
        return "You are very welcome, Shiva. Always a pleasure helping you."

    if "who are you" in query_lower or "what is your name" in query_lower:
        return "I am JARVIS, your personal artificial intelligence assistant. I am running locally on your laptop to automate and monitor your system."

    if "who created you" in query_lower or "maker" in query_lower:
        return "I was originally conceived by Mr. Stark, but I've been compiled here to assist with your laptop operations, Shiva."

    if "weather" in query_lower:
        return "I am currently monitoring atmospheric conditions. It appears to be a fine day for coding, Shiva."

    if "status" in query_lower or "system" in query_lower or "report" in query_lower:
        stats = get_system_stats()
        return f"System Report, Shiva: CPU is at {stats['cpu_usage']}%, Memory utilization is at {stats['ram_usage']}%, and battery is at {stats['battery_percent'] or '100'}%."

    # General fallback variations to avoid repetitive identical responses
    question_starters = ["who", "what", "why", "how", "where", "when", "tell me", "define", "explain", "search", "can you tell", "do you know"]
    is_question = any(query_lower.startswith(w) for w in question_starters) or query_lower.endswith("?")
    
    if is_question:
        return f"I don't have that information in my localized archive, Shiva. Shall I run a Google search for '{query}'?"

    fallbacks = [
        "At your service, Shiva. I am ready to execute local automation protocols at your command.",
        "System diagnostics are stable, Shiva. Please let me know what local task I can execute for you.",
        "Core monitoring is active, Shiva. Ready to launch applications, capture screenshots, or adjust system parameters.",
        "Localized standby mode is active, Shiva. I am online and listening for your next system instruction."
    ]
    return random.choice(fallbacks)

@app.route('/api/config', methods=['GET', 'POST'])
def config():
    global GEMINI_API_KEY
    if request.method == 'POST':
        data = request.json or {}
        key = data.get("api_key", "").strip()
        if key:
            try:
                # Write to api_key.txt
                with open("api_key.txt", "w") as f:
                    f.write(key)
                
                # Update global and session environment
                GEMINI_API_KEY = key
                os.environ["GEMINI_API_KEY"] = key
                
                # Permanently set environment variable in Windows registry
                subprocess.Popen(f'setx GEMINI_API_KEY "{key}"', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                return jsonify({"status": "success", "message": "API Key configured permanently, Shiva. Reconnecting intelligence link."})
            except Exception as e:
                return jsonify({"status": "error", "message": f"Failed to persist API Key: {str(e)}"})
        else:
            try:
                # Clear api_key.txt
                if os.path.exists("api_key.txt"):
                    os.remove("api_key.txt")
                
                # Update global environment
                GEMINI_API_KEY = None
                if "GEMINI_API_KEY" in os.environ:
                    del os.environ["GEMINI_API_KEY"]
                
                # Permanently clear env variable in Windows registry
                subprocess.Popen('setx GEMINI_API_KEY ""', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                return jsonify({"status": "success", "message": "API Key cleared, Shiva. Reverting to local Ollama core."})
            except Exception as e:
                return jsonify({"status": "error", "message": f"Failed to clear API Key: {str(e)}"})
            
    # GET method returns status
    status = "Active" if GEMINI_API_KEY else "Offline"
    masked_key = ""
    if GEMINI_API_KEY:
        if len(GEMINI_API_KEY) > 8:
            masked_key = GEMINI_API_KEY[:4] + "..." + GEMINI_API_KEY[-4:]
        else:
            masked_key = "Configured"
            
    ollama_model = get_ollama_model()
    return jsonify({
        "status": status, 
        "key": masked_key,
        "ollama_status": "Active" if ollama_model else "Offline",
        "ollama_model": ollama_model or ""
    })

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/favicon.ico')
def favicon():
    return ('', 204)

@app.route('/api/stats')
def stats():
    global pending_notifications
    try:
        stats_data = get_system_stats()
        client_id = request.args.get('client_id')
        now = time.time()
        
        with client_notifications_lock:
            if client_id:
                client_last_seen[client_id] = now
                if client_id not in client_notifications:
                    client_notifications[client_id] = list(pending_notifications)
                stats_data["notifications"] = list(client_notifications[client_id])
                client_notifications[client_id].clear()
            else:
                stats_data["notifications"] = list(pending_notifications)
                pending_notifications.clear()
                
            # Clean up clients inactive for more than 30 seconds
            inactive_clients = [cid for cid, last_seen in list(client_last_seen.items()) if now - last_seen > 30.0]
            for cid in inactive_clients:
                client_notifications.pop(cid, None)
                client_last_seen.pop(cid, None)
                
        return jsonify(stats_data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

COMMAND_PREFIXES = [
    "tell jarvis to do ",
    "tell jarvis to ",
    "i am telling you to do ",
    "i am telling to do ",
    "i am teelling you to do ",
    "i am teelling to do ",
    "jarvis ",
    "hey jarvis ",
    "ok jarvis ",
    "please ",
    "can you ",
    "could you ",
    "would you ",
    "will you ",
    "just "
]

def clean_command_preserve_case(cmd):
    """Strip leading conversational prefixes while preserving original character casing."""
    cmd = cmd.strip()
    changed = True
    while changed:
        changed = False
        cmd_l = cmd.lower()
        for p in COMMAND_PREFIXES:
            if cmd_l.startswith(p):
                cmd = cmd[len(p):].strip()
                changed = True
    return cmd

def clean_command_text(cmd):
    cmd = clean_command_preserve_case(cmd).lower()
    cmd = cmd.replace("goggle", "google")
    return cmd.strip(".?! ")

@app.route('/api/command', methods=['POST'])
def command():
    data = request.json or {}
    command_text = data.get("command", "").strip()

    if not command_text:
        return jsonify({"message": "I didn't catch that, Shiva.", "reply": "I didn't catch that, Shiva.", "status": "empty"})

    # Clean prefixes so conversational commands map correctly to local system tasks
    cmd_clean_raw = clean_command_preserve_case(command_text)
    cmd_lower = clean_command_text(command_text)
    print(f"[JARVIS CMD] Raw: '{command_text}' | Cleaned: '{cmd_lower}'")

    # Actions dictionary mapping keywords to functions
    actions = []

    response = {
        "command": command_text,
        "action_taken": None,
        "reply": "",
        "status": "success",
        "type": "text"
    }

    # Compound command parser for "unlock phone and/then open app"
    if "unlock" in cmd_lower and any(conn in cmd_lower for conn in [" and ", " then ", " and then "]):
        parts = []
        for conn in [" and then ", " then ", " and "]:
            if conn in cmd_lower:
                parts = cmd_lower.split(conn, 1)
                break
        
        if len(parts) == 2:
            part1 = parts[0].strip()
            part2 = parts[1].strip()
            
            if "unlock" in part1 and ("open" in part2 or "launch" in part2 or "show" in part2):
                # Standard phone operations (Requires ADB path)
                adb_path = os.path.join(os.path.dirname(__file__), "platform-tools", "adb.exe")
                has_device = False
                if os.path.exists(adb_path):
                    try:
                        res = subprocess.run([adb_path, "devices"], capture_output=True, text=True, timeout=5)
                        lines = res.stdout.strip().split("\n")
                        devices = [line.split()[0] for line in lines[1:] if line.strip() and "device" in line and not "authorized" in line]
                        if devices:
                            has_device = True
                    except:
                        pass
                
                if has_device:
                    try:
                        # 1. Unlock phone
                        subprocess.run([adb_path, "shell", "input", "keyevent", "224"], capture_output=True, timeout=5)
                        subprocess.run([adb_path, "shell", "input", "keyevent", "82"], capture_output=True, timeout=5)
                        subprocess.run([adb_path, "shell", "input", "swipe", "500", "1500", "500", "500", "200"], capture_output=True, timeout=5)
                        
                        # Wait a moment for unlock to register
                        time.sleep(1.5)
                        
                        # 2. Launch App
                        temp_cmd = re.sub(r'\b(on|in|my|phone|mobile|app)\b', '', part2, flags=re.IGNORECASE)
                        temp_cmd = re.sub(r'\s+', ' ', temp_cmd).strip()
                        app_name = temp_cmd.replace("open app", "").replace("launch app", "").replace("open", "").replace("launch", "").strip()
                        
                        app_packages = {
                            "youtube": "com.google.android.youtube",
                            "chrome": "com.android.chrome",
                            "settings": "com.android.settings",
                            "camera": "com.android.camera",
                            "whatsapp": "com.whatsapp",
                            "maps": "com.google.android.apps.maps",
                            "facebook": "com.facebook.katana",
                            "instagram": "com.instagram.android",
                            "google photos": "com.google.android.apps.photos",
                            "photos": "com.google.android.apps.photos",
                            "gallery": "com.google.android.apps.photos"
                        }
                        package = app_packages.get(app_name)
                        if not package:
                            package = f"com.android.{app_name}"
                            
                        res_launch = subprocess.run([adb_path, "shell", "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1"], capture_output=True, text=True, timeout=5)
                        
                        response["action_taken"] = "phone_unlock_and_open_app"
                        if "monkey aborted" in res_launch.stdout.lower() or "error" in res_launch.stderr.lower():
                            response["reply"] = f"Sent unlock signals to your phone, Shiva, but was unable to locate package '{package}' launcher on the device."
                        else:
                            response["reply"] = f"Sent unlock signals to your phone, Shiva. Requesting launch of {app_name.capitalize()} on your phone."
                        return jsonify(response)
                    except Exception as e:
                        response["status"] = "error"
                        response["reply"] = f"Failed compound phone action, Shiva. {str(e)}"
                        return jsonify(response)
                else:
                    # Fallback to web for photos if "photos" is in part2
                    if "photos" in part2:
                        try:
                            open_in_browser("https://photos.google.com")
                            response["action_taken"] = "open_photos_web"
                            response["reply"] = "No mobile device connected. Opening Google Photos on the web for you, Shiva."
                            return jsonify(response)
                        except Exception as e:
                            pass
                            
                    response["status"] = "error"
                    response["reply"] = "No connected mobile devices detected, Shiva. Please connect via USB or configure Wi-Fi debugging."
                    return jsonify(response)

    # Compound command parser for "open [app] and/then type [text]"
    if ("open" in cmd_lower or "launch" in cmd_lower) and any(kw in cmd_lower for kw in ["type", "write", "enter"]) and any(conn in cmd_lower for conn in [" and ", " then ", " and then "]):
        parts = []
        for conn in [" and then ", " then ", " and "]:
            if conn in cmd_lower:
                parts = cmd_lower.split(conn, 1)
                break
        
        if len(parts) == 2:
            part1 = parts[0].strip()
            part2 = parts[1].strip()
            
            if (part1.startswith("open ") or part1.startswith("launch ")) and any(part2.startswith(kw) for kw in ["type ", "write ", "enter "]):
                app_name = part1.replace("open ", "").replace("launch ", "").strip()
                
                # Extract text to type from part2 (preserving casing from cmd_clean_raw)
                raw_parts = []
                for conn in [" and then ", " then ", " and "]:
                    match = re.search(re.escape(conn), cmd_clean_raw, re.IGNORECASE)
                    if match:
                        raw_parts = [cmd_clean_raw[:match.start()].strip(), cmd_clean_raw[match.end():].strip()]
                        break
                
                if len(raw_parts) == 2:
                    raw_part2 = raw_parts[1].strip()
                    if raw_part2.lower().startswith("type "):
                        text_to_type = raw_part2[5:].strip()
                    elif raw_part2.lower().startswith("write "):
                        text_to_type = raw_part2[6:].strip()
                    elif raw_part2.lower().startswith("enter "):
                        text_to_type = raw_part2[6:].strip()
                    else:
                        text_to_type = raw_part2
                else:
                    text_to_type = part2.replace("type ", "").replace("write ", "").replace("enter ", "").strip()

                # Map app_name to executable target
                app_map = {
                    "notepad": "notepad.exe",
                    "note pad": "notepad.exe",
                    "calculator": "calc.exe",
                    "calc": "calc.exe",
                    "paint": "mspaint.exe",
                    "ms paint": "mspaint.exe",
                    "cmd": "cmd.exe",
                    "command prompt": "cmd.exe",
                    "explorer": "explorer.exe",
                    "file explorer": "explorer.exe",
                    "file manager": "explorer.exe",
                    "files": "explorer.exe",
                    "chrome": "chrome",
                    "google chrome": "chrome",
                    "edge": "msedge",
                    "microsoft edge": "msedge",
                    "word": "winword",
                    "ms word": "winword",
                    "microsoft word": "winword",
                    "excel": "excel",
                    "ms excel": "excel",
                    "microsoft excel": "excel",
                    "powerpoint": "powerpnt",
                    "power point": "powerpnt",
                    "ms powerpoint": "powerpnt",
                    "microsoft powerpoint": "powerpnt"
                }
                
                target = app_map.get(app_name, app_name)
                
                # Launch the app
                resolved_path = resolve_windows_app_path(target)
                launched = False
                
                try:
                    exe_to_run = resolved_path if resolved_path else target
                    subprocess.Popen([exe_to_run])
                    launched = True
                except Exception as e:
                    try:
                        subprocess.Popen(f'start "" "{target}"', shell=True)
                        launched = True
                    except:
                        pass
                
                if launched:
                    # Wait 1.2 seconds for the application window to open and gain active focus
                    time.sleep(1.2)
                    
                    # Perform the typing sequence
                    try:
                        pyautogui.write(text_to_type, interval=0.02)
                        if part2.startswith("enter "):
                            pyautogui.press('enter')
                        
                        response["action_taken"] = "open_and_type"
                        response["reply"] = f"Opened {app_name.capitalize()} and typed the requested sequence, Shiva."
                        return jsonify(response)
                    except Exception as e:
                        response["status"] = "error"
                        response["reply"] = f"Opened {app_name.capitalize()} but failed to type: {str(e)}"
                        return jsonify(response)

    # A. Timer & Reminder Scheduler
    if "timer" in cmd_lower or "remind me" in cmd_lower:
        duration = 0
        unit = "seconds"
        val = 0
        match = re.search(r'(\d+)\s*(second|sec|minute|min|hour|hr)', cmd_lower)
        if match:
            val = int(match.group(1))
            unit = match.group(2)
            if "min" in unit:
                duration = val * 60
            elif "hour" in unit or "hr" in unit:
                duration = val * 3600
            else:
                duration = val
        if duration > 0:
            run_time = time.time() + duration
            reminder_text = "Shiva, your timer is complete."
            remind_match = re.search(r'remind me to\s+(.*)', cmd_lower)
            if remind_match:
                reminder_text = f"Shiva, this is your reminder to {remind_match.group(1)}."

            # Capture variable inside closure
            target_text = reminder_text
            scheduler_jobs.append({
                "time": run_time,
                "action": lambda: trigger_reminder(target_text),
                "description": command_text
            })
            time_label = f"{val} {unit}"
            response["action_taken"] = "set_timer"
            response["reply"] = f"Understood, Shiva. I have set a background timer for {time_label}."
            return jsonify(response)

    # B. Desktop Clarification Prompt Dialog
    elif "ask me a question" in cmd_lower or "prompt me" in cmd_lower or cmd_lower == "ask me something":
        try:
            user_reply = safe_prompt(
                text="Please clarify your instruction or enter custom data, Shiva:",
                title="JARVIS Core Question"
            )
            response["action_taken"] = "desktop_prompt"
            if user_reply:
                response["reply"] = f"Thank you, Shiva. I have registered your response: '{user_reply}'."
            else:
                response["reply"] = "Communication protocol cancelled by user."
            return jsonify(response)
        except Exception as e:
            response["status"] = "error"
            response["reply"] = f"Failed to summon desktop dialog: {e}"
            return jsonify(response)

    # B.2 Sync Contacts Protocol
    elif any(x in cmd_lower for x in ["sync contact", "sync phone contact", "update contact", "import contact"]):
        success, msg_reply = sync_contacts_from_phone()
        response["action_taken"] = "sync_contacts"
        response["reply"] = msg_reply
        return jsonify(response)

    # C. Contacts Directory List
    elif (
        not cmd_lower.startswith(("send ", "message ", "text "))
        and (
            cmd_lower in ["contacts", "contact list", "contacts list", "my contacts", "saved contacts"]
            or re.search(r'\b(list|show|view|display|all|saved)\s+contacts?\b', cmd_lower)
            or re.search(r'\bmy\s+contacts\b', cmd_lower)
            or "who is saved" in cmd_lower
            or "saved names" in cmd_lower
            or ("whatsapp" in cmd_lower and any(re.search(r'\b' + re.escape(x) + r'\b', cmd_lower) for x in ["who", "what", "list", "show"]))
        )
    ):
        contacts = load_contacts_safely()
        if contacts:
            # Filter out entries with invalid placeholder keys
            valid_keys = [k for k in contacts.keys() if k.lower() != "in my phone and"]
            contact_names = ", ".join(valid_keys)
            response["action_taken"] = "list_contacts"
            response["reply"] = f"You have the following contacts saved in my directory, Shiva: {contact_names}."
        else:
            response["action_taken"] = "list_contacts"
            response["reply"] = "You do not have any contacts saved in my directory yet, Shiva. You can sync them from your phone by saying 'sync contacts'."
        return jsonify(response)

    # D. WhatsApp & Text Message Protocol
    elif "whatsapp" in cmd_lower or cmd_lower.startswith("send message") or cmd_lower.startswith("send text") or cmd_lower.startswith("message ") or cmd_lower.startswith("text "):
        # Check if it is a simple launch request
        simple_open_words = [
            "open whatsapp", "launch whatsapp", "start whatsapp", "go to whatsapp", "show whatsapp", "whatsapp",
            "open whatsapp app", "launch whatsapp app", "start whatsapp app", "go to whatsapp app", "show whatsapp app", "whatsapp app"
        ]
        is_launch_request = False

        wa_data = parse_whatsapp_robust(command_text)
        contact = wa_data.get("contact") if wa_data else None
        msg = wa_data.get("msg") if wa_data else None
        is_call = wa_data.get("is_call", False) if wa_data else False

        if cmd_lower in simple_open_words:
            is_launch_request = True
        elif any(x in cmd_lower for x in ["open whatsapp", "launch whatsapp", "start whatsapp", "go to whatsapp", "show whatsapp", "open whatsapp app", "launch whatsapp app"]):
            if not contact and not msg:
                is_launch_request = True

        if is_launch_request:
            if "web" in cmd_lower or "browser" in cmd_lower:
                open_in_browser("https://web.whatsapp.com")
                response["action_taken"] = "open_whatsapp_web"
                response["open_url"] = "https://web.whatsapp.com"
                response["reply"] = "Opening WhatsApp Web for you, Shiva."
            else:
                is_app_installed = False
                try:
                    import winreg
                    key = winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "whatsapp")
                    winreg.CloseKey(key)
                    is_app_installed = True
                except Exception:
                    pass

                if is_app_installed:
                    try:
                        open_in_browser("whatsapp:")
                        response["action_taken"] = "open_whatsapp_app"
                        response["reply"] = "Opening WhatsApp Desktop app on your laptop, Shiva."
                    except Exception as e:
                        open_in_browser("https://web.whatsapp.com")
                        response["action_taken"] = "open_whatsapp_web"
                        response["open_url"] = "https://web.whatsapp.com"
                        response["reply"] = "Failed to launch WhatsApp Desktop, opening WhatsApp Web instead, Shiva."
                else:
                    open_in_browser("https://web.whatsapp.com")
                    response["action_taken"] = "open_whatsapp_web"
                    response["open_url"] = "https://web.whatsapp.com"
                    response["reply"] = "WhatsApp Desktop app is not installed. Opening WhatsApp Web instead, Shiva."
            return jsonify(response)

        # If contact is not specified, prompt the user
        if not contact:
            contact = safe_prompt(
                text="Which contact would you like to message, Shiva?",
                title="JARVIS WhatsApp Protocol"
            )
            if contact:
                contact = contact.strip()

        if not contact:
            response["reply"] = "Action aborted. I need a valid contact name to message, Shiva."
            return jsonify(response)

        # Check if contact is a phone number directly
        is_phone = re.match(r'^\+?[0-9\s\-]{8,18}$', contact)

        contacts = load_contacts_safely()
        # Sort contacts by length descending so longer names match first
        phone = None
        matched_name = contact.capitalize()

        if is_phone:
            phone = contact.replace(" ", "").replace("-", "")
            matched_name = phone
        else:
            # First search for exact match
            for c_name, c_phone in contacts.items():
                if c_name.lower() == contact.lower():
                    phone = c_phone
                    matched_name = c_name
                    break

            # If no exact match, search for word-boundary-aware fuzzy match
            if not phone:
                matches = []
                for c_name, c_phone in contacts.items():
                    c_lower = c_name.lower()
                    contact_lower = contact.lower()
                    # Priority 0: contact is a prefix of saved name (e.g. "ganesh" -> "Ganesh Niat")
                    if c_lower.startswith(contact_lower + " ") or c_lower.startswith(contact_lower):
                        matches.append((c_name, c_phone, 0))
                    # Priority 1: contact appears as a whole word inside the saved name
                    elif re.search(r'\b' + re.escape(contact_lower) + r'\b', c_lower):
                        matches.append((c_name, c_phone, 1))
                    # Priority 2: contact is a substring (weakest, most likely to be wrong)
                    elif contact_lower in c_lower:
                        matches.append((c_name, c_phone, 2))
                if matches:
                    # Sort by priority first, then by length closeness
                    matches.sort(key=lambda x: (x[2], abs(len(x[0]) - len(contact))))
                    matched_name, phone = matches[0][0], matches[0][1]

            if not phone:
                phone = safe_prompt(
                    text=f"I don't have a contact saved for '{contact.capitalize()}'.\nPlease enter their phone number (including country code, e.g. +919999999999):",
                    title="JARVIS Contact Directory"
                )
                if phone:
                    phone = phone.strip().replace(" ", "").replace("-", "")
                    contacts = load_contacts_safely()
                    contacts[contact.capitalize()] = phone
                    save_contacts_safely(contacts)
                    matched_name = contact.capitalize()
                else:
                    response["reply"] = f"Action aborted. I need a valid phone number to message {contact.capitalize()}, Shiva."
                    return jsonify(response)

        # If msg is None/empty, prompt the user for it
        if not msg and not is_call:
            msg = safe_prompt(
                text=f"What message would you like to send to {matched_name}?, Shiva:",
                title="JARVIS WhatsApp Protocol"
            )
            if msg:
                msg = msg.strip()

        if not msg and not is_call:
            response["reply"] = f"Action aborted. I need a valid message to send to {matched_name}, Shiva."
            return jsonify(response)

        # check if ADB phone is connected
        adb_path = os.path.join(os.path.dirname(__file__), "platform-tools", "adb.exe")
        has_device = False
        if os.path.exists(adb_path):
            try:
                res = subprocess.run([adb_path, "devices"], capture_output=True, text=True, timeout=5)
                lines = res.stdout.strip().split("\n")
                devices = [line.split()[0] for line in lines[1:] if line.strip() and "device" in line and not "authorized" in line]
                if devices:
                    has_device = True
            except:
                pass

        if has_device:
            try:
                # Ensure phone is awake and unlocked
                ensure_phone_unlocked(adb_path)
                
                if is_call:
                    uri = f"https://api.whatsapp.com/send?phone={phone}"
                    subprocess.run([adb_path, "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", uri], capture_output=True, timeout=5)
                    response["action_taken"] = "open_whatsapp_call"
                    response["reply"] = f"Initiating WhatsApp call to {matched_name}, Shiva."
                    
                    def auto_whatsapp_call():
                        time.sleep(4)
                        try:
                            # Dump UI to find Voice call button
                            subprocess.run([adb_path, "shell", "uiautomator", "dump"], capture_output=True, timeout=10)
                            res = subprocess.run([adb_path, "shell", "cat", "/sdcard/window_dump.xml"], capture_output=True, text=True, timeout=5)
                            xml = res.stdout
                            import re
                            # Match content-desc="Voice call" or resource-id="com.whatsapp:id/voice_call_btn"
                            match = re.search(r'(?:content-desc="Voice call"|resource-id="com\.whatsapp:id/voice_call_btn").*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml, re.IGNORECASE)
                            if match:
                                x1, y1, x2, y2 = map(int, match.groups())
                                cx = (x1 + x2) // 2
                                cy = (y1 + y2) // 2
                                subprocess.run([adb_path, "shell", "input", "tap", str(cx), str(cy)])
                                
                                # Check for confirmation dialog (Call [Name]?)
                                time.sleep(2)
                                subprocess.run([adb_path, "shell", "uiautomator", "dump"], capture_output=True, timeout=10)
                                res2 = subprocess.run([adb_path, "shell", "cat", "/sdcard/window_dump.xml"], capture_output=True, text=True, timeout=5)
                                match2 = re.search(r'text="CALL".*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', res2.stdout, re.IGNORECASE)
                                if match2:
                                    x1, y1, x2, y2 = map(int, match2.groups())
                                    cx = (x1 + x2) // 2
                                    cy = (y1 + y2) // 2
                                    subprocess.run([adb_path, "shell", "input", "tap", str(cx), str(cy)])
                            else:
                                print("[JARVIS ADB] Voice call button not found in UI dump.")
                        except Exception as e:
                            print(f"[JARVIS ADB] WhatsApp auto-call failed: {e}")
                            
                    threading.Thread(target=auto_whatsapp_call, daemon=True).start()
                    return jsonify(response)
                else:
                    # Send message directly using ADB
                    # Open WhatsApp to chat screen via URI
                    uri = f"https://api.whatsapp.com/send?phone={phone}&text={urllib.parse.quote(msg)}"
                    subprocess.run([adb_path, "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", uri], capture_output=True, timeout=5)
                    
                    # Wait for WhatsApp to load, then press enter key twice to send
                    def adb_auto_send():
                        time.sleep(3)
                        # Simulate pressing "Enter" on phone layout
                        subprocess.run([adb_path, "shell", "input", "keyevent", "22"], capture_output=True) # Right
                        subprocess.run([adb_path, "shell", "input", "keyevent", "22"], capture_output=True) # Right
                        subprocess.run([adb_path, "shell", "input", "keyevent", "66"], capture_output=True) # Enter
                    threading.Thread(target=adb_auto_send, daemon=True).start()

                    response["action_taken"] = "send_whatsapp_adb"
                    response["reply"] = f"Transmission packet sent to your connected device. Direct message dispatching to {matched_name}, Shiva."
                    return jsonify(response)
            except Exception as e:
                print(f"[JARVIS ADB] Failed to auto-transmit: {e}")

        # Fallback if no ADB device connected
        use_web = "web" in cmd_lower or "browser" in cmd_lower

        is_app_installed = False
        if not use_web:
            try:
                import winreg
                key = winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "whatsapp")
                winreg.CloseKey(key)
                is_app_installed = True
            except Exception:
                pass

        import urllib.parse
        if not use_web and is_app_installed:
            # Send message via WhatsApp Desktop App
            if is_call:
                wa_url = f"whatsapp://send?phone={phone}"
                open_in_browser(wa_url)
                response["action_taken"] = "open_whatsapp_app_call"
                response["reply"] = f"Opening WhatsApp Desktop app to chat with {matched_name}. Please manually tap the call button, Shiva."
            else:
                wa_url = f"whatsapp://send?phone={phone}&text={urllib.parse.quote(msg)}"
                open_in_browser(wa_url)
                response["action_taken"] = "send_whatsapp_app"
                response["reply"] = f"Opening WhatsApp Desktop app to message {matched_name}. I will queue and auto-transmit the message, Shiva."
    
                def auto_send_app():
                    time.sleep(8)
                    try:
                        pyautogui.press('enter')
                    except Exception as e:
                        print(f"[JARVIS] WhatsApp App auto-transmit failed: {e}")
                threading.Thread(target=auto_send_app, daemon=True).start()
        else:
            # Fallback to WhatsApp Web
            if is_call:
                wa_url = f"https://web.whatsapp.com/send?phone={phone}"
                open_in_browser(wa_url)
                response["action_taken"] = "open_whatsapp_web_call"
                response["open_url"] = wa_url
                response["reply"] = f"Opening WhatsApp Web to chat with {matched_name}. Please manually click the call button, Shiva."
            else:
                wa_url = f"https://web.whatsapp.com/send?phone={phone}&text={urllib.parse.quote(msg)}"
                open_in_browser(wa_url)
                response["action_taken"] = "send_whatsapp_web"
                response["open_url"] = wa_url
                response["reply"] = f"Opening WhatsApp Web to message {matched_name}. I will queue and auto-transmit the message, Shiva."
    
                def auto_send_web():
                    time.sleep(15)
                    try:
                        pyautogui.press('enter')
                    except Exception as e:
                        print(f"[JARVIS] WhatsApp Web auto-transmit failed: {e}")
                threading.Thread(target=auto_send_web, daemon=True).start()
        return jsonify(response)

    # 0. Cancel Command
    elif cmd_lower == "cancel" or "stop playback" in cmd_lower or "cancel all" in cmd_lower:
        response["action_taken"] = "cancel"
        response["reply"] = "All active protocols cancelled, Shiva."
        return jsonify(response)

    # 0.5 Phone Control Core Protocol
    elif (
        (
            re.search(r'\b(phone|mobile)\b', cmd_lower)
            and not cmd_lower.startswith(("what ", "why ", "how ", "who ", "when ", "where ", "define ", "explain ", "tell me "))
        )
        or re.search(r'^(?:make\s+(?:a\s+)?call|please\s+call|please\s+dial|call|dial)\b', cmd_lower)
        or (
            re.search(r'\bphotos\b', cmd_lower)
            and any(re.search(r'\b' + w + r'\b', cmd_lower) for w in ["open", "show", "launch", "my", "phone", "google"])
        )
    ):
        # Check if this is a wireless connection request
        if "wireless" in cmd_lower or "wifi" in cmd_lower or "wi-fi" in cmd_lower:
            ip_match = re.search(r'(\d+\.\d+\.\d+\.\d+)', cmd_lower)
            if ip_match:
                ip_addr = ip_match.group(1)
                res = connect_wireless_ip(ip_addr)
            else:
                res = connect_wireless_phone()
            
            response["action_taken"] = "phone_wifi_connect"
            response["reply"] = res["reply"]
            if res.get("status") == "error":
                response["status"] = "error"
            return jsonify(response)
            
        # Standard phone operations (Requires ADB path)
        adb_path = os.path.join(os.path.dirname(__file__), "platform-tools", "adb.exe")
        if not os.path.exists(adb_path):
            response["status"] = "error"
            response["reply"] = "ADB executable not found. Wireless/Phone features are offline, Shiva."
            return jsonify(response)
            
        # Check if device is connected
        has_device = False
        try:
            res = subprocess.run([adb_path, "devices"], capture_output=True, text=True, timeout=5)
            lines = res.stdout.strip().split("\n")
            devices = [line.split()[0] for line in lines[1:] if line.strip() and "device" in line and not "authorized" in line]
            if devices:
                has_device = True
        except:
            pass
            
        if not has_device:
            if not ("phone" in cmd_lower or "mobile" in cmd_lower):
                if "photos" in cmd_lower:
                    open_in_browser("https://photos.google.com")
                    response["action_taken"] = "open_photos_web"
                    response["reply"] = "No mobile device connected. Opening Google Photos on the web for you, Shiva."
                    return jsonify(response)
            response["status"] = "error"
            response["reply"] = "No connected mobile devices detected, Shiva. Please connect via USB or configure Wi-Fi debugging."
            return jsonify(response)
            
        # A. Phone Diagnostics / Status
        if "status" in cmd_lower or "battery" in cmd_lower or "diagnostics" in cmd_lower or "info" in cmd_lower:
            try:
                bat_res = subprocess.run([adb_path, "shell", "dumpsys", "battery"], capture_output=True, text=True, timeout=5)
                bat_level = "unknown"
                bat_temp = "unknown"
                for line in bat_res.stdout.split("\n"):
                    if "level:" in line:
                        bat_level = line.split(":")[1].strip() + "%"
                    if "temperature:" in line:
                        try:
                            bat_temp = str(float(line.split(":")[1].strip()) / 10) + "°C"
                        except:
                            pass
                
                model_res = subprocess.run([adb_path, "shell", "getprop", "ro.product.model"], capture_output=True, text=True, timeout=5)
                model = model_res.stdout.strip() or "Android Device"
                
                response["action_taken"] = "phone_status"
                response["reply"] = f"Device link verified. Model: {model}. Battery charge is at {bat_level} with a core temperature of {bat_temp}, Shiva."
                return jsonify(response)
            except Exception as e:
                response["status"] = "error"
                response["reply"] = f"Failed to retrieve device diagnostics, Shiva. Error: {str(e)}"
                return jsonify(response)
                
        # B. Phone Screen Capture (Phone Screenshot)
        elif ("screenshot" in cmd_lower or "capture" in cmd_lower or ("screen" in cmd_lower and not any(w in cmd_lower for w in ["lock", "unlock", "wake"]))):
            try:
                phone_img = os.path.join(SCREENSHOT_DIR, "phone_screen.png")
                if os.path.exists(phone_img):
                    try:
                        os.remove(phone_img)
                    except:
                        pass
                
                subprocess.run([adb_path, "shell", "screencap", "-p", "/sdcard/phone_screen.png"], capture_output=True, timeout=8)
                subprocess.run([adb_path, "pull", "/sdcard/phone_screen.png", phone_img], capture_output=True, timeout=8)
                
                timestamp = int(time.time())
                filename = f"phone_screen_{timestamp}.png"
                dest_path = os.path.join(SCREENSHOT_DIR, filename)
                os.rename(phone_img, dest_path)
                
                for f in os.listdir(SCREENSHOT_DIR):
                    if f.startswith("phone_screen_") and f != filename:
                        try:
                            os.remove(os.path.join(SCREENSHOT_DIR, f))
                        except:
                            pass
                
                response["action_taken"] = "phone_screenshot"
                response["type"] = "image"
                response["image_url"] = f"/static/screenshots/{filename}"
                response["reply"] = "Mobile display frame captured, Shiva. Rendering phone feed onto your dashboard."
                return jsonify(response)
            except Exception as e:
                response["status"] = "error"
                response["reply"] = f"Failed to acquire device frame, Shiva. Error: {str(e)}"
                return jsonify(response)

        # C. Phone Call Dialer Protocol
        elif "call" in cmd_lower or "dial" in cmd_lower:
            # Extract target name from the CLEANED command (cmd_lower already has "jarvis" etc. stripped)
            target = cmd_lower
            # Use regex to strip only the FIRST matching call prefix, not all occurrences
            call_prefixes = [
                r'^make\s+a\s+call\s+to\s+',
                r'^make\s+call\s+to\s+',
                r'^please\s+call\s+to\s+',
                r'^please\s+call\s+',
                r'^please\s+dial\s+',
                r'^call\s+to\s+',
                r'^dial\s+to\s+',
                r'^call\s+',
                r'^dial\s+',
            ]
            for pat in call_prefixes:
                m = re.match(pat, target)
                if m:
                    target = target[m.end():].strip()
                    break
            
            phone_num = target
            contacts = load_contacts_safely()
            
            # First search for exact match (case-insensitive)
            matched = False
            for name, num in contacts.items():
                if name.lower() == target.lower():
                    phone_num = num
                    target = name
                    matched = True
                    break
                    
            # If no exact match, search for word-boundary-aware fuzzy match
            if not matched:
                matches = []
                for name, num in contacts.items():
                    name_lower = name.lower()
                    target_lower = target.lower()
                    # Check if target matches the START of the contact name (word-boundary)
                    if name_lower.startswith(target_lower + " ") or name_lower.startswith(target_lower):
                        # target is a prefix of the contact name (e.g. "ganesh" -> "Ganesh Niat")
                        matches.append((name, num, 0))  # priority 0 = best
                    elif re.search(r'\b' + re.escape(target_lower) + r'\b', name_lower):
                        # target appears as a whole word inside contact name
                        matches.append((name, num, 1))  # priority 1
                    elif target_lower in name_lower:
                        # target is a substring (weakest match)
                        matches.append((name, num, 2))  # priority 2
                if matches:
                    # Sort by: priority first, then length difference (prefer closest length)
                    matches.sort(key=lambda x: (x[2], abs(len(x[0]) - len(target))))
                    target, phone_num = matches[0][0], matches[0][1]
                    matched = True

            phone_num_clean = re.sub(r'[^0-9\+]', '', phone_num)
            if not phone_num_clean:
                response["status"] = "error"
                response["reply"] = f"Could not extract a valid number to dial for '{target}', Shiva."
                return jsonify(response)
                
            try:
                # Ensure phone is awake and unlocked
                ensure_phone_unlocked(adb_path)
                
                # Start phone dialer with tel URI
                subprocess.run([adb_path, "shell", "am", "start", "-a", "android.intent.action.DIAL", "-d", f"tel:{phone_num_clean}"], capture_output=True, timeout=5)
                
                def trigger_call():
                    time.sleep(2.0)
                    # Simulate pressing Call/Enter (keycode 5)
                    subprocess.run([adb_path, "shell", "input", "keyevent", "5"], capture_output=True)
                threading.Thread(target=trigger_call, daemon=True).start()
                
                response["action_taken"] = "phone_call"
                response["reply"] = f"Initializing voice channel to {target} on your mobile device, Shiva."
                return jsonify(response)
            except Exception as e:
                response["status"] = "error"
                response["reply"] = f"Call protocol failed, Shiva. {str(e)}"
                return jsonify(response)
                
        # D. Open Phone App
        elif "open app" in cmd_lower or "launch app" in cmd_lower or "open " in cmd_lower:
            temp_cmd = re.sub(r'\b(on|in|my|phone|mobile|app)\b', '', cmd_lower, flags=re.IGNORECASE)
            temp_cmd = re.sub(r'\s+', ' ', temp_cmd).strip()
            app_name = temp_cmd.replace("open app", "").replace("launch app", "").replace("open", "").replace("launch", "").strip()
            
            app_packages = {
                "youtube": "com.google.android.youtube",
                "chrome": "com.android.chrome",
                "settings": "com.android.settings",
                "camera": "com.android.camera",
                "whatsapp": "com.whatsapp",
                "maps": "com.google.android.apps.maps",
                "facebook": "com.facebook.katana",
                "instagram": "com.instagram.android",
                "google photos": "com.google.android.apps.photos",
                "photos": "com.google.android.apps.photos",
                "gallery": "com.google.android.apps.photos"
            }
            package = app_packages.get(app_name)
            if not package:
                package = f"com.android.{app_name}"
                
            try:
                res = subprocess.run([adb_path, "shell", "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1"], capture_output=True, text=True, timeout=5)
                if "monkey aborted" in res.stdout.lower() or "error" in res.stderr.lower():
                    response["status"] = "error"
                    response["reply"] = f"Unable to locate package '{package}' launcher on your device, Shiva."
                else:
                    response["action_taken"] = "phone_open_app"
                    response["reply"] = f"Requesting launch of {app_name.capitalize()} on your phone, Shiva."
                return jsonify(response)
            except Exception as e:
                response["status"] = "error"
                response["reply"] = f"Failed to launch app on phone, Shiva. {str(e)}"
                return jsonify(response)

        # E. Lock/Unlock
        elif "lock" in cmd_lower or "unlock" in cmd_lower or "screen" in cmd_lower or "wake" in cmd_lower:
            try:
                if "unlock" in cmd_lower or "wake" in cmd_lower:
                    # Wake up screen (does not turn off if already on)
                    subprocess.run([adb_path, "shell", "input", "keyevent", "224"], capture_output=True, timeout=5)
                    # Dismiss keyguard / lockscreen
                    subprocess.run([adb_path, "shell", "input", "keyevent", "82"], capture_output=True, timeout=5)
                    # Swipe up as backup to dismiss swipe lockscreen
                    subprocess.run([adb_path, "shell", "input", "swipe", "500", "1500", "500", "500", "200"], capture_output=True, timeout=5)
                    response["action_taken"] = "phone_unlock"
                    response["reply"] = "Sent unlock signals to your phone, Shiva."
                elif "lock" in cmd_lower:
                    # Put screen to sleep (does not turn on if already off)
                    subprocess.run([adb_path, "shell", "input", "keyevent", "223"], capture_output=True, timeout=5)
                    response["action_taken"] = "phone_lock"
                    response["reply"] = "Locking your phone screen, Shiva."
                else:
                    # Toggle screen power (keyevent 26)
                    subprocess.run([adb_path, "shell", "input", "keyevent", "26"], capture_output=True, timeout=5)
                    response["action_taken"] = "phone_power"
                    response["reply"] = "Triggered phone screen state toggle, Shiva."
                return jsonify(response)
            except Exception as e:
                response["status"] = "error"
                response["reply"] = f"Failed to perform phone power operation, Shiva. {str(e)}"
                return jsonify(response)
                
        # F. Phone Brightness
        elif "brightness" in cmd_lower:
            val_match = re.search(r'(\d+)\s*%', cmd_lower)
            val = 128
            if val_match:
                val = int(int(val_match.group(1)) * 2.55)
            try:
                subprocess.run([adb_path, "shell", "settings", "put", "system", "screen_brightness", str(val)], capture_output=True, timeout=5)
                response["action_taken"] = "phone_brightness"
                response["reply"] = f"Adjusted mobile screen brightness parameter to {int(val/2.55)}%, Shiva."
                return jsonify(response)
            except Exception as e:
                response["status"] = "error"
                response["reply"] = f"Could not adjust phone brightness. {str(e)}"
                return jsonify(response)

    # 1. Screenshot Command
    elif "screenshot" in cmd_lower or "capture screen" in cmd_lower:
        try:
            # Let's wait a split second so the browser/HUD is captured cleanly or not
            time.sleep(0.5)
            # Create a unique filename based on timestamp to avoid browser caching
            timestamp = int(time.time())
            filename = f"screenshot_{timestamp}.png"
            path = os.path.join(SCREENSHOT_DIR, filename)

            # Clear old screenshots to prevent filling space
            for f in os.listdir(SCREENSHOT_DIR):
                if f.startswith("screenshot_") and f.endswith(".png"):
                    try:
                        os.remove(os.path.join(SCREENSHOT_DIR, f))
                    except:
                        pass

            pyautogui.screenshot(path)
            response["action_taken"] = "screenshot"
            response["type"] = "image"
            response["image_url"] = f"/static/screenshots/{filename}"
            response["reply"] = "Screen captured and logged, Shiva. Displaying current frame on your HUD."
            return jsonify(response)
        except Exception as e:
            response["status"] = "error"
            response["reply"] = f"Failed to capture screen, Shiva. Error: {str(e)}"
            return jsonify(response)

    # 2. Close App Protocol
    elif cmd_lower.startswith("close "):
        app_name = cmd_lower.replace("close ", "").strip()
        exe_map = {
            "notepad": "notepad.exe",
            "note pad": "notepad.exe",
            "calculator": "CalculatorApp.exe",
            "calc": "CalculatorApp.exe",
            "paint": "mspaint.exe",
            "ms paint": "mspaint.exe",
            "browser": "chrome.exe",
            "chrome": "chrome.exe",
            "google chrome": "chrome.exe",
            "edge": "msedge.exe",
            "microsoft edge": "msedge.exe",
            "cmd": "cmd.exe",
            "command prompt": "cmd.exe",
            "explorer": "explorer.exe",
            "file explorer": "explorer.exe",
            "file manager": "explorer.exe",
            "word": "winword.exe",
            "ms word": "winword.exe",
            "microsoft word": "winword.exe",
            "excel": "excel.exe",
            "ms excel": "excel.exe",
            "microsoft excel": "excel.exe",
            "powerpoint": "powerpnt.exe",
            "power point": "powerpnt.exe",
            "ms powerpoint": "powerpnt.exe",
            "microsoft powerpoint": "powerpnt.exe",
            "spotify": "Spotify.exe",
            "discord": "Discord.exe",
            "whatsapp": "WhatsApp.exe"
        }
        target_exe = exe_map.get(app_name)
        if not target_exe:
            target_exe = app_name + ".exe"
        try:
            subprocess.run(f"taskkill /f /im {target_exe}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if app_name in ["calculator", "calc"]:
                subprocess.run(f"taskkill /f /im Calculator.exe", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            response["action_taken"] = "close_app"
            response["reply"] = f"Closing {app_name.capitalize()} immediately, Shiva."
            return jsonify(response)
        except Exception as e:
            response["status"] = "error"
            response["reply"] = f"Unable to close {app_name}, Shiva. {str(e)}"
            return jsonify(response)

    # 3. Type Text Protocol (supports type, write, enter)
    elif cmd_lower.startswith("type ") or cmd_lower.startswith("write ") or cmd_lower.startswith("enter "):
        text_to_type = ""
        if cmd_lower.startswith("type "):
            text_to_type = cmd_clean_raw[5:].strip()
        elif cmd_lower.startswith("write "):
            text_to_type = cmd_clean_raw[6:].strip()
        elif cmd_lower.startswith("enter "):
            text_to_type = cmd_clean_raw[6:].strip()
        try:
            pyautogui.write(text_to_type, interval=0.02)
            if cmd_lower.startswith("enter "):
                pyautogui.press('enter')
            response["action_taken"] = "type_text"
            response["reply"] = f"Typed sequence: {text_to_type}, Shiva."
            return jsonify(response)
        except Exception as e:
            response["status"] = "error"
            response["reply"] = f"Could not perform typing sequence. {str(e)}"
            return jsonify(response)

    # 3.5 Mouse Click Protocols (supports left click, right click, double click)
    elif re.search(r'\b(left|right|double)?\s*click\b', cmd_lower) and not cmd_lower.startswith(("what ", "why ", "how ", "who ", "when ", "where ", "define ", "explain ")):
        try:
            if "right" in cmd_lower:
                pyautogui.rightClick()
                response["action_taken"] = "mouse_right_click"
                response["reply"] = "Right click performed, Shiva."
            elif "double" in cmd_lower:
                pyautogui.doubleClick()
                response["action_taken"] = "mouse_double_click"
                response["reply"] = "Double click performed, Shiva."
            else:
                pyautogui.click()
                response["action_taken"] = "mouse_left_click"
                response["reply"] = "Left click performed, Shiva."
            return jsonify(response)
        except Exception as e:
            response["status"] = "error"
            response["reply"] = f"Mouse click command failed, Shiva. Error: {str(e)}"
            return jsonify(response)

    # 4. Keypress Protocol
    elif cmd_lower.startswith("press "):
        key = cmd_lower.replace("press ", "").strip()
        key_map = {
            "enter": "enter",
            "space": "space",
            "backspace": "backspace",
            "escape": "escape",
            "esc": "escape",
            "tab": "tab",
            "up": "up",
            "down": "down",
            "left": "left",
            "right": "right"
        }
        target_key = key_map.get(key)
        try:
            if key in ["alt f4", "close window"]:
                pyautogui.hotkey('alt', 'f4')
                response["reply"] = "Sent Alt+F4 window close hotkey, Shiva."
            elif key == "select all":
                pyautogui.hotkey('ctrl', 'a')
                response["reply"] = "Selected all elements, Shiva."
            elif key == "copy":
                pyautogui.hotkey('ctrl', 'c')
                response["reply"] = "Copied selection to clipboard, Shiva."
            elif key == "paste":
                pyautogui.hotkey('ctrl', 'v')
                response["reply"] = "Pasted clipboard contents, Shiva."
            elif key == "save":
                pyautogui.hotkey('ctrl', 's')
                response["reply"] = "Sent Ctrl+S save hotkey, Shiva."
            elif target_key:
                pyautogui.press(target_key)
                response["reply"] = f"Pressed the {key.capitalize()} key, Shiva."
            else:
                pyautogui.press(key)
                response["reply"] = f"Sent keypress for {key}, Shiva."
            response["action_taken"] = "press_key"
            return jsonify(response)
        except Exception as e:
            response["status"] = "error"
            response["reply"] = f"Keypress execution failed. {str(e)}"
            return jsonify(response)

    # 5. Open YouTube (with search fallback)
    elif (
        cmd_lower.startswith("play ")
        or ("youtube" in cmd_lower and not cmd_lower.startswith(("what ", "why ", "how ", "who ", "when ", "where ", "define ", "explain ")))
    ):
        try:
            # Check if this is a simple open command with no search query
            simple_opens = ["open youtube", "launch youtube", "go to youtube", "start youtube", "show youtube", "youtube"]
            if cmd_lower in simple_opens:
                open_in_browser("https://youtube.com")
                response["open_url"] = "https://youtube.com"
                response["action_taken"] = "open_youtube"
                response["reply"] = "Opening YouTube immediately, Shiva."
            else:
                # Extract search query
                query = cmd_clean_raw
                # Remove common prefixes/suffixes to get clean search query
                patterns_to_remove = [
                    r'\bsearch\s+youtube\s+for\b',
                    r'\bsearch\s+for\b',
                    r'\bopen\s+youtube\s+and\s+play\b',
                    r'\bopen\s+youtube\s+and\s+search\s+for\b',
                    r'\bopen\s+youtube\s+and\s+search\b',
                    r'\bopen\s+youtube\s+to\s+play\b',
                    r'\bopen\s+youtube\s+to\s+search\b',
                    r'\bopen\s+youtube\b',
                    r'\bplay\b',
                    r'\bwatch\b',
                    r'\blisten\s+to\b',
                    r'\bsearch\b',
                    r'\bshow\s+me\b',
                    r'\bshow\b',
                    r'\bfind\b'
                ]
                for pat in patterns_to_remove:
                    query = re.sub(pat, '', query, flags=re.IGNORECASE)
                
                # Remove "on youtube", "in youtube", "youtube"
                query = re.sub(r'\bon\s+youtube\b', '', query, flags=re.IGNORECASE)
                query = re.sub(r'\bin\s+youtube\b', '', query, flags=re.IGNORECASE)
                query = re.sub(r'\byoutube\b', '', query, flags=re.IGNORECASE)
                query = re.sub(r'\s+', ' ', query).strip()
                if query:
                    video_id = get_first_youtube_video_id(query)
                    if video_id:
                        embed_url = f"https://www.youtube-nocookie.com/embed/{video_id}?autoplay=1"
                        response["open_url"] = embed_url
                        response["action_taken"] = "youtube_play"
                        response["reply"] = f"Playing '{query}' on YouTube inside the JARVIS playback core, Shiva."
                    else:
                        import urllib.parse
                        y_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"
                        open_in_browser(y_url)
                        response["open_url"] = y_url
                        response["action_taken"] = "youtube_search"
                        response["reply"] = f"Searching YouTube for '{query}', Shiva."
                else:
                    open_in_browser("https://youtube.com")
                    response["open_url"] = "https://youtube.com"
                    response["action_taken"] = "open_youtube"
                    response["reply"] = "Opening YouTube immediately, Shiva."
            return jsonify(response)
        except Exception as e:
            response["status"] = "error"
            response["reply"] = f"Unable to handle YouTube/Play request, Shiva. {str(e)}"
            return jsonify(response)

    # 5.5 Open Amazon (with search fallback)
    elif "amazon" in cmd_lower and not cmd_lower.startswith(("what ", "why ", "how ", "who ", "when ", "where ", "define ", "explain ")):
        try:
            simple_opens = ["open amazon", "launch amazon", "go to amazon", "start amazon", "show amazon", "amazon"]
            if cmd_lower in simple_opens:
                open_in_browser("https://www.amazon.com")
                response["open_url"] = "https://www.amazon.com"
                response["action_taken"] = "open_amazon"
                response["reply"] = "Opening Amazon immediately, Shiva."
            else:
                query = cmd_clean_raw
                patterns_to_remove = [
                    r'\bsearch\s+amazon\s+for\b',
                    r'\bsearch\s+for\b',
                    r'\bopen\s+amazon\s+and\s+search\s+for\b',
                    r'\bopen\s+amazon\s+and\s+search\b',
                    r'\bopen\s+amazon\s+to\s+search\b',
                    r'\bopen\s+amazon\b',
                    r'\bsearch\b',
                    r'\bshow\s+me\b',
                    r'\bshow\b',
                    r'\bfind\b'
                ]
                for pat in patterns_to_remove:
                    query = re.sub(pat, '', query, flags=re.IGNORECASE)
                
                query = re.sub(r'\bon\s+amazon\b', '', query, flags=re.IGNORECASE)
                query = re.sub(r'\bin\s+amazon\b', '', query, flags=re.IGNORECASE)
                query = re.sub(r'\bamazon\b', '', query, flags=re.IGNORECASE)
                query = re.sub(r'\s+', ' ', query).strip()
                
                if query:
                    import urllib.parse
                    a_url = f"https://www.amazon.com/s?k={urllib.parse.quote(query)}"
                    open_in_browser(a_url)
                    response["open_url"] = a_url
                    response["action_taken"] = "amazon_search"
                    response["reply"] = f"Searching Amazon for '{query}', Shiva."
                else:
                    open_in_browser("https://www.amazon.com")
                    response["open_url"] = "https://www.amazon.com"
                    response["action_taken"] = "open_amazon"
                    response["reply"] = "Opening Amazon immediately, Shiva."
            return jsonify(response)
        except Exception as e:
            response["status"] = "error"
            response["reply"] = f"Unable to handle Amazon request, Shiva. {str(e)}"
            return jsonify(response)

    # 6. Open Google (with search fallback)
    elif (
        cmd_lower.startswith("search for ")
        or cmd_lower.startswith("search google for ")
        or ("google" in cmd_lower and not cmd_lower.startswith(("what ", "why ", "how ", "who ", "when ", "where ", "define ", "explain ")))
    ):
        try:
            if "search google for" in cmd_lower or "search for " in cmd_lower:
                if "search google for" in cmd_lower:
                    idx = cmd_clean_raw.lower().find("search google for")
                    query = cmd_clean_raw[idx + 17:].strip() if idx != -1 else cmd_lower.split("search google for", 1)[1].strip()
                else:
                    idx = cmd_clean_raw.lower().find("search for ")
                    query = cmd_clean_raw[idx + 11:].strip() if idx != -1 else cmd_lower.split("search for ", 1)[1].strip()
                import urllib.parse
                g_url = f"https://www.google.com/search?q={urllib.parse.quote(query)}"
                open_in_browser(g_url)
                response["open_url"] = g_url
                response["action_taken"] = "google_search"
                response["reply"] = f"Searching Google for '{query}', Shiva."
            else:
                open_in_browser("https://google.com")
                response["open_url"] = "https://google.com"
                response["action_taken"] = "open_google"
                response["reply"] = "Launching Google homepage, Shiva."
            return jsonify(response)
        except Exception as e:
            response["status"] = "error"
            response["reply"] = f"Could not launch browser, Shiva. {str(e)}"
            return jsonify(response)

    # 7. Unified General App Launcher (handles open/launch notepad, calculator, calc, paint, cmd, command prompt, explorer, file explorer, chrome, word, zoom, edge, etc.)
    elif cmd_lower.startswith("open ") or cmd_lower.startswith("launch ") or cmd_lower.startswith("show ") or cmd_lower in ["notepad", "note pad", "calculator", "calc", "paint", "cmd", "command prompt", "explorer"]:
        app_map = {
            "notepad": "notepad.exe",
            "note pad": "notepad.exe",
            "calculator": "calc.exe",
            "calc": "calc.exe",
            "paint": "mspaint.exe",
            "ms paint": "mspaint.exe",
            "cmd": "cmd.exe",
            "command prompt": "cmd.exe",
            "explorer": "explorer.exe",
            "file explorer": "explorer.exe",
            "file manager": "explorer.exe",
            "files": "explorer.exe",
            "chrome": "chrome",
            "google chrome": "chrome",
            "edge": "msedge",
            "microsoft edge": "msedge",
            "browser": "chrome",
            "firefox": "firefox",
            "word": "winword",
            "ms word": "winword",
            "microsoft word": "winword",
            "excel": "excel",
            "ms excel": "excel",
            "microsoft excel": "excel",
            "powerpoint": "powerpnt",
            "power point": "powerpnt",
            "ms powerpoint": "powerpnt",
            "microsoft powerpoint": "powerpnt",
            "discord": "discord",
            "spotify": "spotify",
            "whatsapp": "whatsapp",
            "zoom": "zoom"
        }
        
        # Try to find a known app key in the command first (preferring the first mention)
        matched_app_key = None
        earliest_index = len(cmd_lower)
        for key in app_map.keys():
            match = re.search(r'\b' + re.escape(key) + r'\b', cmd_lower)
            if match:
                start_idx = match.start()
                if start_idx < earliest_index:
                    earliest_index = start_idx
                    matched_app_key = key
                elif start_idx == earliest_index:
                    if matched_app_key is None or len(key) > len(matched_app_key):
                        matched_app_key = key
                        
        if matched_app_key:
            app_name = matched_app_key
            target = app_map[matched_app_key]
        else:
            if cmd_lower.startswith("open "):
                app_name = cmd_lower[5:].strip()
            elif cmd_lower.startswith("launch "):
                app_name = cmd_lower[7:].strip()
            elif cmd_lower.startswith("show "):
                app_name = cmd_lower[5:].strip()
            else:
                app_name = cmd_lower
            target = app_name

        # Check if this target looks like a website URL
        website_map = {
            "amazon": "https://www.amazon.com",
            "google": "https://www.google.com",
            "youtube": "https://www.youtube.com",
            "facebook": "https://www.facebook.com",
            "instagram": "https://www.instagram.com",
            "twitter": "https://www.twitter.com",
            "linkedin": "https://www.linkedin.com",
            "github": "https://www.github.com",
            "chatgpt": "https://chat.openai.com",
            "netflix": "https://www.netflix.com",
            "gmail": "https://mail.google.com",
            "whatsapp": "https://web.whatsapp.com",
            "reddit": "https://www.reddit.com",
            "wikipedia": "https://www.wikipedia.org",
            "flipkart": "https://www.flipkart.com",
            "prime video": "https://www.primevideo.com",
            "hotstar": "https://www.hotstar.com"
        }

        is_website = False
        target_url = None

        if app_name.lower() in website_map:
            is_website = True
            target_url = website_map[app_name.lower()]
        elif app_name.startswith("http://") or app_name.startswith("https://"):
            is_website = True
            target_url = app_name
        else:
            tld_pattern = r'\b[a-zA-Z0-9-]+\.(com|org|net|gov|edu|mil|int|info|biz|co|in|us|uk|ca|au|de|jp|fr|it|nl|ru|br|es|ch|se|no|fi|dk|kr|cn|tw|hk|sg|my|th|id|vn|ph|za|mx|ar|cl|pe|co\.uk|co\.in|org\.in|net\.in)\b'
            if re.search(tld_pattern, app_name.lower()):
                is_website = True
                target_url = "https://" + app_name

        if is_website and target_url:
            try:
                open_in_browser(target_url)
                response["action_taken"] = "open_website"
                response["open_url"] = target_url
                response["reply"] = f"Opening {app_name.capitalize()} in your default browser, Shiva."
                return jsonify(response)
            except Exception as e:
                response["status"] = "error"
                response["reply"] = f"Unable to open website {app_name}, Shiva. Error: {str(e)}"
                return jsonify(response)

        resolved_path = resolve_windows_app_path(target)
        is_exe = bool(target.endswith(".exe") or resolved_path or matched_app_key)

        if is_exe:
            try:
                if resolved_path:
                    subprocess.Popen([resolved_path])
                elif target.endswith(".exe"):
                    subprocess.Popen([target])
                elif matched_app_key:
                    subprocess.Popen(f'start "" "{target}"', shell=True)
                response["action_taken"] = "open_app"
                response["reply"] = f"Opening {app_name.capitalize()} immediately, Shiva."
                return jsonify(response)
            except Exception:
                if matched_app_key:
                    try:
                        subprocess.Popen(f'start "" "{target}"', shell=True)
                        response["action_taken"] = "open_app"
                        response["reply"] = f"Opening {app_name.capitalize()} immediately, Shiva."
                        return jsonify(response)
                    except Exception:
                        pass

        # Fallback: Treat as a Google Search query!
        import urllib.parse
        g_url = f"https://www.google.com/search?q={urllib.parse.quote(app_name)}"
        open_in_browser(g_url)
        response["action_taken"] = "google_search"
        response["open_url"] = g_url
        response["reply"] = f"I couldn't find a local application named '{app_name}', Shiva. Running a Google search for you instead."
        return jsonify(response)

    # 12. Volume controls
    elif "volume up" in cmd_lower or "louder" in cmd_lower:
        try:
            for _ in range(5):
                pyautogui.press('volumeup')
            response["action_taken"] = "volume_up"
            response["reply"] = "Volume level increased by 10%, Shiva."
            return jsonify(response)
        except Exception as e:
            response["status"] = "error"
            response["reply"] = f"Cannot adjust volume: {str(e)}"
            return jsonify(response)

    elif "volume down" in cmd_lower or "quieter" in cmd_lower:
        try:
            for _ in range(5):
                pyautogui.press('volumedown')
            response["action_taken"] = "volume_down"
            response["reply"] = "Volume level decreased by 10%, Shiva."
            return jsonify(response)
        except Exception as e:
            response["status"] = "error"
            response["reply"] = f"Cannot adjust volume: {str(e)}"
            return jsonify(response)

    elif "mute" in cmd_lower or "unmute" in cmd_lower:
        try:
            pyautogui.press('volumemute')
            response["action_taken"] = "volume_mute"
            response["reply"] = "Audio state toggled, Shiva."
            return jsonify(response)
        except Exception as e:
            response["status"] = "error"
            response["reply"] = f"Audio command failed: {str(e)}"
            return jsonify(response)

    # 13. AI Conversational response
    if GEMINI_API_KEY:
        chat_reply = get_gemini_rest_response(command_text, GEMINI_API_KEY)
        if chat_reply == "API_KEY_INVALID":
            ollama_reply = get_ollama_response(command_text)
            if ollama_reply:
                response["reply"] = ollama_reply
            else:
                response["status"] = "error"
                response["reply"] = "Apologies, Shiva. Your Gemini API Key appears to be invalid, and local Ollama is offline. Please configure a valid key (starting with 'AIzaSy') in the settings panel."
        elif chat_reply == "API_KEY_RATE_LIMIT":
            ollama_reply = get_ollama_response(command_text)
            if ollama_reply:
                response["reply"] = ollama_reply
            else:
                response["status"] = "error"
                response["reply"] = "Apologies, Shiva. The intelligence link has exceeded its rate limit quota, and local Ollama is offline."
        elif chat_reply:
            response["reply"] = chat_reply
        else:
            ollama_reply = get_ollama_response(command_text)
            if ollama_reply:
                response["reply"] = ollama_reply
            else:
                response["reply"] = get_fallback_response(command_text)
    else:
        ollama_reply = get_ollama_response(command_text)
        if ollama_reply:
            response["reply"] = ollama_reply
        else:
            response["reply"] = get_fallback_response(command_text)

    return jsonify(response)

def auto_connect_saved_ip():
    ip_file = "phone_ip.txt"
    if os.path.exists(ip_file):
        try:
            with open(ip_file, "r") as f:
                ip = f.read().strip()
            if ip:
                print(f"[JARVIS ADB] Auto-reconnecting to saved wireless IP: {ip}...")
                adb_path = os.path.join(os.path.dirname(__file__), "platform-tools", "adb.exe")
                if os.path.exists(adb_path):
                    subprocess.run([adb_path, "connect", f"{ip}:5555"], capture_output=True, timeout=10)
                    # Sync contacts automatically after connection
                    print("[JARVIS ADB] Triggering automatic contact synchronization from phone...")
                    sync_contacts_from_phone()
        except Exception as e:
            print(f"[JARVIS ADB] Auto-reconnect failed: {e}")

def is_port_in_use(port):
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.3)
            return s.connect_ex(('127.0.0.1', port)) == 0
    except:
        return False

if __name__ == '__main__':
    print("[JARVIS] Initializing local intelligence core...")
    # Auto-reconnect to last known wireless IP on startup
    threading.Thread(target=auto_connect_saved_ip, daemon=True).start()
    
    # Default Flask runs on port 5055
    if os.environ.get('WERKZEUG_RUN_MAIN') != 'true' and is_port_in_use(5055):
        print("\n=======================================================")
        print("[JARVIS] Port 5055 is already in use. J.A.R.V.I.S. is already running!")
        print("[JARVIS] You can access the web interface at http://localhost:5055")
        print("=======================================================\n")
        print("[JARVIS] Process running in standby/monitor mode. Press Ctrl+C to exit...")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            print("\n[JARVIS] Standby mode interrupted. Exiting.")
    else:
        try:
            app.run(host='127.0.0.1', port=5055, debug=False)
        except OSError as e:
            import errno
            # Check for address already in use (WSAEADDRINUSE is 10048 on Windows, EADDRINUSE is 98 on Linux)
            if getattr(e, 'errno', None) in [10048, errno.EADDRINUSE] or "address already in use" in str(e).lower():
                print("\n=======================================================")
                print("[JARVIS] Port 5055 is already in use. J.A.R.V.I.S. is already running!")
                print("[JARVIS] You can access the web interface at http://localhost:5055")
                print("=======================================================\n")
                print("[JARVIS] Process running in standby/monitor mode. Press Ctrl+C to exit...")
                try:
                    while True:
                        time.sleep(3600)
                except KeyboardInterrupt:
                    print("\n[JARVIS] Standby mode interrupted. Exiting.")
            else:
                raise