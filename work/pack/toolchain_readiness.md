# Windows Toolchain Readiness Check (`Swap2-Native`)

Verified on Windows 11 (AMD64), PowerShell 5.1, Python 3.12.14 (`.venv`), `.NET 10.0.11`.

## 1. Shader Translator (`dmsh_xlate.dll`) & `tool_lock.py`
- `dotnet dm/gfx/tools/dmsh_xlate_bin/dmsh_xlate.dll --source-sha` runs cleanly on Windows and prints `6ac9f3954f930beb` (exit 0), matching `dmsh_chain.lock` (`xlate_source = 6ac9f3954f930beb`) and `dmsh_chain.xlate_source_sha()`.
- **Windows caveat**: `tool_lock.py` and `vk_android_build.py` default `XLATE` to `dm/gfx/tools/dmsh_xlate_bin/dmsh_xlate` (a macOS apphost binary). Also, `dmsh_chain.py` derives `XLATE_DIR` from `dirname(XLATE)`, so `check_translator()` hashes the 3 DLLs (`dmsh_xlate.dll`, `Ryujinx.Graphics.Shader.dll`, `Ryujinx.Common.dll`) in that same directory.
- **Staged workaround** (without editing `Swap2-Native/`): Copied `dmsh_xlate_bin` into `d:\playground\swap2-hotwheels\tools\dmsh_xlate_win\` with `dmsh_xlate.cmd` invoking `"C:\Program Files\dotnet\dotnet.exe" "%~dp0dmsh_xlate.dll" %*`. Verified with `XLATE=d:\playground\swap2-hotwheels\tools\dmsh_xlate_win\dmsh_xlate.cmd` that all `check_translator` checks pass (`emb ok: True`, `inputs ok: True`, all 3 DLL SHA-16s match `dmsh_chain.lock`).

## 2. SPIR-V Validator (`spirv-val.exe`)
- Staged official `conda-forge/win-64` `spirv-tools 2026.5` (`spirv-val.exe` + `SPIRV-Tools*.dll`) into `d:\playground\swap2-hotwheels\tools\`.
- Verified `d:\playground\swap2-hotwheels\tools\spirv-val.exe --version` -> `SPIRV-Tools 2026.5 2026.5, 0` (Vulkan 1.3 & 1.4 supported, exit 0).
- **Windows caveat in `vk_android_build.py`**:
  1. `spirv_validator()` uses `tempfile.NamedTemporaryFile(suffix='.spv', ...)` and launches `spirv-val` while `f` is still open. On Windows, a child process cannot read an open `NamedTemporaryFile` (`The process cannot access the file because it is being used by another process`).
  2. `is_lib(path)` only checks `.so`/`.dylib` (not `.dll`), so `SPIRV-Tools-shared.dll` is not auto-selected via ctypes.
  3. If PC-side `vk_android_build.py` is run on Windows without modifying `Swap2-Native/`, a small wrapper in `d:\playground\swap2-hotwheels\tools\` can monkey-patch `spirv_validator` (or `NamedTemporaryFile`) in memory before `runpy.run_path`.

## 3. `scripts/pack_android.py`, `dm/tools/patch_nso.py`, `dm/games/game.py` on Windows
- **`.nup` reader (`nup.py` / `romfs.py` / `pack_dump.py`)**: Already Windows-aware (`O_BINARY`, lock-based `pread`, `/` normalization in `nup.split`). Dry-tested `pack_dump.scan` + `selected_program` on the target `.nup`:
  - `app = 0400DBB02626E000`, `ver = 0`, `10` DLCs.
  - `romfs.relative_to(top).as_posix()` = `HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup:base/romfs`.
- **CRITICAL Windows caveat #1 (`dm/games/game.py` `DM_GAMES_DIR`)**:
  - `game.py:41` splits `DM_GAMES_DIR` on `':'` (macOS/Linux `pathsep`), whereas `patch_nso.py:86` and `rewrite_reuse.py:47` split on `os.pathsep` (`';'` on Windows).
  - Setting `DM_GAMES_DIR=d:\playground\swap2-hotwheels\work\profile` splits on `':'` into `['d', '\\playground\\swap2-hotwheels\\work\\profile']` (only works by accident if CWD is on `D:`).
  - **Clean workaround**: Run with CWD `d:\playground\swap2-hotwheels` and pass `DM_GAMES_DIR=\playground\swap2-hotwheels\work\profile` (no `:` and no `;`), which works identically in `game.py`, `patch_nso.py`, and `rewrite_reuse.py`.
- **CRITICAL Windows caveat #2 (`patch_nso.py` `fork_pool`)**:
  - `patch_nso.py:681` calls `signal.pthread_sigmask` and `multiprocessing.get_context('fork')`, neither of which exists on Windows.
  - `pack_android.py` without `--in-process` forces `DM_REWRITE_J = os.cpu_count() // len(srcs)`, which is `> 1` on Windows and triggers `fork_pool` -> crash.
  - **Clean workaround**: Pass `--in-process` to `pack_android.py`, which runs `patch_nso.py` with `DM_REWRITE_J=1` (bypassing `fork_pool` completely via `if WORKERS < 2: return [fn(*job) for job in jobs]`).
- **Minor Windows caveat #3 (`pack_android.py:682` `tmp.rename`)**:
  - `tmp.rename(out / 'pack.tsv')` raises `FileExistsError` on Windows if `pack.tsv` already exists (rerun into an existing output dir). Always remove an existing `pack.tsv` (or clean `out`) before rerunning `pack_android.py` on Windows.
- **Minor Windows caveat #4 (CRLF vs LF)**:
  - `pack.tsv` and `patch_nso.py` TSV outputs use default text mode (CRLF on Windows), whereas `game_profile.tsv` uses explicit `newline='\n'`. Verified `Pack.java` (`Files.readAllLines`) and `dm/host/loader.c` (`sscanf`) both tolerate CRLF; `PYTHONUTF8=1` must be set so zh-CN Windows (CP936) writes UTF-8.
- **UE5 shader Oodle/AES caveats (`uepak.py`)**:
  - `uepak.py:aes_decrypt` uses macOS `libSystem.B.dylib` (`CCCrypt`), and `OodleHost` / `shader_split.py:oodle` require a Mac host binary (`DM_OODLE_HOST`) running `hle_oodle.c` to decode Oodle-compressed shaders. Waiting on `@ue5-config` for exact shader format & compression findings.

## 4. `0.2.7-beta` APK `assets/pack/tools.zip` Alignment (per `@verifier` #8)
- Extracted `assets/pack/tools.zip` (968 files) from `downloads/swap2-native-0.2.7-beta.apk` into `d:\playground\swap2-hotwheels\tools\apk-0.2.7-tools\`.
- Verified contents match `0.2.7-beta` `libnxhost.so` exactly:
  - `dm/tools/ue_cvar.py`: 5 safe `NAMES` (`t.MaxFPS`, `rhi.SyncInterval`, `nvn.SyncInterval`, `r.Streaming.PoolSize`, `Project.FrameRateLimit`) — avoids the `>= 32`-char `UE_CVAR:` fatal crash in `0.2.7-beta` `libnxhost.so`.
  - `dm/gfx/nvn/dmsh_chain_vk.h`: `DMSH_VK_CHAIN = "ae007b6c56ae"`, `DMSH_VK_ABI = "7e14cf450ab9"` (same ABI as repo HEAD `56169c5a249b`, so a repo-HEAD shader library is ABI-playable, while code rewrite with `apk-0.2.7-tools` produces exact `*.android.key` matches for `0.2.7-beta` `PackCheck.code`).
  - `scripts/pack_android.py` + `dm/tools/patch_nso.py` + `dm/games/game.py`: will be used for Phase 2 code rewrite (`--in-process --no-shaders`) while keeping `Swap2-Native/` untouched.
