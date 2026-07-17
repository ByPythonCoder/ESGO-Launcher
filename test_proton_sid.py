import subprocess
import os
import time
import psutil

env = os.environ.copy()
env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = "/home/cachyos/.local/share/Steam"
env["STEAM_COMPAT_DATA_PATH"] = "/tmp/proton_test_prefix"
os.makedirs("/tmp/proton_test_prefix", exist_ok=True)

p = subprocess.Popen(["/usr/share/steam/compatibilitytools.d/proton-cachyos-slr/proton", "run", "cmd.exe", "/c", "timeout 5"], env=env, start_new_session=True)
time.sleep(2)
sid = os.getsid(p.pid)
print(f"Parent SID: {sid}")

for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
    try:
        if os.getsid(proc.pid) == sid:
            print(f"Found in SID: {proc.pid} {proc.name()} {proc.cmdline()}")
    except:
        pass
p.wait()
