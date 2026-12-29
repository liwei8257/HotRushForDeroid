import sys
sys.path.insert(0, r"d:\playground\swap2-hotwheels\Swap2-Native\dm\tools")
import romfs

NUP = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
manifest = romfs.open(f"{NUP}:base/romfs/Manifest_UFSFiles_Switch2.txt", "rb").read().decode("utf-8", errors="ignore")
for line in manifest.splitlines():
    p = line.split("\t")[0]
    if "/FSM/Startup/" in p or "/FSM/Menu/Milenet/" in p or "/FSM/Login/" in p or "/FSM/Offline/" in p or "RetryLogin" in p or "OfflineDialog" in p:
        print(" ", p)
