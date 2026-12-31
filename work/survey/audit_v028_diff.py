#!/usr/bin/env python3
"""Workstream 2: Static audit of Swap2-Native v0.2.7-beta vs v0.2.8-beta via GitHub API."""
import json
import urllib.request
import urllib.error

HEADERS = {"User-Agent": "HotRushForDeroid-audit/1.0", "Accept": "application/vnd.github+json"}
REPO = "mamcjr/Swap2-Native"
BASE_TAG = "v0.2.7-beta"
HEAD_TAG = "v0.2.8-beta"

def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))

def fetch_raw(path, ref=HEAD_TAG):
    url = f"https://raw.githubusercontent.com/{REPO}/{ref}/{path}"
    req = urllib.request.Request(url, headers={"User-Agent": "HotRushForDeroid-audit/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")

def main():
    # 1. Release notes
    rel = fetch_json(f"https://api.github.com/repos/{REPO}/releases/tags/{HEAD_TAG}")
    print(f"=== RELEASE {rel['tag_name']} ({rel['published_at']}) target={rel['target_commitish']} ===")
    print(rel.get("body", "")[:3000])

    # 2. Compare v0.2.7-beta...v0.2.8-beta
    cmp_data = fetch_json(f"https://api.github.com/repos/{REPO}/compare/{BASE_TAG}...{HEAD_TAG}")
    commits = cmp_data.get("commits", [])
    files = cmp_data.get("files", [])
    print(f"\n=== COMPARE {BASE_TAG}...{HEAD_TAG}: {cmp_data.get('ahead_by')} ahead, {len(commits)} commits, {len(files)} files ===")

    print("\n--- COMMITS ---")
    for c in commits:
        sha = c["sha"][:8]
        msg = c["commit"]["message"].splitlines()[0]
        print(f"  {sha}  {msg}")

    print("\n--- CHANGED FILES (relevant to Hot Wheels / vk / shaders / tools / hle) ---")
    key_kws = ("vk_android", "dmsh", "shader", "ue_malloc", "ue_cvar", "hle_fs", "hle_nvn", "ryujinx", "bindless", "shuffle", "pack", "nso", "android/SHADERS", "dm/gfx/nvn")
    for f in files:
        fn = f["filename"]
        if any(k in fn for k in key_kws) or f["changes"] >= 50:
            print(f"  {f['status']:8s} +{f['additions']:<4d} -{f['deletions']:<4d}  {fn}")

    # 3. Check specific critical patches in compare response!
    print("\n=== TARGETED PATCH CHECKS ===")
    for f in files:
        fn = f["filename"]
        patch = f.get("patch", "")
        if not patch:
            continue
        for kw in ("NCHUNK", "g_chunk_d0", "DM_VK_JOIN", "GetCacheStorageMax", "bw != 1", "vka_mipcopy", "shuffle_halves", "SHADER_CODE", "9a3aedfd", "ae007b6c", "t.MaxFPS", "MinScreenPercentage", "ArrayStride", "ALdg", "LOP3"):
            if kw in patch:
                print(f"  [HIT '{kw}'] in {fn}")

    # 4. Fetch key v0.2.8-beta files to inspect exact code
    def inspect_snippet(path, needle, ctx=12):
        try:
            txt = fetch_raw(path, HEAD_TAG)
        except Exception as e:
            print(f"\n[FETCH ERR] {path}: {e}")
            return
        lines = txt.splitlines()
        hits = [i for i, l in enumerate(lines) if needle in l]
        print(f"\n=== {HEAD_TAG}:{path} (needle={needle!r}, {len(hits)} hits) ===")
        for h in hits[:4]:
            s = max(0, h - ctx // 2)
            e = min(len(lines), h + ctx)
            for idx in range(s, e):
                mark = ">>" if idx == h else "  "
                print(f"  {mark} {idx+1:4d}: {lines[idx]}")
            print("  ---")

    inspect_snippet("dm/gfx/vk_android/vka_exec.c", "g_chunk_d0", 16)
    inspect_snippet("dm/gfx/vk_android/vka_exec.c", "NCHUNK", 12)
    inspect_snippet("dm/gfx/vk_android/vka_draw.c", "DM_VK_JOIN", 18)
    inspect_snippet("dm/gfx/vk_android/vka_mipcopy.h", "bw", 12)
    inspect_snippet("dm/host/hle_fs.c", "GetCacheStorageMax", 10)
    inspect_snippet("dm/tools/ue_cvar.py", "NAMES", 20)
    inspect_snippet("dm/tools/ue_malloc.py", "FMallocBinned3", 14)

    # Save exact patches of ue_cvar.py / ue_malloc.py / hle_fs.c / vka_exec.c (truncated per file)
    print("\n=== FULL PATCH SNIPPETS FOR KEY FILES ===")
    for target in ("dm/tools/ue_malloc.py", "dm/tools/ue_cvar.py", "dm/host/hle_fs.c", "dm/gfx/vk_android/vka_mipcopy.h"):
        for f in files:
            if f["filename"] == target:
                print(f"\n--- DIFF {target} ---")
                print(f.get("patch", "(no patch)")[:2500])

    # Check if DMSH_VK_ABI / DMSH_VK_CHAIN changed in dm/gfx/vk_android or dmsh
    print("\n=== CHECKING SHADER ABI/CHAIN FILES IN DIFF ===")
    for f in files:
        if any(x in f["filename"] for x in ("abi", "chain", "dmsh", "xlate", "vka_sh")):
            print(f"\n--- {f['filename']} (+{f['additions']}/-{f['deletions']}) ---")
            p = f.get("patch", "")
            print(p[:1500])

if __name__ == "__main__":
    main()
