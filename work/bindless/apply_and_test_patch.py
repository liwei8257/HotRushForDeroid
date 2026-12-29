#!/usr/bin/env python3
"""Generate work/profile/0400DBB02626E000/patches.py (LF endings) with the verified Bug #1 CPU packaged mip-tail copy patch,
and dry-run patch_nso.py --target android on main into work/bindless/test_patch_nso/."""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(r"d:\playground\swap2-hotwheels\work\bindless")))
import build_mip_copy_patch as bmp

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
PATCHES_PY = Path(r"d:\playground\swap2-hotwheels\work\profile\0400DBB02626E000\patches.py")
TEST_DIR = Path(r"d:\playground\swap2-hotwheels\work\bindless\test_patch_nso")

sys.path.insert(0, str(REPO / "dm/tools"))
import nup, nso, nso_asm, ue_malloc
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
import struct

def main():
    cave_bytes = bmp.assemble_cave()
    hook_word = struct.pack("<I", nso_asm.B(bmp.HOOK_ADDR, bmp.CAVE_ADDR))
    assert bmp.CAVE_ADDR + len(cave_bytes) <= 0xac638

    # Capstone-verify tst w8, #0x7c and every instruction!
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    dis = list(md.disasm(cave_bytes, bmp.CAVE_ADDR))
    assert len(dis) == len(cave_bytes) // 4
    tst_ins = [i for i in dis if i.mnemonic == "tst"]
    assert len(tst_ins) == 1 and tst_ins[0].op_str == "w8, #0x7c", f"Unexpected tst: {tst_ins}"
    print(f"Verified cave: {len(cave_bytes)} B ({len(dis)} insns), tst = {tst_ins[0].mnemonic} {tst_ins[0].op_str}")

    n = nup.open_nup(NUP_PATH)
    ex = {k: v for k, v in n.children(n.node("base/exefs"))}
    raw_main = n.read(ex["main"])
    mod = nso.load(raw_main, "main")
    orig_hook = bytes(mod.image[bmp.HOOK_ADDR:bmp.HOOK_ADDR + 4])
    orig_cave = bytes(mod.image[bmp.CAVE_ADDR:bmp.CAVE_ADDR + len(cave_bytes)])

    # Verify ue_malloc.find() still succeeds
    img = bytearray(mod.image)
    img[bmp.HOOK_ADDR:bmp.HOOK_ADDR + 4] = hook_word
    img[bmp.CAVE_ADDR:bmp.CAVE_ADDR + len(cave_bytes)] = cave_bytes
    call, vt, slot, why = ue_malloc.find(bytes(img), mod.text_end, mod.segments[1][0], mod.segments[2][0])
    assert call == 0x13570, f"ue_malloc broken: {call}"
    print(f"ue_malloc.find PASS: {why}")

    content = f"""# Hot Wheels Infinite Rush (0400DBB02626E000) build-specific patches, keyed by NSO build ID.
# SDK cuts live in dm/tools/sdk_patches.py (sdk 820cd7d096aac448693f504400cc2375 is already registered there).
CUTS = {{
    # v0 (1.0.9, UE 5.7.4, CL 1909827):
    # 1) UE 5.7.4 FMallocBinned3 fixed-malloc globals: dm/tools/ue_malloc.py cuts nninitStartup's call to
    #    FMallocBinned3::FMallocBinned3 (main+0x13570 -> bl #0xac100) to NOP + OBS_UE_MALLOC (installing host malloc vtable
    #    at *(main+0x9ecb0f0)). In UE 5.7.4, the tail of FMallocBinned3::FMallocBinned3 (main+0xac638..0xac650) is the ONLY
    #    place that sets *(main+0xa3188f8) = this (GMallocBinned3 / GFixedMalloc) and *GOT[0x9e2d5e8] (main+0xa341568,
    #    GFixedMallocLocationPtr) = &main+0xa3188f8. Without it, GameThread SIGSEGVs at main+0x14a610 (ldr x8, [x0=0]).
    #    Repurpose unused mov x1, xzr at 0x1356c (x0 = main+0x9ecb0f0) to call the ctor tail at 0xac638, storing x0 and
    #    returning right into OBS_UE_MALLOC at 0x13570.
    # 2) Unhooked nn::fs::GetCacheStorageMax(int*, int64_t*): dm/host/hle_fs.c hooks MountCacheStorage/CreateCacheStorage/
    #    GetCacheStorageSize/OpenCacheStorageList but not _ZN2nn2fs18GetCacheStorageMaxEPiPl, so sdk+0x3e68ac calls
    #    nn::am::GetApplicationFunctions() -> NULL and SIGSEGVs at sdk+0x3e68b0 (ldr x8, [x0=0]). All 6 callers in main
    #    pass non-null stack pointers; Switch2Engine.ini declares CacheStorageIndexMaxHexValueCorrected=0 and
    #    CacheStorageDataAndJournalSizeMaxKB=0 (non-indexed 48 KB single cache mounted via hooked MountCacheStorage("cache")).
    #    Replace the 16-byte PLT stub at main+0x7a2b5b0 in place with: *x0=0; *x1=0; return 0 (RES_OK).
    # 3) UE 5.7.4 NVN2RHI streamed packaged BC texture corruption (Bug #1): when UE5 streams a cooked packaged 2D BC
    #    texture up (e.g. 64x64 lv=7 -> 512x256 lv=10), RHIAsyncReallocateTexture2D / FTexture2DStreamIn calls
    #    CopySharedMips (main+0x141a980) -> nvnCommandBufferCopyTextureToTexture to copy the already-resident tail mips
    #    before UE5's async IO writes the new pre-swizzled fine mips (lv 0..2) directly into CPU-mapped pool storage.
    #    In Swap2-Native 0.2.7-beta, copy_t2t sets im->gpu_owned = 1 and vka_mipcopy.h:61 rejects block-compressed
    #    formats (bw != 1), so vka_tex_prepare permanently drops all subsequent CPU writes of lv 0..2 and leaves GPU
    #    VRAM stuck on stale recycled pool bytes. Because OldTex and NewTex share the exact same packaged layout[0]
    #    (tileH copied from OldTex->Desc.ExtData), their shared pre-swizzled mip tails are 100% byte-for-byte identical
    #    (verified across 3,150 format/size/tileH/drop combinations). Hook main+0x141a980 into dead space inside the
    #    cut FMallocBinned3 ctor (main+0xac200..0xac4e0, after vtable store at 0xac188): for packaged (bit 2 of +0xe8)
    #    non-RT/non-UAV/non-sparse/non-linear 2D textures with matching format, valid CPU pointers ([res+0x90]), and
    #    identical tail byte length from nvnTextureGetViewOffset, memcpy the shared mip tail on the CPU so im->gpu_owned
    #    stays 0 and ST_TRACK cleanly uploads all streamed mips. All other textures fall back bit-identically to 0x141a988.
    'e23ebab4466a4e0105140f2196f75e67': [
        (0x1356c, 'e1031faa', '33640294', 'nninitStartup: mov x1, xzr → bl #0xac638 to initialize UE 5.7.4 fixed-malloc globals before OBS_UE_MALLOC'),
        (0xac640, '137d04f9', '007d04f9', 'FMallocBinned3 ctor tail: str x19, [x8, #0x8f8] → str x0, [x8, #0x8f8] (store FMallocBinned3 object main+0x9ecb0f0)'),
        (0xac654, 'ff030791', 'c0035fd6', 'FMallocBinned3 ctor tail: add sp, sp, #0x1c0 → ret (return to nninitStartup+0x13570 with x0 preserved)'),
        (0x7a2b5b0, 'f0200190', '1f0000b9', 'PLT nn::fs::GetCacheStorageMax: str wzr, [x0] (*outMaxIndex = 0; avoids unhooked sdk+0x3e68b0 NULL GetApplicationFunctions)'),
        (0x7a2b5b4, '117240f9', '3f0000f9', 'PLT nn::fs::GetCacheStorageMax: str xzr, [x1] (*outMaxSize = 0; matches Switch2Engine.ini non-indexed cache storage)'),
        (0x7a2b5b8, '10820391', 'e0031f2a', 'PLT nn::fs::GetCacheStorageMax: mov w0, wzr (ResultSuccess)'),
        (0x7a2b5bc, '20021fd6', 'c0035fd6', 'PLT nn::fs::GetCacheStorageMax: ret'),
        (0x141a980, '{orig_hook.hex()}', '{hook_word.hex()}', 'NVN2RHI CopySharedMips: b #0xac200 to CPU-memcpy shared packaged 2D mip tails without CopyTextureToTexture setting gpu_owned=1 on BC textures'),
        (0xac200, '{orig_cave.hex()}', '{cave_bytes.hex()}', 'CPU packaged 2D shared-mip-tail memcpy helper in dead cut FMallocBinned3 ctor space (fallback to 0x141a988 for non-packaged/RT/layered textures)'),
    ],
}}

BINDING = [
    {{'what': 'UE 5.7.4 FMallocBinned3 fixed-malloc pointer init (main+0xa3188f8 / main+0xa341568)',
     'now': 'build', 'goal': 'engine', 'purpose': 'UE 5.7.4 ue_malloc compatibility',
     'why': 'ue_malloc.py cuts FMallocBinned3::FMallocBinned3 completely, skipping its tail stores to the fixed-malloc singleton and GFixedMallocLocationPtr; '
            'an engine-wide ue_malloc.py / hle_uemalloc.c enhancement could discover and initialize those two globals automatically across UE 5.7+ builds'}},
    {{'what': 'PLT stub for nn::fs::GetCacheStorageMax(int*, int64_t*) returning (0, 0, RES_OK)',
     'now': 'build', 'goal': 'host', 'purpose': 'missing HLE_FORCE hook in Swap2-Native 0.2.7-beta hle_fs.c',
     'why': 'Swap2-Native 0.2.7-beta hooks MountCacheStorage/CreateCacheStorage/GetCacheStorageSize but omits _ZN2nn2fs18GetCacheStorageMaxEPiPl, '
            'causing sdk+0x3e68b0 to dereference NULL from nn::am::GetApplicationFunctions(); adding an HLE_FORCE hook in hle_fs.c fixes this host-wide'}},
    {{'what': 'CPU memcpy of shared packaged 2D mip tails in NVN2RHI CopySharedMips (main+0x141a980)',
     'now': 'build', 'goal': 'host', 'purpose': 'avoid CopyTextureToTexture marking streamed packaged BC textures gpu_owned=1 in Swap2-Native 0.2.7-beta',
     'why': 'vka_exec.c:copy_t2t sets im->gpu_owned=1 and vka_mipcopy.h:61 rejects block-compressed formats (bw!=1), permanently dropping subsequent CPU writes '
            'of fine streamed mips into guest storage; adding BC tiled mip writeback or per-level gpu_owned tracking in vka_tex.c fixes this host-wide'}},
]
"""
    PATCHES_PY.write_bytes(content.encode("utf-8"))  # LF-only!
    assert b"\r\n" not in PATCHES_PY.read_bytes(), "CRLF detected!"
    print(f"Wrote LF-only {PATCHES_PY} ({PATCHES_PY.stat().st_size} bytes)")

    # Dry-run patch_nso.py --target android on raw main NSO!
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    main_nso = TEST_DIR / "main"
    main_nso.write_bytes(raw_main)
    out_dir = TEST_DIR / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["DM_GAMES_DIR"] = r"d:\playground\swap2-hotwheels\work\profile"
    env["DM_GAME"] = "0400DBB02626E000"
    cmd = [sys.executable, str(REPO / "dm/tools/patch_nso.py"), str(main_nso), str(out_dir), "main", "--target", "android"]
    print(f"Running dry-run: {' '.join(cmd)}")
    p = subprocess.run(cmd, env=env, capture_output=True, text=True)
    print(f"patch_nso.py exit={p.returncode}")
    if p.stdout:
        print("STDOUT:\n" + p.stdout[-2000:])
    if p.stderr:
        print("STDERR:\n" + p.stderr[-2000:])
    assert p.returncode == 0, "patch_nso.py dry-run FAILED!"
    cuts_tsv = out_dir / "main.cuts.tsv"
    obs_tsv = out_dir / "main.obs.tsv"
    print("\n=== main.cuts.tsv ===")
    print(cuts_tsv.read_text(encoding="utf-8"))
    print("=== main.obs.tsv ===")
    print(obs_tsv.read_text(encoding="utf-8"))

if __name__ == "__main__":
    main()
