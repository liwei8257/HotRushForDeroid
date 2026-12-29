import json
import mmap
import os
import re
import struct
import subprocess
import sys

ROOT = r'd:\playground\swap2-hotwheels'
PKG = os.path.join(ROOT, r'work\pack\shaders\pkg')
XLATE = os.path.join(ROOT, r'tools\dmsh_xlate_win\dmsh_xlate.cmd')
OUT = os.path.join(ROOT, r'work\bindless\out')
os.makedirs(OUT, exist_ok=True)

sys.path.insert(0, os.path.join(ROOT, r'Swap2-Native\dm\gfx\tools'))
import dmsh_ampere

def load_record(pkg_name, rec_idx):
    path = os.path.join(PKG, pkg_name)
    data = open(path, 'rb').read()
    offs = [m.start() for m in re.finditer(b'BTCDBTCD', data)] + [len(data)]
    return data[offs[rec_idx]:offs[rec_idx + 1]]

def make_job(key, pkg_name, rec_idx):
    rec = load_record(pkg_name, rec_idx)
    ci = rec.find(bytes.fromhex('34127698'))
    code = rec[0x38:ci]
    ctl = rec[ci:]
    stage = pkg_name[:2]
    c1 = dmsh_ampere.c1_segment(ctl, code)
    code = code[:dmsh_ampere.inst_len(ctl)]
    cp = os.path.join(OUT, key + '.bin')
    open(cp, 'wb').write(code)
    j = {
        'key': key,
        'stage': stage,
        'code': cp,
        'arch': 'sm86',
        'tex': {}, 'img': {}, 'attr': {}, 'fout': {},
        'c1': c1.hex(),
        'debug': True,
        'reduced': True,
        'subgroup_size': 64,
        'ssbo_align': 64,
        'gs_passthrough': False,
        'offset_gather_only': True,
        'nonuniform_index': True,
        'image_atomic_int64': True,
    }
    if stage == 'cs':
        j['nvn2_cs'] = [ctl[0xb1], ctl[0xb2], ctl[0xb3], struct.unpack_from('<H', ctl, 0xba)[0], *(ctl[0xa9 + k] * 4 for k in range(8))]
        lmem = dmsh_ampere.compute_local_memory(ctl)
        if lmem:
            j['lmem'] = lmem
        j['local'] = list(struct.unpack_from('<3I', ctl, 0x58))
        j['shared'] = struct.unpack_from('<I', ctl, 0x60)[0]
    return j, code, ctl

targets = [
    ('084f9881c2db1bc1', 'cs_global.bin', 2889),
    ('0b1ec715b354abbf', 'cs_global.bin', 2880),
    ('a3a79297688adcb4', 'cs_global.bin', 2881),
]
jobs = []
for key, pkg_name, idx in targets:
    j, code, ctl = make_job(key, pkg_name, idx)
    print(f'{key} ({pkg_name}#{idx}): code={len(code)}B ({len(code)//16} insns), nvn2_cs={j.get("nvn2_cs")}, local={j.get("local")}')
    jobs.append(j)

jp = os.path.join(OUT, 'job.json')
open(jp, 'w', encoding='utf-8').write(json.dumps(jobs, indent=2))
r = subprocess.run([XLATE, jp, OUT], capture_output=True, text=True)
print('xlate rc=', r.returncode, 'stdout=', r.stdout.strip(), 'stderr=', r.stderr.strip())
for key, _, _ in targets:
    res = json.load(open(os.path.join(OUT, key + '.res.json'), encoding='utf-8'))
    print(f'\n=== {key} res.json ===')
    print('  notes:', res['notes'])
    print('  cbufs:', res['cbufs'])
    print('  textures:', res['textures'])
    print('  images:', res['images'])
