import sys
sys.path.insert(0, r"d:\playground\swap2-hotwheels\Swap2-Native\dm\tools")
import romfs

NUP = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
manifest = romfs.open(f"{NUP}:base/romfs/Manifest_UFSFiles_Switch2.txt", "rb").read().decode("utf-8", errors="ignore")
print("=== Boot / Login / Title / StartPage / Flow / FSM / Retry / Offline .uasset ===")
for line in manifest.splitlines():
    p = line.split("\t")[0]
    pl = p.lower()
    if p.endswith(".uasset") and any(k in pl for k in ["fsm", "flow", "boot", "login", "retry", "offline", "startpage", "mainmenu", "title"]):
        if not any(x in pl for x in ["material", "texture", "mesh", "anim", "sound", "audio", "fx", "vfx", "niagara", "icon", "font", "level", "map"]):
            print(" ", p)

print("\n=== .locres files ===")
for line in manifest.splitlines():
    p = line.split("\t")[0]
    if p.endswith(".locres"):
        print(" ", p)
