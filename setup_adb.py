import os
import sys
import urllib.request
import zipfile

def download_adb():
    url = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
    zip_path = "platform-tools.zip"
    extract_dir = "."

    print("[JARVIS ADB] Downloading standalone Android platform tools...")
    try:
        urllib.request.urlretrieve(url, zip_path)
        print("[JARVIS ADB] Download complete. Extracting...")
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extract_dir)
        print("[JARVIS ADB] Extraction complete. Cleaning up zip file...")
        os.remove(zip_path)
        print("[JARVIS ADB] Standalone ADB setup successfully in platform-tools/ directory.")
        return True
    except Exception as e:
        print(f"[JARVIS ADB] Error during setup: {e}")
        return False

if __name__ == "__main__":
    download_adb()
