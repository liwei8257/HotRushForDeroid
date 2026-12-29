# HotRushForDeroid

> **Session Handoff / 接力手册**: See [**`HANDOFF.md`**](HANDOFF.md) (full `boot1`–`boot15` log) and [**`AGENT_HANDOFF_Y900.md`**](AGENT_HANDOFF_Y900.md) (zero-repeat **Lenovo Legion Y900 13" 16 GB** testing runbook).

Android bring-up profile, patches, UE5 configuration presets, Windows build helpers, and deployment scripts for running **Hot Wheels Infinite Rush** on Android via **Swap2-Native `0.2.7-beta`** and **Swap2-Turnip**.

> **Legal / Content Notice:** This repository contains **zero** copyrighted game assets, `.nup` dumps, extracted game `.ini`/`.pak`/`.ucas`/`.utoc` files, translated shader binaries, APKs, or encryption keys. You must supply your own legally dumped `.nup` and official Swap2-Native / Swap2-Turnip releases.

---

## Target Title & Runtime Stack

| Property | Value |
|---|---|
| **Title** | Hot Wheels Infinite Rush |
| **Title ID / Program ID** | `0400DBB02626E000` |
| **Platform / Build** | Nintendo Switch 2, Base `v0` (`1.0.9`, Milestone CL `1909827`) |
| **Engine / SDK** | Unreal Engine `5.7.4` (`SF_GLSL_SWITCH2-SP_GLSL_SWITCH2`), Switch 2 SDK `20.5.15`, NVN2 |
| **Modules** | `main`, `subsdk0` (`NintendoSDK_movie`), `sdk` |
| **Android Host** | `Swap2-Native 0.2.7-beta` (`com.swap2native`, Vulkan chain `ae007b6c56ae`, ABI `7e14cf450ab9`) |
| **GPU Driver** | `Swap2-Turnip` (Mesa Turnip for Adreno 740 / Snapdragon 8 Gen 2+) |
| **Verified Bring-Up** | Samsung Galaxy S23 (`SM-S911U`, Snapdragon 8 Gen 2, 8 GB RAM, Android 15) — **boot15** achieved **100%-lossless 3D Open World `28.8–29.1 FPS` (`GPU p50 = 32.08–32.20 ms`, `p95 = 34.48 ms`)**, Garage **`30.0 FPS` (`GPU p50 = 19.97 ms`)**, **`SoC 64.5°C` (`-19.6°C`, zero thermal throttling)**, **120+ s zero OOM** (`RSS 1,038 MB`, `649–746 MiB` free, `pools 762 MiB`), **zero rainbow blocks & zero dark road band** (`42,914 / 42,919` shaders validated via `spirv-val --target-env vulkan1.3`; ready for 16 GB **Lenovo Legion Y900** Open-World 5-minute acceptance test) |

---

## Repository Layout

```text
.
├── tools/
│   ├── run_vk_build_win.py              # Windows shim (os.pread/O_BINARY/@keyfile) for Swap2-Native vk_android_build.py
│   └── build_shaders_parallel.py        # Multi-process parallel Vulkan SPIR-V shader builder for Windows
└── work/
    ├── profile/0400DBB02626E000/
    │   ├── game.tsv                     # External Swap2-Native 0.2.7-beta game profile (0 UE_SET rows)
    │   ├── patches.py                   # Build-specific AArch64 cuts (UE 5.7.4 FMallocBinned3 globals + nn::fs::GetCacheStorageMax PLT stub)
    │   ├── bf_want.tsv                  # Buffer-feedback manifest
    │   └── pso_manifest.tsv             # PSO manifest
    ├── survey/
    │   ├── survey.md                    # Binary survey of NPDM, NSOs, RomFS, IoStore, and DLC entitlements
    │   └── inspect_*.py / disasm_crash.py  # Inspection & crash disassembly helpers
    ├── ue5-config/
    │   ├── analysis.md                  # UE 5.7.4 Switch 2 config, memory pool, and Swap2-Native env switch audit
    │   ├── extract_all.py               # Extract Switch 2 .ini configs locally from your own .nup (output gitignored)
    │   ├── build_overlay_paks.py        # Build UE5 Pak v12 _P.pak RomFS overlays locally (output gitignored)
    │   ├── inspect_pak_v12.py / inspect_romfs.py
    │   └── presets/
    │       ├── 8gen2-8gb-bringup.ini            # 720p30 / 768 MB streaming pool preset for 8 GB phones (e.g. Galaxy S23)
    │       ├── y900-16gb-1080p30.ini            # 1080p30 preset for 16 GB devices
    │       ├── Switch2Engine-offline-no-eos.ini # Offline / no-EOS engine config reference
    │       └── env-0400DBB02626E000.txt         # Per-game Swap2-Native DM_* environment template
    ├── pack/
    │   ├── toolchain_readiness.md       # Windows shader & code-rewriting toolchain notes
    │   └── pack_summary.md              # Code rewrite & 42,914-shader Vulkan library build metrics
    ├── device/
    │   ├── device_info.txt              # Reference validation device hardware/driver summary (Galaxy S23)
    │   └── env-0400DBB02626E000.txt     # Active on-device env configuration used for 8 GB bring-up
    └── verify/
        ├── deploy_to_phone.ps1          # PowerShell 5.1 ADB deployment & logcat capture helper
        └── verification_report.md       # End-to-end binary audit, crash-fix verification, and live boot report
```

---

## Quick Setup

### 1. Prerequisites (User-Supplied, Never Committed)

Place your local dependencies in the gitignored folders below:
- **Game dump**: Your legally dumped `HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup` (e.g. in `game/` or referenced via `-NupPath`).
- **Swap2-Native**: Clone `Swap2-Native` into `Swap2-Native/` and download `swap2-native-0.2.7-beta.apk` + `Swap2-Turnip` `.zip` into `downloads/`.
- **Toolchain (Windows)**: Python 3.12 (`.venv/` with `pyooz` for Oodle Mermaid shader archive decoding), `.NET 10` runtime + `dmsh_xlate` (`tools/dmsh_xlate_win/`), `spirv-val.exe` (`tools/`), and `0.2.7-beta` `assets/pack/tools.zip` extracted to `tools/apk-0.2.7-tools/`. See [`work/pack/toolchain_readiness.md`](work/pack/toolchain_readiness.md) for details.

### 2. Build the Android Pack & Shaders (PC)

1. Copy/point `DM_GAMES_DIR` at `work/profile/` (containing `0400DBB02626E000/game.tsv` and `patches.py`).
2. Run `0.2.7-beta`'s `pack_android.py --in-process --no-shaders` against your `.nup` to generate `work/pack/android-pack/` (avoids the `0.2.7-beta` 32-byte `UE_CVAR` name limit and keeps `0` `UE_SET` rows).
3. Decode and split the IoStore Switch 2 shader archives (`ShaderArchive-Global` + `ShaderArchive-hotwheels3_Chunk0`), translate with `tools/build_shaders_parallel.py`, stamp the header for `0.2.7-beta` (`vk_chain=ae007b6c56ae`), and verify with `vk_android_build.py --check`. See [`work/pack/pack_summary.md`](work/pack/pack_summary.md).

### 3. Build a UE5 `_P.pak` Config Overlay (Required for Offline / 8 GB Bring-Up)

Stock Switch 2 UE5 settings allocate a 2,500 MB texture streaming pool (OOM on 8 GB phones) and enable `OnlineSubsystemMilestoneEOS` (which dereferences `NULL` offline when pressing Start). Build the Pak v12 + companion IoStore v8 overlay (`pakchunk0-Switch2_P.{pak,utoc,ucas}`) locally into the gitignored `work/ue5-config/overlays/` directory:

```powershell
python work/ue5-config/build_overlay_paks.py
```

*(UE 5.7.4's `FSwitch2ChunkInstall` filters paks against `rom:/__chunks` (`{0}`) and `FPakPlatformFile::Mount` requires a companion `.utoc` when `GUseIoStore=1`, so `build_overlay_paks.py` emits `pakchunk0-Switch2_P.pak` alongside an empty 144-byte `pakchunk0-Switch2_P.utoc` and 16-byte `pakchunk0-Switch2_P.ucas`.)*

### 4. Deploy to Android via ADB

Use [`work/verify/deploy_to_phone.ps1`](work/verify/deploy_to_phone.ps1) (PowerShell 5.1 compatible; supports `-DryRun`):

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File work\verify\deploy_to_phone.ps1 `
  -Serial <DEVICE_SERIAL> `
  -NupPath "<PATH_TO_YOUR_DUMP.nup>" `
  -PushPack -PushOverlay -OverlayPreset 8gen2-8gb -PushEnv -GrantAllFilesAccess
```

*(Add `-PushNup` on first deploy if the `.nup` is not already in `/sdcard/Switch2/Games/`.)*

Then on the device:
1. Open **Swap2-Native** → **Settings → GPU driver → Install** → select your **Swap2-Turnip** `.zip`.
2. **Home → Add game** → select `/sdcard/Switch2/Games/` (the launcher loads `/sdcard/Switch2/profiles/0400DBB02626E000/game.tsv` and auto-adopts `android-pack/` as **Ready**).
3. Capture live logs from PC while launching:
   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File work\verify\deploy_to_phone.ps1 -Serial <DEVICE_SERIAL> -Logcat
   ```

---

## Key Technical Notes

- **`0.2.7-beta` Compatibility**: `libnxhost.so` enforces a `< 32`-byte `UE_CVAR` name limit, does not parse `UE_SET` rows, and requires `shaders/v-ae007b6c56ae/dmsh_vk.lib`.
- **Four Bring-Up Patches (`work/profile/0400DBB02626E000/patches.py`)**:
  1. **UE 5.7.4 `FMallocBinned3` fixed-malloc globals**: Initializes `main+0xa3188f8` and `GFixedMallocLocationPtr` before `ue_malloc.py`'s `OBS_UE_MALLOC` hook.
  2. **`nn::fs::GetCacheStorageMax` PLT stub**: Returns `(0, 0, ResultSuccess)` in place to avoid unhooked `sdk` dereferencing `NULL` from `nn::am::GetApplicationFunctions()`.
  3. **`NVN2RHI CopySharedMips` CPU-tail-copy cave (`main+0x141a980 -> 0xac200..0xac4e0`)**: Copies shared packaged 2D BC mip tails via CPU `memcpy` instead of `nvnCommandBufferCopyTextureToTexture`, preventing `0.2.7-beta` from setting `im->gpu_owned=1` and dropping streamed fine mips (eliminates 100% of 3D rainbow-block texture corruption).
  4. **`Cut #4` Pure-Texture NVN2 Pool Separation (`0xac4e0..0xac588`, 100% lossless)**: Routes non-compressible textures to `Type 0` (`flags=0x24`, no `SHADER_CODE`), updates `Type 1` compressible RTs `0xa1 -> 0xa4`, and skips unused `nvnMemoryPoolGetBufferAddress` for `pool_type < 2` — cuts placed DMA-BUF pools by **`-777 MiB`** (`1,547 -> 770–784 MiB`) and enables `481.9 MiB` of texture file-backing (`main.patched.bin` SHA-256 `81D6EC1950...`).
- **Shader Translator & ABI Fixes (`tools/patches/` + `work/bindless/`)**:
  - `ryujinx-aldg-pred-ra-clobber.patch` (`21,345` shaders), `ryujinx-bindless-handle.patch` (`0` bindless failures), `ryujinx-ubo-tex-samp-order.patch` (`3,122` swapped UBO bindings -> `0`), `fix_wg_stride_rebuild.py` (`88` CS), `patch_vk_results.py` (`14,122` `DMSH_VK_BF_FETCH1D` + `2,731` graphics `DMSH_VK_DIM_UINT` / `OpTypeImage(u32)`), `patch_fetch1d_to_tbuf.py` (`12,030` VS/FS shaders / `22,832` zero-copy `UNIFORM_TEXEL_BUFFER` bindings, `-544..608 MiB` image blocks), and **`patch_shuffle_halves_vars.py`** (`141` shaders / `143` modules / `14,784` shuffles promoted to pure SSA, unlocking `vka_spv_shuffle_halves` on `3dbb0b2e5a3c11e6` `512/512` to eliminate a `20.06–21.5 ms` Adreno Turnip rotate-loop stall; final `dmsh_vk.lib` `684,767,260` B, SHA-256 `E0324864...`).
- **Bring-Up Status (`boot15` — see [`HANDOFF.md`](HANDOFF.md) & [`AGENT_HANDOFF_Y900.md`](AGENT_HANDOFF_Y900.md))**: 8 GB Galaxy S23 runs 3D Open World at **`28.8–29.1 FPS` (`GPU p50 32.1 ms`)** and Garage at **`30.0 FPS` (`19.97 ms`)** with **`SoC 64.5°C` (`-19.6°C`, zero throttling)**, **0 OOM**, **0 rainbow artifacts**, and **0 dark road band** (`DM_VK_IMG_SUPERSEDE=0` + `DM_VK_IMG_LIMIT_MB=640`); ready for 16 GB **Lenovo Legion Y900** full Open-World testing (push updated `patches.py` `150EE278...` alongside `main.patched.bin` `81D6EC1950...` and `dmsh_vk.lib` `E0324864...`, and wipe `vk_pipelines*`!).
- Full audit details and on-device verification logs are documented in [`work/verify/verification_report.md`](work/verify/verification_report.md).
