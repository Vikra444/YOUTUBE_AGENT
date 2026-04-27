import subprocess
import sys
import os
import time
import webbrowser
import socket

# Configuration
FRONTEND_DIR = "titan-command-center"
BACKEND_SCRIPT = "WEB_BRIDGE.py"
PORT_FRONTEND = 8090
PORT_BACKEND = 8000

def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('localhost', port)) == 0

def kill_process_on_port(port):
    if is_port_in_use(port):
        print(f"[CLEANUP] Port {port} is busy. Clearing it...")
        if os.name == 'nt': # Windows
            try:
                result = subprocess.check_output(f"netstat -ano | findstr :{port}", shell=True).decode()
                lines = result.strip().split('\n')
                for line in lines:
                    pid = line.strip().split()[-1]
                    if pid != "0":
                        subprocess.run(f"taskkill /F /PID {pid}", shell=True, capture_output=True)
            except:
                pass
        time.sleep(1)

def start_backend():
    kill_process_on_port(PORT_BACKEND)
    print("[MASTER] Starting Titan Web Bridge (FastAPI)...")
    return subprocess.Popen([sys.executable, BACKEND_SCRIPT])

def start_frontend():
    kill_process_on_port(PORT_FRONTEND)
    print("[MASTER] Starting Command Center UI (Vite)...")
    return subprocess.Popen(["npm", "run", "dev", "--", "--port", str(PORT_FRONTEND)], cwd=FRONTEND_DIR, shell=True)

if __name__ == "__main__":
    print("\n" + "="*50)
    print("   TITAN SOVEREIGN - COMMAND CENTER LAUNCHER")
    print("="*50 + "\n")

    # 1. Start Services
    be_proc = start_backend()
    time.sleep(2)
    fe_proc = start_frontend()

    print("\n[MASTER] Initializing Neural Links...")
    time.sleep(5)

    # 2. Open Browser
    url = f"http://localhost:{PORT_FRONTEND}"
    print(f"[MASTER] Launching Interface at {url}")
    webbrowser.open(url)

    print("\n[SUCCESS] Systems ONLINE. Press Ctrl+C to shutdown.\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Terminating Titan services...")
        be_proc.terminate()
        fe_proc.terminate()
        sys.exit(0)
