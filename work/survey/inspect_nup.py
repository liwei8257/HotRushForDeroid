#!/usr/bin/env python3
"""Read-only survey script for HOT WHEELS INFINITE RUSH .nup."""
import collections
import json
import os
import re
import struct
import sys
from pathlib import Path

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"

sys.path.insert(0, str(REPO / "dm/tools"))
sys.path.insert(0, str(REPO / "dm/games"))
sys.path.insert(0, str(REPO / "dm/gfx/tools"))

import nup
import nso
import nso_syms
import profile_guess
import romfs
import uepak

def inspect_npdm(data):
    out = {}
    if data[:4] != b"META":
        return {"error": f"bad magic {data[:4]!r}"}
    flags = data[0x0C]
    out["flags"] = f"{flags:#x}"
    out["aarch64"] = bool(flags & 1)
    out["addr_space_type"] = (flags >> 1) & 7
    out["main_thread_prio"] = data[0x0E]
    out["ideal_core_meta"] = data[0x0F]
    out["sys_resource"] = struct.unpack_from("<I", data, 0x14)[0]
    out["version"] = struct.unpack_from("<I", data, 0x18)[0]
    out["main_stack_size"] = struct.unpack_from("<I", data, 0x1C)[0]
    out["title_name"] = data[0x20:0x30].split(b"\0", 1)[0].decode("utf-8", errors="replace")
    out["product_code"] = data[0x30:0x40].split(b"\0", 1)[0].decode("utf-8", errors="replace")
    aci_off, aci_sz, acid_off, acid_sz = struct.unpack_from("<IIII", data, 0x70)
    if data[aci_off:aci_off + 4] == b"ACI0":
        out["program_id"] = f"{struct.unpack_from('<Q', data, aci_off + 0x10)[0]:016X}"
        ko, ks = struct.unpack_from("<II", data, aci_off + 0x30)
        for i in range(0, min(ks, len(data) - aci_off - ko) // 4 * 4, 4):
            c = struct.unpack_from("<I", data, aci_off + ko + i)[0]
            if c & 0xF == 0x7:
                min_prio = (c >> 4) & 0x3F
                max_prio = (c >> 10) & 0x3F
                min_core = (c >> 16) & 0xFF
                max_core = (c >> 24) & 0xFF
                if min_core <= max_core < 8:
                    mask = ((1 << (max_core + 1)) - 1) & ~((1 << min_core) - 1)
                    out["core_mask"] = f"{mask:#x}"
                    out["core_range"] = f"{min_core}..{max_core}"
                    out["prio_range"] = f"{min_prio}..{max_prio}"
                    out["ideal_core"] = data[0x0F] if (mask >> data[0x0F]) & 1 else (mask & -mask).bit_length() - 1
    return out

def main():
    n = nup.open_nup(NUP_PATH)
    print("=== NUP PACKAGES ===")
    for p in n.packages:
        print(f"  {p.selector}\t{p.title_id:016X}\tv{p.version}\texefs={'yes' if p.exefs != nup.NONE else 'no'}\tromfs={'yes' if p.romfs != nup.NONE else 'no'}\tflags={p.flags:#x}")

    print("\n=== BASE EXEFS FILES ===")
    exefs_node = n.node("base/exefs")
    exefs_files = {}
    for name, node in n.children(exefs_node):
        sz, off, stored, sha, codec = n.record(node)
        codec_name = "raw" if codec == 0 else "zstd"
        print(f"  {name:20s} size={sz:12d} ({sz/1048576:7.2f} MiB)  stored={stored:12d}  codec={codec_name}")
        exefs_files[name] = node

    print("\n=== MAIN.NPDM ===")
    npdm_data = n.read(exefs_files["main.npdm"])
    npdm_info = inspect_npdm(npdm_data)
    for k, v in npdm_info.items():
        if k in ("sys_resource", "main_stack_size"):
            print(f"  {k}: {v:#x} ({v / 1048576:.2f} MiB)")
        else:
            print(f"  {k}: {v}")

    print("\n=== NSO MODULES ===")
    marker_patterns = [
        ("NVN_bootstrap", b"nvnBootstrapLoader"),
        ("NVN2", b"NVN2"),
        ("nvn2", b"nvn2"),
        ("nvnDeviceSetDepthMode", b"nvnDeviceSetDepthMode"),
        ("Ounce", b"Ounce"),
        ("Switch2_shader_SF", b"SF_GLSL_SWITCH2"),
        ("Switch2_shader_SP", b"SP_GLSL_SWITCH2"),
        ("Sage_shader_SP", b"SP_GLSL_SAGE"),
        ("Sage_shader_SF", b"SF_GLSL_SAGE"),
        ("DLSS", b"DLSS"),
        ("NGX", b"NGX"),
        ("NVSDK_NGX", b"NVSDK_NGX"),
        ("CUDA", b"cuInit"),
        ("OodleLZ_Decompress", b"OodleLZ_Decompress"),
        ("Oodle", b"Oodle"),
        ("Wwise", b"Wwise"),
        ("AK_SoundEngine", b"AK::SoundEngine"),
        ("FMOD", b"FMOD"),
        ("Bink2", b"Bink2"),
        ("BinkOpen", b"BinkOpen"),
        ("CRIWARE", b"CRIWARE"),
        ("Havok", b"Havok"),
        ("Chaos", b"Chaos::"),
        ("PhysX", b"PhysX"),
        ("EpicOnlineServices", b"EOS_"),
        ("Vulkan", b"vkCreateInstance"),
        ("OpenGL_EGL", b"eglGetProcAddress"),
        ("GLSLC", b"glslcCompile"),
        ("MovieDecoder", b"NintendoSDK_movie"),
    ]

    mod_images = {}
    for name, node in sorted(exefs_files.items()):
        data = n.read(node)
        if data[:4] != b"NSO0":
            continue
        m = nso.load(data, name)
        img = bytes(m.image)
        mod_images[name] = img
        syms = nso_syms.dynsyms(img)
        imports = {s for s, defined, _ in syms if not defined}
        exports = {s for s, defined, bind in syms if defined and bind in (1, 2)}
        sdk_mw = sorted({s.decode("utf-8", errors="replace") for s in re.findall(rb"SDK MW\+[^\0\r\n]{1,120}", img)})
        nnsdk = sorted({s.decode("utf-8", errors="replace") for s in re.findall(rb"(?i)NintendoSDK_[A-Za-z0-9_]+-[A-Za-z0-9_]+", img)})
        ue_vers = sorted({s.decode("utf-8", errors="replace") for s in re.findall(rb"\+\+UE[45]\+Release-[0-9.]+[^\0\r\n]{0,40}", img)})
        shader_fmts = sorted({s.decode("utf-8", errors="replace") for s in re.findall(rb"S[FP]_GLSL_[A-Z0-9_]+", img)})
        hits = [label for label, pat in marker_patterns if pat in img]
        oodle_syms = sorted(s for s in (imports | exports) if "Oodle" in s or "oodle" in s)
        ngx_syms = sorted(s for s in (imports | exports) if "NGX" in s or "ngx" in s or "DLSS" in s or "dlss" in s)
        nvn_syms = sorted(s for s in (imports | exports) if "nvn" in s.lower())
        end = ((((len(img) + m.bss + 0x3FFF) & ~0x3FFF) + 0x4000 + 0xFFFF) & ~0xFFFF)
        print(f"\n  [{name}]")
        print(f"    build_id (16B): {m.build_id[:16].hex()}")
        print(f"    build_id (32B): {m.build_id.hex()}")
        print(f"    segments: text={m.segments[0][0]:#x}+{m.segments[0][1]:#x} ({m.segments[0][1]/1048576:.2f} MiB), "
              f"rodata={m.segments[1][0]:#x}+{m.segments[1][1]:#x} ({m.segments[1][1]/1048576:.2f} MiB), "
              f"data={m.segments[2][0]:#x}+{m.segments[2][1]:#x} ({m.segments[2][1]/1048576:.2f} MiB)")
        print(f"    image_len={len(img):#x} ({len(img)/1048576:.2f} MiB), bss={m.bss:#x} ({m.bss/1048576:.2f} MiB), far={end > 0x7000000}")
        print(f"    dynsyms: imports={len(imports)}, exports={len(exports)}")
        print(f"    markers: {', '.join(hits)}")
        if nnsdk:
            print(f"    NintendoSDK tags: {nnsdk[:20]}")
        if sdk_mw:
            print(f"    SDK MW tags ({len(sdk_mw)}):")
            for tag in sdk_mw[:40]:
                print(f"      {tag}")
        if ue_vers:
            print(f"    UE Release strings: {ue_vers[:10]}")
        if shader_fmts:
            print(f"    Shader format strings: {shader_fmts[:20]}")
        if oodle_syms:
            print(f"    Oodle dynsyms: {oodle_syms[:20]}")
        if ngx_syms:
            print(f"    NGX/DLSS dynsyms: {ngx_syms[:20]}")
        if nvn_syms:
            print(f"    NVN dynsyms ({len(nvn_syms)}): {nvn_syms[:15]}")

    print("\n=== PROFILE_GUESS FACTS & GUESS ===")
    exefs_virtual = f"{NUP_PATH}:base/exefs"
    romfs_virtual = f"{NUP_PATH}:base/romfs"
    F = profile_guess.facts_of(exefs_virtual, romfs_virtual)
    G = profile_guess.guess(F)
    print(f"  sdkver: {sorted(F['sdkver'])}, sdk major: {F['sdk']}")
    print(f"  comps: {sorted(F['comps'])}")
    print(f"  markers: {F['markers']}")
    print(f"  sysres: {F['sysres']:#x}, program: {F['program']:016X}, cores: {F['cores']}")
    print("  module kinds:", {k: v['kind'] for k, v in F['mods'].items()})
    print("  guessed keys:")
    for k, (val, reason) in G.items():
        print(f"    {k:16s} = {val}   # {reason}")

    print("\n=== BUILD SOURCES ===")
    mods_kept = G["modules"][0].split()
    bs = profile_guess.build_sources(exefs_virtual, romfs_virtual, mods_kept)
    for k, (val, reason) in bs.items():
        print(f"  {k:16s} = {val}   # {reason}")

    print("\n=== ROMFS STRUCTURE ===")
    romfs_node = n.node("base/romfs")
    total_files = 0
    total_bytes = 0
    top_stats = collections.defaultdict(lambda: [0, 0])
    ext_stats = collections.defaultdict(lambda: [0, 0])
    pak_files = []
    interesting_files = []
    all_files = []
    for rel, dirs, files in n.walk(romfs_node):
        for fn in files:
            fpath = f"{rel}/{fn}" if rel else fn
            node = n.find(fpath, romfs_node)
            sz, _, stored, _, codec = n.record(node)
            total_files += 1
            total_bytes += sz
            parts = fpath.split("/")
            top = "/".join(parts[:2]) if len(parts) > 2 else (parts[0] if len(parts) > 1 else "(root)")
            top_stats[top][0] += 1
            top_stats[top][1] += sz
            ext = os.path.splitext(fn)[1].lower() or "(none)"
            ext_stats[ext][0] += 1
            ext_stats[ext][1] += sz
            all_files.append((fpath, sz, stored, codec))
            if ext in (".pak", ".utoc", ".ucas"):
                pak_files.append((fpath, sz, stored, codec))
            if ext in (".nro", ".nrr", ".bk2", ".mp4", ".webm", ".bnk", ".pck", ".uproject", ".ini"):
                interesting_files.append((fpath, sz))

    print(f"  Total files: {total_files}, Total size: {total_bytes} ({total_bytes / (1<<30):.3f} GiB)")
    print("  Top-level breakdown (up to 2 levels):")
    for top, (cnt, sz) in sorted(top_stats.items(), key=lambda kv: -kv[1][1]):
        print(f"    {top:45s} {cnt:6d} files  {sz:13d} B ({sz/1048576:8.2f} MiB)")
    print("  By extension:")
    for ext, (cnt, sz) in sorted(ext_stats.items(), key=lambda kv: -kv[1][1]):
        print(f"    {ext:15s} {cnt:6d} files  {sz:13d} B ({sz/1048576:8.2f} MiB)")
    print("  .pak / .utoc / .ucas files:")
    for fpath, sz, stored, codec in sorted(pak_files):
        print(f"    {fpath:70s} {sz:13d} B ({sz/1048576:8.2f} MiB)  codec={'zstd' if codec else 'raw'}")
    if interesting_files:
        print(f"  Notable non-pak files ({len(interesting_files)}, showing first 40):")
        for fpath, sz in sorted(interesting_files)[:40]:
            print(f"    {fpath:70s} {sz:13d} B ({sz/1048576:8.2f} MiB)")

    print("\n=== UEPAK INSPECTION ===")
    # Check paks and utocs using uepak
    for fpath, sz, _, _ in sorted(pak_files):
        vpath = f"{romfs_virtual}/{fpath}"
        if fpath.endswith(".pak"):
            try:
                pk = uepak.Pak(vpath)
                print(f"  PAK {fpath}: version={pk.version}, encrypted_index={pk.encrypted}, entries={len(pk.entries)}, methods={pk.methods}")
                sample = [k for k in pk.entries if "Shader" in k or "shader" in k or "Global" in k or "Config" in k][:15]
                print(f"    sample entries (shader/config): {sample}")
            except Exception as e:
                print(f"  PAK {fpath}: error inspecting without key: {e}")
        elif fpath.endswith(".utoc"):
            try:
                toc = uepak.Toc(vpath)
                print(f"  UTOC {fpath}: ver={toc.ver}, entries={len(toc.chunks)}, methods={toc.methods}, encrypted={toc.encrypted}, mount={toc.mount!r}")
                # Check shader code library / shader code chunks
                by_type = collections.Counter()
                for cid in toc.chunks:
                    by_type[cid[11]] += 1
                print(f"    chunk types (byte 11): {dict(by_type)}")
                # Check named files in directory index if present
                if hasattr(toc, "files") and toc.files:
                    shader_named = [k for k in toc.files if "shader" in k.lower()][:20]
                    print(f"    toc.files count={len(toc.files)}, shader-named={shader_named}")
            except Exception as e:
                print(f"  UTOC {fpath}: error: {e}")

    print("\n=== DLC ADDONS SUMMARY ===")
    for p in n.packages:
        if p.kind == nup.ADDON:
            rnode = n.node(f"{p.selector}/romfs")
            files = []
            for rel, dirs, fns in n.walk(rnode):
                for fn in fns:
                    fp = f"{rel}/{fn}" if rel else fn
                    sz = n.file_size(n.find(fp, rnode))
                    files.append((fp, sz))
            tot = sum(s for _, s in files)
            print(f"  {p.selector}: {len(files)} files, {tot} B ({tot/1048576:.2f} MiB) -> {[f[0] for f in files[:5]]}")

if __name__ == "__main__":
    main()
