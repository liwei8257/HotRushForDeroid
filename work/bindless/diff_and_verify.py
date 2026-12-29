import difflib
import glob
import json
import os
import sys

ROOT = r'd:\playground\swap2-hotwheels'
BDIR = os.path.join(ROOT, r'work\bindless')
HEAD = os.path.join(ROOT, 'Swap2-Native')

# 1. Compare ABI headers (v0.2.7-beta vs HEAD 173910c)
print('=== 1. ABI Header Comparison (v0.2.7-beta vs HEAD 173910c) ===')
for name, rel in [
    ('dmsh_abi.h', r'dm\gfx\nvn\dmsh_abi.h'),
    ('dmsh_abi_vk.h', r'dm\gfx\nvn\dmsh_abi_vk.h'),
    ('dmsh_chain_vk.h', r'dm\gfx\nvn\dmsh_chain_vk.h'),
]:
    old_p = os.path.join(BDIR, name.replace('.h', '_v0.2.7-beta.h'))
    new_p = os.path.join(HEAD, rel)
    old_t = open(old_p, encoding='utf-8').read()
    new_t = open(new_p, encoding='utf-8').read()
    print(f'  {name}: identical={old_t == new_t} (v0.2.7-beta={len(old_t)}B, HEAD={len(new_t)}B)')
    if old_t != new_t:
        for l in list(difflib.unified_diff(old_t.splitlines(), new_t.splitlines(), f'v0.2.7-beta/{name}', f'HEAD/{name}', n=2))[:40]:
            print('   ', l)

sys.path.insert(0, os.path.join(HEAD, r'dm\gfx\tools'))
import vk_android_delta
print('  HEAD vk_android_delta.abi_digest():', vk_android_delta.abi_digest())

# 2. Inspect 084f9881c2db1bc1 and 0b1ec715b354abbf bindings in test_aldg_bindless
print('\n=== 2. test_aldg_bindless Bindings Verification ===')
idx_p = glob.glob(os.path.join(ROOT, r'work\pack\test_aldg_bindless\lib\*\index.json'))[0]
idx = json.load(open(idx_p, encoding='utf-8'))
for k in ('084f9881c2db1bc1', '0b1ec715b354abbf'):
    sh = idx['shaders'][k]
    print(f'  {k} ({sh["source"]}): notes={sh["notes"]}')
    for b in sh['bindings']:
        print(f'    kind={b["kind"]} desc={b["desc"]} reg={b["reg"]} off={b["off"]} skind={b["skind"]} sreg={b["sreg"]} soff={b["soff"]} flags={b["flags"]} dim={b["dim"]}')

# 3. Diff BindlessElimination.cs and Utils.cs (v0.2.7-beta -> HEAD 173910c)
print('\n=== 3. Unified Diff v0.2.7-beta -> HEAD (BindlessElimination.cs + Utils.cs) ===')
patch_chunks = []
for rel, old_fn in [
    ('dm/third_party/ryujinx/src/Ryujinx.Graphics.Shader/Translation/Optimizations/BindlessElimination.cs', 'BindlessElimination_v0.2.7-beta.cs'),
    ('dm/third_party/ryujinx/src/Ryujinx.Graphics.Shader/Translation/Optimizations/Utils.cs', 'Utils_v0.2.7-beta.cs'),
]:
    old_lines = open(os.path.join(BDIR, old_fn), encoding='utf-8').read().splitlines(keepends=True)
    new_lines = open(os.path.join(HEAD, rel.replace('/', '\\')), encoding='utf-8').read().splitlines(keepends=True)
    # Normalize CRLF -> LF for clean unified diff
    old_lf = [l.replace('\r\n', '\n') for l in old_lines]
    new_lf = [l.replace('\r\n', '\n') for l in new_lines]
    diff = list(difflib.unified_diff(old_lf, new_lf, fromfile='a/' + rel, tofile='b/' + rel, n=3))
    print(f'  {rel}: diff lines = {len(diff)}')
    patch_chunks.extend(diff)

patch_text = ''.join(patch_chunks)
print('\n--- BindlessElimination.cs diff preview ---')
for l in patch_text.splitlines()[:120]:
    print(' ', l)
