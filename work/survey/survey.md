# Hot Wheels Infinite Rush (`0400DBB02626E000`) — NUP Survey Report

## 1. Container & Identity

- **Source `.nup`**: `C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup`
- **Title ID / Program ID**: `0400DBB02626E000`
- **Internal Project Name**: `hotwheels3` (branch `hotwheels3+rel-submission`, Milestone changelist `1909827`, build date `Dec 03 2026`, `Distribution: 1`)
- **Packages in `.nup`**:
  - `base`: `0400DBB02626E000` `v0` (`exefs=yes`, `romfs=yes`, `flags=0x0`; display version from filename: `1.0.9`)
  - 10 DLC add-ons (`addon/0400dbb02626f001` through `addon/0400dbb02626f00a`): `v0`, `exefs=no`, `romfs=yes`, **0 files / 0 B each** (empty licence entitlements).

---

## 2. ExeFS & `main.npdm` Metadata

### ExeFS Files (`base/exefs`, all stored `raw`)

| File | Size (Bytes) | Size (MiB) | Codec |
|---|---:|---:|---|
| `main` | 86,942,220 | 82.91 | raw |
| `main.npdm` | 1,828 | 0.00 | raw |
| `rtld` | 10,477 | 0.01 | raw |
| `sdk` | 7,325,246 | 6.99 | raw |
| `subsdk0` | 749,360 | 0.71 | raw |

### `main.npdm`

| Field | Value | Notes |
|---|---|---|
| `program_id` | `0400DBB02626E000` | ACI0 `+0x10` |
| `title_name` | `hotwheels3` | META `+0x20` |
| `aarch64` | `True` | META `+0x0c` flags `0x37` (`Is64BitInstruction=1`, `addr_space_type=3` = 39-bit) |
| `sys_resource` | `0x2800000` (40 MiB / 41,943,040 B) | META `+0x14` — **virtual address memory is ON** (2× Orbitals/Yoshi's 20 MiB) |
| `core_mask` | `0x3f` (cores `0..5`) | ACI0 ThreadInfo capability (Switch 2 six cores) |
| `ideal_core` | `0` | META `+0x0f` |
| `main_thread_prio` | `44` (allowed range `28..59`) | META `+0x0e` / ACI0 ThreadInfo |
| `main_stack_size` | `0x10000` (64 KiB) | META `+0x1c` |
| `version` | `0` | META `+0x18` |

---

## 3. NSO Modules

| Module | Build ID (16B / 32-hex) | `.text` | `.rodata` | `.data` | Image Size | `.bss` | `far` | Imports / Exports | Role / Components |
|---|---|---:|---:|---:|---:|---:|:---:|---:|---|
| `main` | `e23ebab4466a4e0105140f2196f75e67` | `0x0+0x7a2f400` (122.18 MiB) | `0x7a30000+0xc09b5c` (12.04 MiB) | `0x863a000+0x188e780` (24.56 MiB) | `0x9ec8780` (158.78 MiB) | `0x20d7880` (32.84 MiB) | `True` | 1,151 / 42 | Game binary (`UnrealEngine-5_7_4`, `NintendoSDK_libcurl-20_5_15`) |
| `subsdk0` | `2f1ad4154aecbb0c128030906af67685` | `0x0+0xb09d0` (0.69 MiB) | `0xb1000+0x690ec` (0.41 MiB) | `0x11b000+0x15010` (0.08 MiB) | `0x130010` (1.19 MiB) | `0xfff0` (0.06 MiB) | `False` | 353 / 1,319 | `NintendoSDK_movie-20_5_15` (same build ID as Yoshi `subsdk2`) |
| `sdk` | `820cd7d096aac448693f504400cc2375` | `0x0+0x7b6990` (7.71 MiB) | `0x7b7000+0x5eefa0` (5.93 MiB) | `0xda6000+0x62870` (0.38 MiB) | `0xe08870` (14.03 MiB) | `0x1e7790` (1.90 MiB) | `False` | 8 / 27,860 | `nnSdk-Generic_20_5_15`, `NVN-20_5_15`, `libz-20_5_15` (same build ID as Yoshi & Hyrule Warriors: AoI `sdk`) |
| `rtld` | `2672a2ebb3fd162a42916107bcd8267c` | `0x0+0x2680` (0.01 MiB) | `0x3000+0xa84` (0.00 MiB) | `0x4000+0xc008` (0.05 MiB) | `0x10008` (0.06 MiB) | `0xfff8` (0.06 MiB) | `False` | 2 / 0 | Replaced by host |

- **Loaded modules (`modules` key)**: `main subsdk0 sdk` (verified by `profile_guess.py`: `main` imports `movie::Buffer::SetNvnDev` / `SetNvnSync` from `subsdk0` and `nnSdk` / `NVN` from `sdk`).

---

## 4. SDK, Engine, Middleware & Graphics Markers

- **Nintendo SDK**: **20.5.15** built for **Switch 2 (`Ounce`)**:
  - `NintendoSdk_nnSdk-Generic_20_5_15` (`sdk`)
  - `NintendoSDK_NVN-20_5_15` (`sdk`)
  - `NintendoSDK_libz-20_5_15` (`sdk`)
  - `NintendoSDK_movie-20_5_15` (`subsdk0`)
  - `NintendoSDK_libcurl-20_5_15` (`main`)
  - `NintendoSdk_BuildTarget-64Bit` (`sdk`)
- **Unreal Engine**: **5.7.4** (`SDK MW+EpicGames+UnrealEngine-5_7_4` in `main`).
- **Graphics API**: **NVN2** (`NVN2RHI`: `Switch2/Source/Runtime/NVN2RHI/Private/NVN2Memory.cpp`, `NVN2Query.cpp`, `NVN2RenderTarget.cpp`, `nvnBootstrapLoader`, `nvnDeviceSetDepthMode` present in `main`).
  - Shader format: **`SF_GLSL_SWITCH2-SP_GLSL_SWITCH2`** (same Switch 2 NVN2 shader archive naming as Orbitals).
  - No Vulkan (`vkCreateInstance`), OpenGL/EGL (`eglGetProcAddress`), or GLSLC (`glslcCompile`) runtime compilation.
- **DLSS / NGX**:
  - UE plugin metadata (`DLSS.uplugin`, `StreamlineNGXCommon.uplugin`, `DLSSLibrary` / `DLSSMode` / `DLSSSupport` reflection strings) is present in `main` and `Manifest_UFSFiles_Switch2.txt`.
  - **No NVIDIA DLSS or CUDA `subsdk` is shipped in ExeFS**, and `main` has no `NVSDK_NGX` / `cuInit` dynamic imports (the single ASCII `NGX` match at `main+0x7860747` is incidental ARM64 instruction bytes inside `.text`).
- **Oodle**:
  - `OodleLZ_Decompress` is statically linked in `main` (14 string occurrences, e.g. `OodleLZ_Decompress not enough comp buf`).
  - Both `pakchunk0-Switch2.utoc` and `pakchunk0-Switch2.pak` use `Oodle` compression.
- **Audio Middleware**:
  - **Wwise** (`Wwise.uplugin`, `WwiseSoundEngine.uplugin`, `WwiseNiagara.uplugin`, Ounce audio sinks `AkAudiolib/Ounce/AkSink.cpp` and `AkMotionSink/Ounce/AkMotionSink.cpp`, `WwiseMultiReferenceAssetLibrary`).
  - `FMOD` / `PhysX` have only single incidental UE metadata/stat strings (`FMODStudio`, `PhysXTreeRebuildRate`), not active runtime libraries.
- **Video Middleware**:
  - `hotwheels3/Content/Movies/Intro.mp4` (15.60 MiB) decoded via `subsdk0` (`NintendoSDK_movie-20_5_15`).
  - Standard UE `BinkAudioDecoder` / `Bink.usf` engine strings exist in `main`, with **no `.bk2` files** in RomFS.
- **Online / NRO**:
  - `nro/EOSSDK-Switch2-Shipping.nro` (14.11 MiB, 537 imports, 683 exports including `EOS_Platform_Create`), registered by `.nrr/ModuleInfo-Shipping.nrr` (4,096 B).
  - `dm/tools/nro_collect.py` automatically classifies it as `refused` via `ONLINE_SDKS = {'EOS_Platform_Create': 'Epic Online Services SDK'}`, so the host plays offline with local saves.

---

## 5. RomFS Structure & `.pak` / `.utoc` / `.ucas` Files

- **Total RomFS**: **23 files**, **15,887,213,904 B (14.796 GiB)**, all stored `raw` in the `.nup`.

### Top-Level Breakdown (up to 2 levels)

| Path Prefix | Files | Size (Bytes) | Size (MiB) |
|---|---:|---:|---:|
| `hotwheels3/Content` | 10 | 15,853,182,556 | 15,118.77 |
| `nro` | 1 | 14,794,752 | 14.11 |
| `(root)` | 6 | 13,572,851 | 12.94 |
| `Engine/Content` | 3 | 5,655,550 | 5.39 |
| `.nrr` | 1 | 4,096 | 0.00 |
| `hotwheels3/Binaries` | 1 | 4,096 | 0.00 |
| `Engine/Config` | 1 | 3 | 0.00 |

### All `.pak` / `.utoc` / `.ucas` Files

| Path | Size (Bytes) | Size (MiB) | Container Details |
|---|---:|---:|---|
| `hotwheels3/Content/Paks/pakchunk0-Switch2.ucas` | 15,525,038,080 | 14,805.83 | IoStore data partition (Oodle, unencrypted) |
| `hotwheels3/Content/Paks/pakchunk0-Switch2.utoc` | 11,791,048 | 11.24 | IoStore TOC v8, unencrypted, `Oodle`, 61,569 chunks, 522,095 × 64 KiB blocks |
| `hotwheels3/Content/Paks/pakchunk0-Switch2.pak` | 295,222,264 | 281.55 | **UE 5.7 Pak version 12**, unencrypted, `Oodle`, 5,173 entries (configs/fonts/loc/AssetRegistry; no `.ushaderbytecode`, no `.uexp`) |
| `hotwheels3/Content/Paks/global.ucas` | 4,659,696 | 4.44 | IoStore global script objects |
| `hotwheels3/Content/Paks/global.utoc` | 1,058 | 0.00 | IoStore TOC v8, 1 chunk (type 5), uncompressed |

### IoStore Shader Libraries (`pakchunk0-Switch2.utoc`)

`dm/gfx/tools/uepak.py` (`uepak.Toc`) parses `pakchunk0-Switch2.utoc` cleanly and identifies **2 `IO_SHADER_LIBRARY` (type 8)** chunks and **2,799 `IO_SHADER_CODE` (type 9)** chunks:

1. `ShaderArchive-Global-SF_GLSL_SWITCH2-SP_GLSL_SWITCH2` — chunk `39897`, ID `c644ad4bfff5b29100000008`, range `(0, 258584)`
2. `ShaderArchive-hotwheels3_Chunk0-SF_GLSL_SWITCH2-SP_GLSL_SWITCH2` — chunk `44547`, ID `b2bb1490ef6064b800000008`, range `(262144, 1735940)`

> **Note for shader pipeline**: Because `pakchunk0-Switch2.pak` is **Pak version 12**, `uepak.Pak` / `uepak.unreal_paks()` currently skips it (`pak version 12, only 4 and 11 are read`). However, all `.ushaderbytecode` shader libraries live inside `pakchunk0-Switch2.utoc` (which `uepak.Toc` reads cleanly), not in the `.pak` (verified against the `.pak`'s unencrypted full directory index: 0 `.ushaderbytecode`, 0 `.uexp`). Both IoStore shader libraries require Oodle decompression via the game's own `OodleLZ_Decompress` (`DM_OODLE_JOB` / `OodleHost`).

### Other Notable RomFS Files

- `Manifest_UFSFiles_Switch2.txt` (12.94 MiB, 112,563 lines), `Manifest_NonUFSFiles_Switch2.txt` (2,300 B), `Manifest_DebugFiles_Switch2.txt` (440 B)
- `UECommandLine.txt` (`-project="../../../hotwheels3/hotwheels3.uproject"`)
- `hotwheels3/Content/AdditionalNonUFS/Build.version` (`MLChangelist: 1909827`, `Dec 03 2026`)
- `hotwheels3/Content/Movies/Intro.mp4` (15.60 MiB)
- `nro/EOSSDK-Switch2-Shipping.nro` (14.11 MiB) + `.nrr/ModuleInfo-Shipping.nrr` (4,096 B)

---

## 6. Rewriter & `0.2.7-beta` Compatibility Pre-Check

- **`sdk_patches.py`**: `sdk` build `820cd7d096aac448693f504400cc2375` is **already registered in `sdk_patches.CUTS`** (AddressRegionManager node area cut `0x3fe00000 -> 0x3e00000` at `+0x14df18` and `+0x14dfa4`).
- **`ue_malloc.py`**: **Matched** `FMallocBinned3` constructor at `main+0xac100`, call at `main+0x13570`, vtable `0x8644090`, name-getter slot `26`.
- **`ue_region.py`**: **Matched** Unreal engine region reservation at `main+0x13550` inside `nninitStartup` (`main+0x130c0`), size stored from `x1` at `main+0x1354c`.
- **`ue_cvar.py`**: Matched `rhi.SyncInterval` (`0xbd08b10`), `r.Streaming.PoolSize` (`0xbe54b60`), `r.ScreenPercentage` (`0xbf047b8`), and `r.DynamicRes.MinScreenPercentage` (`0xbe1a770`).
  - **CRITICAL (`0.2.7-beta` APK audit #8)**: `0.2.7-beta`'s `libnxhost.so` enforces `strlen(name) < 32` on `UE_CVAR:` rows in `main.fixups.tsv` (so `r.DynamicRes.MinScreenPercentage` at 32 chars will abort boot if rewritten with repo HEAD's `ue_cvar.py`), and `0.2.7-beta` has no `UE_SET` handler in `dm_game_load`. Accordingly, `work\profile\0400DBB02626E000\game.tsv` contains **no `ue_set` rows**, and `@packer` should pack with `0.2.7-beta`'s `assets/pack/tools.zip` (or filter `>=32`-char `UE_CVAR` entries).
- **Windows `DM_GAMES_DIR` note**: `dm/games/game.py` splits `DM_GAMES_DIR` on `:` (`extra_dirs()`). On Windows, `d:\playground\swap2-hotwheels\work\profile` splits into `['d', '\\playground\\swap2-hotwheels\\work\\profile']`, which resolves cleanly **only when CWD is on drive `D:`** (verified from `d:\playground`).

---

## 7. Generated External Profile

- Profile directory: `d:\playground\swap2-hotwheels\work\profile\0400DBB02626E000\`
  - `game.tsv` (Switch 2 UE5 profile modeled on Orbitals `040032B023CA4000\game.tsv`, with exact NPDM `sys_resource 0x2800000`, `core_mask 0x3f`, `ideal_core 0`, exact `build` IDs, `op_mode handheld`, `depth_mode zero`, `turnip_env TU_DEBUG=sysmem`, `gpu_timestamps segment`, `shader_groups ShaderArchive-Global-=global ShaderArchive-=game`, and no `ue_set` rows for `0.2.7-beta` compatibility)
  - `bf_want.tsv`, `pso_manifest.tsv` (standard empty companion tables; `shader_map.tsv` intentionally omitted until shader splitting populates it)
