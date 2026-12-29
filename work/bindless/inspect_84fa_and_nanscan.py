import zipfile, re, os, json, subprocess, struct

# 1. Check diagnostic env vars in 0.2.7-beta libnxhost.so
with zipfile.ZipFile(r'd:\playground\swap2-hotwheels\downloads\swap2-native-0.2.7-beta.apk') as z:
    so = z.read('lib/arm64-v8a/libnxhost.so')
all_dm = sorted(set(m.decode() for m in re.findall(rb'DM_[A-Z0-9_]{3,40}(?=\x00)', so)))
print('=== 0.2.7-beta diagnostic / nan / gob / deswizzle / pscan / draw env vars ===')
for s in all_dm:
    if any(k in s for k in ('NAN', 'PSCAN', 'PASSSCAN', 'GOB', 'SWIZ', 'DRAW_LOG', 'TEXINFO', 'DUMP', 'BC_', 'ASTC', 'SHAD', 'UBO')):
        print(' ', s)

# 2. Check boot8b.log for any lines mentioning 84fa5f2e55033f3b or its paired VS
log = open(r'd:\playground\swap2-hotwheels\work\device\app_logs\0400DBB02626E000-20261229-111757.log', encoding='utf-8', errors='replace').read().splitlines()
print('\n=== boot8b.log lines mentioning 84fa5f2e55033f3b or 4dd87ffbbbd7bc24 or 60ac2962f0c345b0 ===')
for i, l in enumerate(log, 1):
    if any(k in l for k in ('84fa5f2e55033f3b', '4dd87ffbbbd7bc24', '60ac2962f0c345b0')):
        print(f'  L{i}: {l[:200]}')

# 3. Extract 84fa5f2e55033f3b and 4dd87ffbbbd7bc24 from ps_game.bin / ps_global.bin and inspect their Ampere instructions!
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\gfx\tools') if 'sys' in globals() else None
import sys
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\gfx\tools')
import dmsh_ampere

def dump_code_info(key, pkg_name, rec_idx):
    data = open(os.path.join(r'd:\playground\swap2-hotwheels\work\pack\shaders\pkg', pkg_name), 'rb').read()
    offs = [m.start() for m in re.finditer(b'BTCDBTCD', data)] + [len(data)]
    rec = data[offs[rec_idx]:offs[rec_idx + 1]]
    ci = rec.find(bytes.fromhex('34127698'))
    code = rec[0x38:ci]
    ctl = rec[ci:]
    code = code[:dmsh_ampere.inst_len(ctl)]
    print(f'\n{key} ({pkg_name}#{rec_idx}): code={len(code)}B (SPH 0x80 + {(len(code)-0x80)//16} insns)')
    # Count Ampere opcodes (low 12 bits of Lo qword)
    import collections
    opcnt = collections.Counter()
    for off in range(0x80, len(code), 16):
        lo, hi = struct.unpack_from('<QQ', code, off)
        opcnt[lo & 0xfff] += 1
    print('  Top opcodes:', [(hex(k), v) for k, v in opcnt.most_common(15)])
    # Check for TEX/TLD/TLD4/TXQ/TMML/TXD opcodes (0x360..0x37f, 0xb60..0xb7f, 0xf60..0xf7f)
    tex_ops = [(off, hex(lo & 0xfff), f'{hi:016x}{lo:016x}') for off in range(0x80, len(code), 16) for lo, hi in [struct.unpack_from('<QQ', code, off)] if (lo & 0x3f0) in (0x360, 0x370)]
    print(f'  Tex insns ({len(tex_ops)}):', [(hex(o), op) for o, op, _ in tex_ops[:15]])

dump_code_info('84fa5f2e55033f3b', 'ps_game.bin', 5321)
dump_code_info('4dd87ffbbbd7bc24', 'ps_global.bin', 1345)
dump_code_info('60ac2962f0c345b0', 'ps_global.bin', 1305)
