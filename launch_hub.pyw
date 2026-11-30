import os
import sys
import time
import socket
import subprocess

os.chdir(os.path.dirname(os.path.abspath(__file__)))
python_exe = os.path.join("venv", "Scripts", "python.exe")
if not os.path.exists(python_exe):
    python_exe = sys.executable

def is_port_open(port=8501):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.2)
        return s.connect_ex(("127.0.0.1", port)) == 0

if not is_port_open(8501):
    log_file = open("hub_server.log", "w", encoding="utf-8")
    subprocess.Popen(
        [
            python_exe, "-m", "streamlit", "run", "app.py",
            "--server.headless=true",
            "--server.port=8501",
            "--server.address=127.0.0.1"
        ],
        stdout=log_file,
        stderr=log_file,
        creationflags=subprocess.CREATE_NO_WINDOW
    )
    for _ in range(50):
        if is_port_open(8501):
            break
        time.sleep(0.2)

url = "http://127.0.0.1:8501"
browsers = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]

launched = False
for b in browsers:
    if os.path.exists(b):
        subprocess.Popen([b, f"--app={url}", "--window-size=1280,820"])
        launched = True
        break

if not launched:
    os.startfile(url)
