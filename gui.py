import os
import sys
import threading
import time
import webview
from app import app, auto_connect_saved_ip

def is_port_in_use(port):
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.3)
            return s.connect_ex(('127.0.0.1', port)) == 0
    except:
        return False

def start_flask():
    try:
        # Run the Flask app in production-like mode to prevent reloader issues inside thread
        app.run(host='0.0.0.0', port=5055, debug=False, use_reloader=False)
    except OSError as e:
        import errno
        # Check for address already in use (WSAEADDRINUSE is 10048 on Windows, EADDRINUSE is 98 on Linux)
        if getattr(e, 'errno', None) in [10048, errno.EADDRINUSE] or "address already in use" in str(e).lower():
            print("[JARVIS GUI] Port 5055 is already in use. Reusing the existing J.A.R.V.I.S. server.")
        else:
            print(f"[JARVIS GUI] Failed to start Flask server: {e}")

if __name__ == '__main__':
    print("[JARVIS GUI] Initializing native assistant container...")
    
    # Auto-reconnect to last known wireless IP on startup
    threading.Thread(target=auto_connect_saved_ip, daemon=True).start()
    
    # Start Flask in a background thread only if port 5055 is not in use
    if not is_port_in_use(5055):
        print("[JARVIS GUI] Starting local Flask server on port 5055...")
        t = threading.Thread(target=start_flask, daemon=True)
        t.start()
        # Wait for the Flask app to start up
        time.sleep(1.5)
    else:
        print("[JARVIS GUI] J.A.R.V.I.S. server is already active on port 5055. Reusing instance.")
    
    window = webview.create_window(
        title='J.A.R.V.I.S. Core', 
        url='http://localhost:5055', 
        width=1280, 
        height=800,
        resizable=True,
        min_size=(800, 600)
    )
    
    # Start the native webview window
    webview.start()
