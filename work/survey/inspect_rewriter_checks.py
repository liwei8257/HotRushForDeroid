#!/usr/bin/env python3
"""Check rewriter engine-wide rules (sdk_patches, ue_malloc, ue_region, ue_cvar) and pak v12 index."""
import os, re, struct, sys
from pathlib import Path

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"

sys.path.insert(0, str(REPO / "dm/tools"))
sys.path.insert(0, str(REPO / "dm/games"))
sys.path.insert(0, str(REPO / "dm/gfx/tools"))

import nup, nso, sdk_patches, ue_malloc, ue_region, ue_cvar, uepak

def main():
    n = nup.open_nup(NUP_PATH)
    main_m = nso.load(n.read(n.node("base/exefs/main")), "main")
    sdk_m = nso.load(n.read(n.node("base/exefs/sdk")), "sdk")
    sub0_m = nso.load(n.read(n.node("base/exefs/subsdk0")), "subsdk0")

    main_img = bytes(main_m.image)
    sdk_img = bytes(sdk_m.image)

    print("=== SDK PATCHES CHECK ===")
    sdk_bid = sdk_m.build_id[:16].hex()
    print(f"  sdk build_id: {sdk_bid}")
    print(f"  in sdk_patches.CUTS: {sdk_bid in sdk_patches.CUTS}")
    if sdk_bid in sdk_patches.CUTS:
        print(f"    CUTS[{sdk_bid}]: {sdk_patches.CUTS[sdk_bid]}")
    print("  sdk_patches: build already registered in CUTS!")

    import inspect
    print("\n=== UE_MALLOC / UE_REGION / UE_CVAR SIGNATURES & CHECKS ===")
    for name, fn in [("ue_malloc.find", ue_malloc.find), ("ue_region.find", ue_region.find), ("ue_cvar.find", ue_cvar.find)]:
        print(f"  {name}{inspect.signature(fn)}")
    try:
        print(f"  ue_malloc.find: {ue_malloc.find(main_m)}")
    except Exception as e:
        print(f"  ue_malloc.find(main_m) err: {e}")
        try:
            print(f"  ue_malloc.find(img, text_sz): {ue_malloc.find(main_img, main_m.segments[0][1])}")
        except Exception as e2:
            print(f"  ue_malloc.find(img, text_sz) err: {e2}")
    try:
        print(f"  ue_region.find: {ue_region.find(main_m)}")
    except Exception as e:
        print(f"  ue_region.find(main_m) err: {e}")
        try:
            print(f"  ue_region.find(img, text_sz): {ue_region.find(main_img, main_m.segments[0][1])}")
        except Exception as e2:
            print(f"  ue_region.find(img, text_sz) err: {e2}")
    try:
        print(f"  ue_cvar.find: {ue_cvar.find(main_m)}")
    except Exception as e:
        print(f"  ue_cvar.find(main_m) err: {e}")
        try:
            print(f"  ue_cvar.find(img, text_sz): {ue_cvar.find(main_img, main_m.segments[0][1])}")
        except Exception as e2:
            print(f"  ue_cvar.find(img, text_sz) err: {e2}")

    print("\n=== PAK V12 DIRECTORY INDEX CHECK ===")
    rnode = n.node("base/romfs")
    pak_node = n.find("hotwheels3/Content/Paks/pakchunk0-Switch2.pak", rnode)
    pak_sz = n.file_size(pak_node)
    with n.open(pak_node) as f:
        f.seek(pak_sz - 0xdd)
        foot = f.read(0xdd)
        guid, enc, magic, ver, ioff, isz = struct.unpack_from("<16sBIIQQ", foot, 0)
        f.seek(ioff)
        idx = f.read(isz)
        # Parse v11-compatible header to reach full directory index
        r = uepak.R(idx, what="pak v12 index")
        mount = r.fstr()
        count, seed = r.take("<iQ")
        has_phi = r.take("<i")
        if has_phi:
            phi_off, phi_sz = r.take("<QQ"); r.raw(20)
        has_fdi = r.take("<i")
        fdi_off = fdi_sz = 0
        if has_fdi:
            fdi_off, fdi_sz = r.take("<QQ"); r.raw(20)
        print(f"  mount={mount!r}, count={count}, has_phi={has_phi}, has_fdi={has_fdi} ({fdi_off:#x}, {fdi_sz:#x})")
        if has_fdi:
            f.seek(fdi_off)
            fdi = f.read(fdi_sz)
            print(f"  .ushaderbytecode in fdi: {b'.ushaderbytecode' in fdi}")
            print(f"  .uexp in fdi: {b'.uexp' in fdi}")
            print(f"  .bnk in fdi: {b'.bnk' in fdi}, .wem in fdi: {b'.wem' in fdi}")
            # Parse directory names
            dr = uepak.R(fdi, what="fdi")
            ndirs = dr.take("<i")
            print(f"  ndirs={ndirs}")
            sample_paths = []
            exts = {}
            for _ in range(ndirs):
                dname = dr.fstr()
                nfiles = dr.take("<i")
                for _ in range(nfiles):
                    fname = dr.fstr()
                    _off = dr.take("<i")
                    ext = os.path.splitext(fname)[1].lower() or "(none)"
                    exts[ext] = exts.get(ext, 0) + 1
                    if len(sample_paths) < 20 or "shader" in fname.lower() or "wwise" in dname.lower():
                        if len(sample_paths) < 35:
                            sample_paths.append(dname + fname)
            print(f"  pak v12 extensions: {sorted(exts.items(), key=lambda x: -x[1])[:20]}")
            print(f"  sample paths: {sample_paths[:20]}")

    print("\n=== MAIN.NSO OTHER DETAILS (FMOD / PhysX / DLSS) ===")
    for needle in [b"FMOD", b"PhysX", b"NGX", b"nvnDeviceSetDepthMode"]:
        i = main_img.find(needle)
        if i >= 0:
            ctx = main_img[max(0, i-40):min(len(main_img), i+60)]
            print(f"  {needle!r} at {i:#x}: {ctx!r}")

if __name__ == "__main__":
    main()
