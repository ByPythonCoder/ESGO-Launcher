import subprocess
import os
import time
import psutil

p = subprocess.Popen(["bwrap", "--dev-bind", "/", "/", "sh", "-c", "sleep 5"], start_new_session=True)
time.sleep(1)
sid = os.getsid(p.pid)
print(f"Parent SID: {sid}")

for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
    try:
        if os.getsid(proc.pid) == sid:
            print(f"Found in SID: {proc.pid} {proc.name()} {proc.cmdline()}")
    except:
        pass
p.wait()
