import sys
sys.path.insert(0, r"d:\playground\swap2-hotwheels\Swap2-Native\dm\tools")
import romfs

NUP = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
manifest = romfs.open(f"{NUP}:base/romfs/Manifest_UFSFiles_Switch2.txt", "rb").read().decode("utf-8", errors="ignore")
for line in manifest.splitlines():
    p = line.split("\t")[0]
    if "/FSM/" in p and p.endswith(".uasset"):
        pl = p.lower()
        if any(k in pl for k in ["login", "start", "boot", "retry", "error", "online", "profile", "offline", "milenet", "conn", "menu", "main", "save", "init", "flow"]):
            if not any(x in pl for x in ["trackeditor", "livery", "ugc", "splitscreen", "career", "quickplay", "lobby", "race", "carmanagement", "dealership", "shop", "garage", "customization", "analytics", "reward", "contest", "monthly"]):
                print(" ", p)
