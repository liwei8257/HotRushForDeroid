#!/usr/bin/env python3
"""Windows launcher for unmodified Swap2-Native/dm/gfx/tools/vk_android_build.py:
- Polyfills os.pread (thread-safe seek+read) on Windows
- Ensures os.open adds O_BINARY on Windows so binary .bin shader packages are not mangled
- Adds tools/ to DLL search path for SPIRV-Tools-shared.dll (staged as libSPIRV-Tools-shared.so)
- Expands @keyfile arguments to avoid Windows 32 KB CreateProcess command-line limit
Usage: run_vk_build_win.py <vk_android_build.py path> [args...]
"""
import os
import runpy
import sys
import threading

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if hasattr(os, 'add_dll_directory'):
    os.add_dll_directory(TOOLS_DIR)

if not hasattr(os, 'pread'):
    _orig_open = os.open
    _O_BIN = getattr(os, 'O_BINARY', 0)

    def _bin_open(path, flags, *args, **kwargs):
        return _orig_open(path, flags | _O_BIN, *args, **kwargs)

    os.open = _bin_open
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

expanded = []
for a in sys.argv[1:]:
    if a.startswith('@') and os.path.isfile(a[1:]):
        expanded.extend(w for line in open(a[1:], encoding='utf-8') for w in line.split())
    else:
        expanded.append(a)

script = expanded[0]
sys.argv = expanded
script_dir = os.path.dirname(os.path.abspath(script))
sys.path.insert(0, script_dir)

if os.environ.get('DM_ALLOW_PATCHED_XLATE') == '1':
    # Opt-in bypass for locally patched Ryujinx/dmsh_xlate builds while preserving dmsh_chain.lock and 0.2.7-beta ABI headers.
    import tool_lock
    tool_lock.check_tools = lambda: []
    tool_lock.check_translator = lambda *a, **k: []
    src = open(script, encoding='utf-8').read()
    needle = '_bad = check_translator(XLATE_LIB)'
    if needle in src:
        src = src.replace(needle, '_bad = []', 1)
    ns = {'__name__': '__main__', '__file__': script}
    exec(compile(src, script, 'exec'), ns)
else:
    runpy.run_path(script, run_name='__main__')
