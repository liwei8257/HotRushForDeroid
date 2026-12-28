#!/usr/bin/env python3
"""Sharded multi-process driver for unmodified vk_android_build.py on Windows.
Bypasses CPython GIL bottleneck in vk_android_spv.py by running N independent Python processes
on disjoint shader key shards into isolated DMSH_VK_RESULTS directories, merging .r files into
the canonical results/ folder, then running one final full vk_android_build.py to assemble
dmsh_vk.lib, index.json, inputs.tsv, _vk_build.json, and vk_delta.tsv.
"""
import collections
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = str(ROOT / r'.venv\Scripts\python.exe')
RUNNER = str(ROOT / r'tools\run_vk_build_win.py')
VK_BUILD = str(ROOT / r'Swap2-Native\dm\gfx\tools\vk_android_build.py')
CHAIN_H = ROOT / r'Swap2-Native\dm\gfx\nvn\dmsh_chain_vk.h'
SHADERS = ROOT / r'work\pack\shaders'
PKG = SHADERS / 'pkg'
LIB = SHADERS / 'lib'


def detect_vk_chain():
    text = CHAIN_H.read_text(encoding='utf-8')
    m = re.search(r'#define\s+DMSH_VK_CHAIN\s+"([0-9a-fA-F]+)"', text)
    if not m:
        raise RuntimeError(f'Could not parse DMSH_VK_CHAIN from {CHAIN_H}')
    return m.group(1)


def driveless_path(p: Path) -> str:
    # dm/games/game.py splits DM_GAMES_DIR on ':', so strip drive letter on Windows (requires CWD on same drive as ROOT)
    s = str(p.resolve())
    if len(s) >= 2 and s[1] == ':':
        return s[2:]
    return s


VK_CHAIN = detect_vk_chain()
VDIR = LIB / f'v-{VK_CHAIN}'
RES = VDIR / 'results'
SHARDS = SHADERS / 'shards'
N_WORKERS = 8
THREADS_PER_WORKER = 3

BASE_ENV = {
    **os.environ,
    'PYTHONUTF8': '1',
    'DM_GAME': '0400DBB02626E000',
    'DM_GAMES_DIR': driveless_path(SHADERS / 'profile'),
    'XLATE': os.environ.get('XLATE') or str(ROOT / r'tools\dmsh_xlate_win\dmsh_xlate.cmd'),
    'DM_ALLOW_PATCHED_XLATE': os.environ.get('DM_ALLOW_PATCHED_XLATE', '0'),
    'SPIRV_VAL': str(ROOT / r'tools\libSPIRV-Tools-shared.so'),
    'J': str(THREADS_PER_WORKER),
    'DMSH_VK_BATCH': '64',
}


def load_keys():
    non_vs, vs = [], []
    for line in (SHADERS / 'shader_map.tsv').read_text(encoding='utf-8').splitlines():
        c = line.split('\t')
        if len(c) > 4 and c[0].endswith('.bin'):
            (vs if c[2] == 'vertex' else non_vs).append(c[3])
    return non_vs, vs


def load_pair_ps():
    ps = set()
    for line in (SHADERS / 'shader_pairs.tsv').read_text(encoding='utf-8').splitlines():
        if line.startswith('# cover:'):
            ps.update(line.split()[2:])
        elif line and not line.startswith('#'):
            c = line.split('\t')
            if len(c) >= 2:
                ps.add(c[1])
    return ps


def run_pass(label, keys, preload_ps=()):
    RES.mkdir(parents=True, exist_ok=True)
    have = {p.stem for p in RES.glob('*.r')}
    todo = [k for k in keys if k not in have]
    if not todo:
        print(f'[{label}] all {len(keys)} already cached', flush=True)
        return
    t0 = time.monotonic()
    buckets = [todo[i::N_WORKERS] for i in range(N_WORKERS)]
    buckets = [b for b in buckets if b]
    print(f'[{label}] launching {len(buckets)} workers for {len(todo)} remaining shaders (of {len(keys)})', flush=True)
    procs = []
    for i, b in enumerate(buckets):
        sdir = SHARDS / f'{label}_{i}'
        if sdir.exists():
            shutil.rmtree(sdir)
        sres = sdir / 'results'
        swork = sdir / 'work'
        scache = sdir / 'cache'
        sres.mkdir(parents=True)
        swork.mkdir(parents=True)
        for pk in preload_ps:
            src = RES / f'{pk}.r'
            if src.is_file():
                shutil.copyfile(src, sres / f'{pk}.r')
        kfile = sdir / 'keys.txt'
        kfile.write_text('\n'.join(b) + '\n', encoding='utf-8')
        log = open(sdir / 'build.log', 'w', encoding='utf-8')
        env = {**BASE_ENV, 'DMSH_VK_RESULTS': str(sres), 'WORK': str(swork)}
        p = subprocess.Popen(
            [PY, RUNNER, VK_BUILD, '--target', 'vulkan', str(PKG), str(scache), f'@{kfile}'],
            cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT
        )
        procs.append((i, p, log, sres, sdir))

    # Wait and report progress periodically
    failed = []
    while True:
        alive = sum(1 for _, p, *_ in procs if p.poll() is None)
        done_now = sum(len(list(sres.glob('*.r'))) - len(preload_ps) for _, _, _, sres, _ in procs)
        dt = time.monotonic() - t0
        rate = done_now / dt if dt > 0 else 0
        print(f'[{label}] {done_now}/{len(todo)} ({rate:.1f}/s, {alive} workers alive, {dt:.0f}s)', flush=True)
        if alive == 0:
            break
        time.sleep(15)

    for i, p, log, sres, sdir in procs:
        log.close()
        if p.returncode != 0:
            tail = (sdir / 'build.log').read_text(encoding='utf-8', errors='replace').splitlines()[-15:]
            failed.append((i, p.returncode, '\n'.join(tail)))
        # Merge every finished .r file into canonical RES
        for rf in sres.glob('*.r'):
            if rf.stem in preload_ps:
                continue
            dst = RES / rf.name
            if not dst.exists():
                os.replace(rf, dst)
    if failed:
        for i, rc, tail in failed:
            print(f'[RED] shard {label}_{i} exited {rc}:\n{tail}', flush=True)
        sys.exit(1)
    print(f'[{label}] finished {len(todo)} shaders in {time.monotonic() - t0:.1f}s', flush=True)


def main():
    t_all = time.monotonic()
    non_vs, vs = load_keys()
    pair_ps = load_pair_ps()
    print(f'Total keys: {len(non_vs)} non-VS + {len(vs)} VS = {len(non_vs) + len(vs)}; pair PS cover: {len(pair_ps)}', flush=True)
    run_pass('nonvs', non_vs)
    run_pass('vs', vs, preload_ps=pair_ps)

    print('[assemble] running canonical vk_android_build.py from cached results...', flush=True)
    env = {**BASE_ENV, 'J': '16', 'WORK': str(SHADERS / 'build_work')}
    (SHADERS / 'build_work').mkdir(parents=True, exist_ok=True)
    r = subprocess.run(
        [PY, RUNNER, VK_BUILD, '--target', 'vulkan', str(PKG), str(LIB)],
        cwd=str(ROOT), env=env
    )
    if r.returncode != 0:
        sys.exit(r.returncode)
    shutil.rmtree(SHARDS, ignore_errors=True)
    print(f'ALL DONE in {time.monotonic() - t_all:.1f}s', flush=True)


if __name__ == '__main__':
    main()
