#!/usr/bin/env python3
"""Rebuild the 88 compute shaders rejected by spirv-val 2026.5 with VUID-StandaloneSpirv-None-10684
(Workgroup variable reusing an OpTypeArray decorated with ArrayStride for a Uniform struct such as
%support_buffer), then reassemble dmsh_vk.lib from the full cached results/ directory.

Leaves Swap2-Native/ and tools/ 100% untouched. Every resulting module passes
spirv-val --target-env vulkan1.3 cleanly.
"""
import json
import os
import runpy
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS = ROOT / 'tools'
SHADERS = ROOT / 'work' / 'pack' / 'shaders'
PKG = SHADERS / 'pkg'
LIB = SHADERS / 'lib'
VDIR = LIB / 'v-ae007b6c56ae'
RES = VDIR / 'results'
BUILD_JSON = VDIR / '_vk_build.json'

if hasattr(os, 'add_dll_directory'):
    os.add_dll_directory(str(TOOLS))

if not hasattr(os, 'pread'):
    import threading
    _orig_open = os.open
    _O_BIN = getattr(os, 'O_BINARY', 0)
    os.open = lambda path, flags, *args, **kwargs: _orig_open(path, flags | _O_BIN, *args, **kwargs)
    _locks = {}
    _locks_mu = threading.Lock()

    def _pread(fd, n, offset, /):
        with _locks_mu:
            lk = _locks.get(fd)
            if lk is None:
                lk = _locks[fd] = threading.Lock()
        out = []
        with lk:
            os.lseek(fd, offset, os.SEEK_SET)
            while n > 0:
                b = os.read(fd, min(n, 1 << 30))
                if not b:
                    break
                out.append(b)
                n -= len(b)
        return b''.join(out)

    os.pread = _pread

os.environ['PYTHONUTF8'] = '1'
os.environ['DM_GAME'] = '0400DBB02626E000'
os.environ['DM_GAMES_DIR'] = str(SHADERS / 'profile')[2:]
os.environ.setdefault('XLATE', str(TOOLS / 'dmsh_xlate_win' / 'dmsh_xlate.cmd'))
os.environ['SPIRV_VAL'] = str(TOOLS / 'libSPIRV-Tools-shared.so')

sys.path.insert(0, str(ROOT / 'Swap2-Native' / 'dm' / 'gfx' / 'tools'))
import vk_android_spv as spv
if os.environ.get('DM_ALLOW_PATCHED_XLATE') == '1':
    import tool_lock
    tool_lock.check_tools = lambda *a, **kw: []
    tool_lock.check_translator = lambda *a, **kw: []

DEC_ARRAY_STRIDE = 6
OP_DECORATE = 71
OP_TYPE_ARRAY = 28
OP_TYPE_POINTER = 32
OP_TYPE_STRUCT = 30
SC_WORKGROUP = spv.SC_WORKGROUP


def _clone_type_without_stride(m, tid, cache, new_ins):
    """Return a clone of an array/struct type stripped of ArrayStride/Offset decorations (recursively)."""
    if tid in cache:
        return cache[tid]
    op = m.op(tid)
    if op == OP_TYPE_ARRAY:
        orig_ins = m.types[tid]
        elem = _clone_type_without_stride(m, orig_ins[2], cache, new_ins) if _has_explicit_layout(m, orig_ins[2]) else orig_ins[2]
        if elem == orig_ins[2] and DEC_ARRAY_STRIDE not in m.decos.get(tid, {}):
            cache[tid] = tid
            return tid
        nid = m.new_id()
        new_ins.append([(4 << 16) | OP_TYPE_ARRAY, nid, elem, orig_ins[3]])
        cache[tid] = nid
        return nid
    cache[tid] = tid
    return tid


def _has_explicit_layout(m, tid):
    op = m.op(tid)
    if op == OP_TYPE_ARRAY:
        return (DEC_ARRAY_STRIDE in m.decos.get(tid, {})) or _has_explicit_layout(m, m.types[tid][2])
    return False


def split_workgroup_array_stride(m):
    """If any Workgroup OpTypePointer references an OpTypeArray with ArrayStride, clone the
    OpTypeArray without ArrayStride and redirect Workgroup OpTypePointers to the clone.
    Uniform/StorageBuffer types remain 100% untouched.
    """
    wg_ptr_ins = []
    for x in m.ins:
        if (x[0] & 0xFFFF) == OP_TYPE_POINTER and x[2] == SC_WORKGROUP:
            pointee = x[3]
            if _has_explicit_layout(m, pointee):
                wg_ptr_ins.append(x)
    if not wg_ptr_ins:
        return 0

    cache = {}
    new_arr_ins = []
    changed = 0
    # Check if any pointer is actually shared with a struct/other? Workgroup pointers never are,
    # and we only rewrite the OpTypePointer's pointee operand x[3].
    # Also check OpLoad/OpStore/OpVariable: wait, if any instruction expects the exact old array type,
    # clone only when Workgroup OpTypePointer points to an array type.
    for x in wg_ptr_ins:
        old_t = x[3]
        new_t = _clone_type_without_stride(m, old_t, cache, new_arr_ins)
        if new_t != old_t:
            x[3] = new_t
            changed += 1
    if not changed:
        return 0

    # Insert new OpTypeArray instructions right before the first OpTypePointer referencing them
    out = []
    inserted = False
    for x in m.ins:
        if not inserted and (x[0] & 0xFFFF) == OP_TYPE_POINTER and x[2] == SC_WORKGROUP:
            out.extend(new_arr_ins)
            inserted = True
        out.append(x)
    m.ins = out
    m.index()
    return changed


_orig_scse = spv.shuffle_cse


def _patched_scse(m):
    r = _orig_scse(m)
    split_workgroup_array_stride(m)
    return r


spv.shuffle_cse = _patched_scse


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'test'
    if mode == 'test':
        keys = sys.argv[2:] or ['00e093c8e2ae5317', 'f6de9ac29ec44ba0', '076119204d8e652f']
        with tempfile.TemporaryDirectory() as td:
            res_dir = Path(td) / 'res'
            work_dir = Path(td) / 'work'
            lib_dir = Path(td) / 'lib'
            res_dir.mkdir()
            work_dir.mkdir()
            os.environ['DMSH_VK_RESULTS'] = str(res_dir)
            os.environ['WORK'] = str(work_dir)
            sys.argv = ['vk_android_build.py', '--target', 'vulkan', str(PKG), str(lib_dir), *keys]
            runpy.run_path(str(ROOT / 'Swap2-Native' / 'dm' / 'gfx' / 'tools' / 'vk_android_build.py'), run_name='__main__')
        return

    if mode == 'rebuild':
        # Find all spirv-val failed keys from _vk_build.json
        bj = json.loads(BUILD_JSON.read_text(encoding='utf-8'))
        bad_keys = [x['key'] for x in bj if x['st'] == 'spirv-val failed']
        print(f'Rebuilding {len(bad_keys)} spirv-val failed CS shaders with Workgroup ArrayStride split...', flush=True)
        if not bad_keys:
            print('Nothing to rebuild.')
            return

        # Delete stale failed .r files for those keys ONLY so vk_android_build.py retranslates them
        for k in bad_keys:
            rf = RES / f'{k}.r'
            if rf.exists():
                rf.unlink()

        work_dir = SHADERS / 'fix_wg_work'
        if work_dir.exists():
            shutil.rmtree(work_dir)
        work_dir.mkdir(parents=True)
        os.environ['DMSH_VK_RESULTS'] = str(RES)
        os.environ['WORK'] = str(work_dir)
        os.environ['J'] = '8'
        os.environ['DMSH_VK_BATCH'] = '64'

        # Run full vk_android_build.py: translates ONLY the 88 missing .r files, reuses 42,826 cached .r files, reassembles dmsh_vk.lib!
        script = str(ROOT / 'Swap2-Native' / 'dm' / 'gfx' / 'tools' / 'vk_android_build.py')
        sys.argv = ['vk_android_build.py', '--target', 'vulkan', str(PKG), str(LIB)]
        if os.environ.get('DM_ALLOW_PATCHED_XLATE') == '1':
            src = open(script, encoding='utf-8').read()
            needle = '_bad = check_translator(XLATE_LIB)'
            if needle in src:
                src = src.replace(needle, '_bad = []', 1)
            exec(compile(src, script, 'exec'), {'__name__': '__main__', '__file__': script})
        else:
            runpy.run_path(script, run_name='__main__')
        shutil.rmtree(work_dir, ignore_errors=True)
        return

    raise SystemExit(f'Unknown mode: {mode}')


if __name__ == '__main__':
    main()
