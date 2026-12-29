# Verification Report — Hot Wheels Infinite Rush (`0400DBB02626E000` v1.0.9) on Swap2-Native `0.2.7-beta`

**Overall Verdict: PASS — Ready for On-Device Deployment & Bring-Up**

All four worker deliverables (`@nup-inspector`, `@ue5-config`, `@packer`, `@device-ops`) were independently cross-checked against the source `.nup`, `Swap2-Native` source code, and the actual binary contents of `swap2-native-0.2.7-beta.apk` (`libnxhost.so` + `assets/pack/tools.zip`). Zero edits were made to `d:\playground\swap2-hotwheels\Swap2-Native\` (`git status --porcelain` is clean).

---

## 1. Critical `swap2-native-0.2.7-beta.apk` Binary Audit Findings (Resolved Ahead of Packing)

Auditing `d:\playground\swap2-hotwheels\downloads\swap2-native-0.2.7-beta.apk` against local `Swap2-Native` HEAD (`173910ccd4db`) surfaced four critical compatibility differences that were proactively communicated to the swarm (`#8`, `#21`) and fully resolved:

| # | Finding | Binary / Code Evidence | Resolution Verified |
|---|---|---|---|
| 1 | **FATAL `UE_CVAR` 32-byte name limit in `0.2.7-beta`** | Disassembly of `0.2.7-beta` `lib/arm64-v8a/libnxhost.so` (`VA 0x223c3c..0x223c58`): `cmp w25, #8` (`ue_cvar[8]`) and `cmp x0, #0x20; b.hs die` (`char name[32]`). Repo HEAD's `ue_cvar.py` added `r.DynamicRes.MinScreenPercentage` (32 chars `== 0x20`), which would trigger `FATAL ... too long a name` on boot. | `@packer` extracted and ran `0.2.7-beta`'s own `assets/pack/tools.zip`. Verified `main.fixups.tsv` contains only `rhi.SyncInterval` (16 chars) and `r.Streaming.PoolSize` (20 chars). |
| 2 | **No `UE_SET` support in `0.2.7-beta`** | `libnxhost.so` lacks `UE_SET` in `dm_game_load` (`game_rt.c`); any `UE_SET` row aborts boot with `unknown row UE_SET`. | `@nup-inspector` omitted `ue_set` rows; verified `0` `UE_SET` rows in both `work\profile\0400DBB02626E000\game.tsv` and `work\pack\android-pack\game_profile.tsv`. |
| 3 | **Shader chain `ae007b6c56ae` vs repo `56169c5a249b`** | `0.2.7-beta` expects `DMSH_VK_CHAIN="ae007b6c56ae"`, `DMSH_CHAIN="6ea0b915c664"`, `DMSH_VK_ABI="7e14cf450ab9"` (same ABI as repo `56169c5a249b`). `PackFind.shaderTier()` only auto-adopts an external profile's pack as `READY` when `shaders/v-ae007b6c56ae/dmsh_vk.lib` exists. | `@packer` stamped `android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib` (`chain=6ea0b915c664`, `vk_chain=ae007b6c56ae`, `abi=7e14cf450ab9`) + `inputs.tsv` + `pack.tsv` `shaders` row. |
| 4 | **Package ID & Turnip auto-scan path** | `0.2.7-beta` package ID is `com.swap2native` (`NX_PLAY=true`, single universal `libnxhost.so`). `GpuDriver.zipFolder()` only auto-lists `.zip` files in `/sdcard/Android/data/com.swap2native/files/gpu_drivers/`. | `@device-ops` staged `Swap2-Turnip-da3f9ea9b1-release.zip` into both `/sdcard/Android/data/com.swap2native/files/gpu_drivers/` and `/sdcard/Switch2/drivers/`. |

---

## 2. Independent Verification Matrix

### 2.1 `@nup-inspector` — Survey & External Profile (`PASS`)
Files verified:
- `d:\playground\swap2-hotwheels\work\profile\0400DBB02626E000\game.tsv` (+ `bf_want.tsv`, `pso_manifest.tsv`)
- `d:\playground\swap2-hotwheels\work\survey\survey.md`

Checks run directly against `base/exefs/main.npdm`, `base/exefs/{main,subsdk0,sdk}`, `base/romfs`, `Profile.java`, and `0.2.7-beta` `game.py`:
- `title_id` / `program_id`: `0400DBB02626E000` (exact match to ACI0 `+0x10`, uppercase 16-hex required by `Profile.user()`).
- `sys_resource`: `0x2800000` (40 MiB, exact match to META `+0x14`).
- `core_mask`: `0x3f` (cores `0..5`, exact match to ACI0 KAC ThreadInfo); `ideal_core`: `0` (exact match to META `+0x0f`).
- `modules`: `main subsdk0 sdk`; `build` row `v0 / 1.0.9`:
  - `main=e23ebab4466a4e0105140f2196f75e67` (verified against NSO `+0x40..+0x50`)
  - `subsdk0=2f1ad4154aecbb0c128030906af67685` (verified against NSO `+0x40..+0x50`)
  - `sdk=820cd7d096aac448693f504400cc2375` (verified against NSO `+0x40..+0x50`)
- `romfs_marker`: `hotwheels3/Content/Paks/pakchunk0-Switch2.ucas` (verified present in `base/romfs`).
- Memory layout: `mem_reserve 0x550000000`, `mem_alias 0x400000000`, `mem_stack 0x10000000`, `app_pool 0x240000000` (matches Switch 2 UE5 reference Orbitals `040032B023CA4000`).
- `0.2.7-beta` `game.py runtime()` succeeds with 45 lines, `FORMAT 1`, 0 `UE_SET` rows, `TURNIP_ENV=TU_DEBUG=sysmem`, `GPU_TS_SEGMENT=1`, `OPMODE=0`.

### 2.2 `@ue5-config` — UE5 Analysis, Presets, Telemetry & Pak v12 Overlays (`PASS`)
Files verified:
- `d:\playground\swap2-hotwheels\work\ue5-config\analysis.md`
- `d:\playground\swap2-hotwheels\work\ue5-config\extracted\` (112 `.ini` files + `hotwheels3.uproject`)
- `d:\playground\swap2-hotwheels\work\ue5-config\presets\8gen2-8gb-bringup.ini`
- `d:\playground\swap2-hotwheels\work\ue5-config\presets\y900-16gb-1080p30.ini`
- `d:\playground\swap2-hotwheels\work\ue5-config\presets\env-0400DBB02626E000.txt`
- `d:\playground\swap2-hotwheels\work\ue5-config\overlays\8gen2-8gb\hotwheels3\Content\Paks\pakchunk99-Switch2_P.pak` (16,633 B)
- `d:\playground\swap2-hotwheels\work\ue5-config\overlays\y900-16gb-1080p30\hotwheels3\Content\Paks\pakchunk99-Switch2_P.pak` (18,889 B)

Checks run:
- **Zero fabricated numbers**: Independently verified `Switch2DeviceProfiles.ini` lines 69–84 (`Switch2Handheld`) and 254–269 (`Switch2Console`), `Switch2Engine.ini`, `hotwheels3.uproject:174-181` (`NintendoDLSS` `"Enabled": false`), `ignitioncore/Config/DefaultEngine.ini:47-59` (`r.NGX.DLSS.Enable=false`), and `t.MaxFPS` absence across all 112 extracted `.ini` files. *(Trivial 2-line citation note: `SystemResourceSizeMB=40` is on line 68 of `Switch2Engine.ini`, not line 70; value `40` is exact.)*
- **Verified host env switches**: Confirmed every `DM_*` switch in `env-0400DBB02626E000.txt` (`DM_OPMODE`, `DM_FPS_TARGET`, `DM_VK_RAM_SAVER`, `DM_MEM_FILEBACK`, `DM_MEM_FILEBACK_KINDS`, `DM_VK_PSO_SLOTS`, `DM_VK_PRESENT_FILTER`, `DM_VK_FSR_SHARP`, `DM_ROMFS_OVERLAY`, `DM_OVERLAY`, `DM_VK_STATS`, `DM_VK_MEM_CENSUS_S`, `DM_LONGFRAME`, `DM_LONGFRAME_THREADS`) exists in `0.2.7-beta`'s `libnxhost.so` / `classes.dex`. Confirmed `hle_uecvar.c:36` only *raises* `r.Streaming.PoolSize`, validating why `_P.pak` is needed to cap the 2,500 MB pool to 768 MB on 8 GB phones.
- **Verified both Pak v12 `_P.pak` overlays**: Independently parsed footer (`0xdd` bytes, `magic_back=0xcc`, `guid=00..00`, `enc=0`, `ver=12`), validated SHA-1 digests of primary index, `PathHashIndex`, `FullDirectoryIndex`, and inline 53-byte `FPakEntry` payload, confirmed mount point `../../../`, target path `hotwheels3/Platforms/Switch2/Config/Switch2DeviceProfiles.ini`, all 7 profile sections preserved (`Switch2`, `Handheld`/`2P`/`4P`, `Console`/`2P`/`4P`), and non-comment `r.Streaming.PoolSize=768` + `r.SetRes=1280x720` in `8gen2-8gb`.

### 2.3 `@packer` — `android-pack` & Vulkan Shader Library (`PASS`)
Files verified:
- `d:\playground\swap2-hotwheels\work\pack\android-pack\` (**36 files, `808,296,099` B / `770.85 MiB`**)
- `d:\playground\swap2-hotwheels\work\pack\pack_summary.md`

Checks run:
- **`pack.tsv`**: `format=2`, `target=android`, `title_id=0400DBB02626E000`, `version=0`, `modules=main subsdk0 sdk`, exact 3 `build` rows, `romfs` `.nup:base/romfs`, `aoc` 1..10, `shaders=shaders/v-ae007b6c56ae/dmsh_vk.lib`.
- **`game_profile.tsv`**: `FORMAT 1`, 44 rows, every required `game_rt.c` key present, **0 unknown rows**, **0 `UE_SET` rows**.
- **`game.tsv`**: byte-identical to `work\profile\0400DBB02626E000\game.tsv`.
- **Rewritten modules & keys**: `main`, `subsdk0`, `sdk` all have `.patched.bin`, `.fixups.tsv` (`TARGET_ANDROID 1`), `.gates.tsv`, `.sites.tsv`, `.changed.tsv`, `.cuts.tsv`, `.obs.tsv`, `.reuse.tsv`, and valid 64-hex `*.android.key` ending in ` target=android`.
- **Rewrite logs**: `rewrite_main.log` (7 lines), `rewrite_subsdk0.log` (1 line), `rewrite_sdk.log` (2 lines) — **0 `[RED]` lines** across all three. `ue_malloc` (`0xac100`/`0x13570`), `ue_region` (`0x1354c`/`0x13550`), `ue_cvar` (`rhi.SyncInterval` + `r.Streaming.PoolSize`, both `<32` chars), and `sdk_patches` (`AddressRegionManager` node area `0x3fe00000 -> 0x3e00000`) all verified applied. *(Note: `*.fixups.tsv`/`*.gates.tsv`/`*.android.key` carry Windows CRLF, which is harmless because `loader.c` uses `sscanf` and `PackCheck.java` uses `.trim()`; `pack.tsv`, `game_profile.tsv`, `game.tsv`, and `inputs.tsv` are pure LF.)*
- **Vulkan shader library (`shaders\v-ae007b6c56ae\dmsh_vk.lib`)**:
  - Size: `615,108,365` B; `magic=0x4B56534D`, `version=1`, `chain="6ea0b915c664"`, `vk_chain="ae007b6c56ae"`, `game="0400DBB02626E000"`, `abi="7e14cf450ab9"`, `inputs="dfea5181cace"`.
  - Entries: **`42,914`** (independently verified strictly sorted by 64-bit key for `vka_shlib_check`), binds: `460,093`, modules: **`55,735`** (all 55,735 passed `vk_android_build.py --check` / `spirv-val --target-env vulkan1.3`), blob: `600,427,741` B (all offsets within file size).

### 2.4 `@device-ops` — Live Phone Readiness (`RFCW7171HKF`, `PASS`)
- Samsung Galaxy S23 (`SM-S911U`, SM8550 / Snapdragon 8 Gen 2 / Adreno 740), Android 15 (SDK 35), `6.91 GiB` usable RAM + `4.00 GiB` ZRAM.
- `swap2-native-0.2.7-beta.apk` (`com.swap2native`) installed; `MANAGE_EXTERNAL_STORAGE` allowed via `appops`.
- Switch2 directory tree created; `Swap2-Turnip-da3f9ea9b1-release.zip` staged in `/sdcard/Android/data/com.swap2native/files/gpu_drivers/` and `/sdcard/Switch2/drivers/`.
- 15 GB `.nup` pushed to `/sdcard/Switch2/Games/HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup` and verified exact size `15,984,378,262` bytes; **`72.39 GiB` free** remains on `/sdcard` (plenty of room for the `771 MiB` `android-pack` + pipeline cache).

---

## 3. Finalized Deployment Script & Remaining On-Device Steps

Finalized & validated (PowerShell 5.1 syntax check + `-DryRun` verified):
- [`deploy_to_phone.ps1`](file:///d:/playground/swap2-hotwheels/work/verify/deploy_to_phone.ps1)

Since the APK, Turnip zip, and `.nup` are already on `RFCW7171HKF`, pushing the remaining verified artifacts takes a single command:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File d:\playground\swap2-hotwheels\work\verify\deploy_to_phone.ps1 `
  -Serial RFCW7171HKF -SkipApk -SkipDriver `
  -PushPack -PushOverlay -OverlayPreset 8gen2-8gb -PushEnv
```

Then on the phone:
1. Open **Swap2-Native** → **Settings → GPU driver → Install** → select **`Swap2-Turnip-da3f9ea9b1-release.zip`**. *(Mandatory on Galaxy S23: its stock Qualcomm driver is `V@0676.71` [512.676], which corrupts process heap on Adreno 740 UE5 runs per Orbitals `game.tsv`.)*
2. **Home → Add game** (or **Refresh**) → select `/sdcard/Switch2/Games/`. The launcher will load `/sdcard/Switch2/profiles/0400DBB02626E000/game.tsv` and auto-adopt `/sdcard/Switch2/Work/0400DBB02626E000/android-pack/` as **Ready**.
3. Start log capture from PC before tapping **Play**:
   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File d:\playground\swap2-hotwheels\work\verify\deploy_to_phone.ps1 -Serial RFCW7171HKF -Logcat
   ```

---

## 4. Minor Caveats / Notes for Bring-Up

1. **5 untranslated compute shaders (`42,914 / 42,919` = 99.988%)**: 5 of 5,275 Ampere compute shaders hit unimplemented instructions in Ryujinx. All 13,897 VS, 23,745 PS, and 2 GS shaders translated 100%. Watch logcat for any `[vk] missing shader` / `nvn_shdump` hits if one of those 5 CS keys is bound at runtime.
2. **`DM_WINDOW_SIZE` in `env-0400DBB02626E000.txt`**: Harmless when set, but `loader.c` only applies `DM_WINDOW_SIZE` to profiles with `window_fn` or `res_levels` rows; actual render resolution (`1280x720` on 8 Gen 2, `1920x1080` on Y900) is governed by `r.SetRes` inside the `_P.pak` overlay.
3. **ADB diagnostic intents on `com.swap2native`**: `0.2.7-beta` is a play/release build (`NX_PLAY=true`), so `am start --es gpu_driver_zip` / `--es game` are blocked by `LauncherControlPolicy` unless **ADB control** is enabled in app settings; use the UI steps above for driver install and Add game.
4. **8 GB RAM pressure on Galaxy S23**: Stock UE5 requests `2,500 MB` streaming pool + `512 MB` VT pool, which will OOM on `6.91 GiB` usable RAM. Ensure `-PushOverlay -OverlayPreset 8gen2-8gb` (which lowers `r.Streaming.PoolSize=768` and enables `DM_ROMFS_OVERLAY`) is active for first bring-up.

---

## 5. Boot-1 Crash Fix Verification (`patches.py` + `main` Repack — `PASS`)

- **Root cause (`#33`)**: `ue_malloc.py` cut `FMallocBinned3::FMallocBinned3` (`main+0x13570`), skipping UE 5.7.4's tail initialization of the fixed-malloc singleton `*(main+0xa3188f8)` and `GFixedMallocLocationPtr` (`main+0xa341568`), causing `GameThread` to fault at `main+0x14a610` (`ldr x8, [x0]`, `x0=0`).
- **Disassembly & Register-Safety Verification (`work\profile\0400DBB02626E000\patches.py`)**:
  - Verified original words in `base/exefs/main` and exact patched encodings in `work\pack\android-pack\main.patched.bin`:
    - `main+0x1356c`: `e1031faa` (`mov x1, xzr`) → `33640294` (`bl #0xac638`) — `x0 = main+0x9ecb0f0` already live; `nninitStartup` already saved `x30`.
    - `main+0xac640`: `137d04f9` (`str x19, [x8, #0x8f8]`) → `007d04f9` (`str x0, [x8, #0x8f8]`) — stores `main+0x9ecb0f0` into `main+0xa3188f8`, followed by untouched `0xac644..0xac650` writing `GFixedMallocLocationPtr`.
    - `main+0xac654`: `ff030791` (`add sp, sp, #0x1c0`) → `c0035fd6` (`ret`) — leaf return straight to `main+0x13570` (`24f9f917` `b` → `OBS_UE_MALLOC`) with `x0` and `sp` preserved (only caller-saved `x8`/`x9`/`x30` touched).
- **Repack Verification**: `main.cuts.tsv` shows all 4 cuts; `main.fixups.tsv` retains safe `<32`-char `UE_CVAR`s (`rhi.SyncInterval`, `r.Streaming.PoolSize`); `0` `[RED]` across `rewrite_{main,subsdk0,sdk}.log`; all 3 `*.android.key` valid; `pack.tsv`, `game_profile.tsv`, and `shaders\v-ae007b6c56ae\dmsh_vk.lib` (`615,108,365` B) intact.
- **`RewriteKey.java` / `PackCheck.java` Compatibility**: Confirmed `PackCheck.codeNow()` (`PackCheck.java:286`) returns `null` for external profiles not in `assets/pack/tools.zip`, so the launcher will not falsely flag `patches.py`; pushing `patches.py` to `/sdcard/Switch2/profiles/0400DBB02626E000/` also keeps on-device `PackService` (`DM_GAMES_DIR`) in sync.

---

## 6. Boot-2 Crash Fix Verification (`nn::fs::GetCacheStorageMax` PLT Cut — `PASS`)

- **Root cause (`#40`)**: `0.2.7-beta` `hle_fs.c` omits `_ZN2nn2fs18GetCacheStorageMaxEPiPl`, so real `sdk` code at `sdk+0x3e68b0` called `nn::am::GetApplicationFunctions()` → `NULL` and faulted (`ldr x8, [x0]`).
- **Binary Verification**: Verified isolated 16-byte PLT slot `main+0x7a2b5b0..0x7a2b5bc` (`GOT[0x9e470e0]`), caller `main+0x51ac..0x51c8` passing stack pointers `x0` (`int*`) and `x1` (`int64_t*`), and exact patched words in `work\pack\android-pack\main.patched.bin`:
  - `0x7a2b5b0=1f0000b9` (`str wzr, [x0]`), `0x7a2b5b4=3f0000f9` (`str xzr, [x1]`), `0x7a2b5b8=e0031f2a` (`mov w0, wzr`), `0x7a2b5bc=c0035fd6` (`ret`).
- **Repack Verification**: `main.cuts.tsv` has all **8 cuts** (`7` `patches.py` + `1` `ue_malloc.py`); `main.fixups.tsv` retains safe `<32`-char `UE_CVAR`s (`rhi.SyncInterval`, `r.Streaming.PoolSize`); `0` `[RED]` across `rewrite_{main,subsdk0,sdk}.log`; all 3 `*.android.key` valid; `pack.tsv`, `game_profile.tsv` (`0` `UE_SET`), and `shaders\v-ae007b6c56ae\dmsh_vk.lib` (`615,108,365` B) intact. Cleared for **boot3**.

---

## 7. Boot-3 Live On-Device Verification (`RFCW7171HKF` — `PASS`)

Verified against `d:\playground\swap2-hotwheels\work\device\app_logs\0400DBB02626E000-20261228-181109.log` and `boot3.png`:
- **Boot & Stability**: Reached **Hot Wheels Infinite Rush Title Screen ("PRESS ANY BUTTON")** and ran **1,800+ frames at locked 30.0 FPS (33.3 ms)** with **0 crashes** and **0 `lmkd` OOM kills**.
- **Shader Library Exact Load**: `[dm] [vk] shader library .../v-ae007b6c56ae/dmsh_vk.lib: 42914 shaders, 55735 modules, 615.1 MB (chain 6ea0b915c664, Vulkan chain ae007b6c56ae, inputs dfea5181cace)` — exact header match (`by_abi=0`), `81` graphics + `33` compute pipelines compiled (`0` failed, `0` skipped draws), `3.21 ms/frame` CPU recording.
- **Memory & Thermals (8 GB S23)**: `RSS 1,365 MiB` (`PSS 1,255 MiB`, `swap 0 MiB`), `1,487 MiB` system available, `SoC 43.4°C`, `BAT 31.1°C`, `Swap2-Turnip` active.
- **Overlay Follow-Up Item**: Swapchain started at `1280x720` (splash) then switched to `1920x1080` at Title Screen (`line 755`) — root-caused & resolved below (Section 8).

---

## 8. Boot-3 Gameplay Crash & Chunk-0 `_P.pak` Overlay Fix Verification (`PASS`)

- **Root Causes (`#49`, `#52`, `#58`)**:
  1. `pakchunk99-Switch2_P.pak` was skipped by `FSwitch2ChunkInstall` because `rom:/__chunks` only lists chunk `0` (`99 ∉ {0}`). Renaming to **`pakchunk0-Switch2_P.pak`** passes `GetChunkLocation(0) == LocalFast` and mounts at `PakOrder = 103` over base `pakchunk0-Switch2.pak` (`PakOrder = 3`).
  2. When `GUseIoStore=1`, `FPakPlatformFile::Mount` (`main+0x11884fc..0x11888ac`) requires a companion **`pakchunk0-Switch2_P.utoc`** + **`pakchunk0-Switch2_P.ucas`**; without `.utoc`, UE5 destroys the mounted `FPakFile` (`"utoc not found"`).
  3. Entering gameplay after Title Screen crashed at `main+0x4bcbdd0` (`SIGSEGV`, `x0=0`) because `Switch2Engine.ini` enabled `[OnlineSubsystemMilestoneEOS] bEnabled=true` while `EOSSDK-Switch2-Shipping.nro` was refused by Swap2-Native.
- **Independent Overlay Verification**:
  - Verified stale `pakchunk99-Switch2_P.pak` removed from both overlay folders.
  - Verified all 3 files (`pakchunk0-Switch2_P.{pak,utoc,ucas}`) in both `8gen2-8gb` (`24,435` B / `144` B / `16` B) and `y900-16gb-1080p30` (`26,691` B / `144` B / `16` B): Pak v12 (`0xdd` footer, `mount='../../../'`, all SHA-1s valid, exact `SetRes`/`PoolSize`, `[OnlineSubsystemMilestoneEOS] bEnabled=false` + `AdditionalServices=`), valid empty UTOC v8 (`uepak.Toc` PASS, `TocHeaderSize=0x90`, `TocEntryCount=0`, `PartitionCount=1`, unique `ContainerId=0x50B0AAA0CBFD1244`), and 16-byte `.ucas`.
- **Deploy Script Updated**: `work\verify\deploy_to_phone.ps1` updated to push all 3 files (`pakchunk0-Switch2_P.{pak,utoc,ucas}`) and clean up any stale `pakchunk99-Switch2_P.*` on device; PS 5.1 syntax & `-DryRun` re-verified. Cleared for **boot5**.

---

## 9. Boot-5 Live Verification (`RFCW7171HKF` — `PASS` on Overlay, EOS & Code Stability)

Verified from `#61` (`work\device\app_logs\0400DBB02626E000-20261228-183240.log`, `boot5*.png`):
- **Overlay Mount & 720p FSR1 Confirmed**: `pakchunk0-Switch2_P.{pak,utoc,ucas}` mounted cleanly at `PakOrder=103`. Present stayed at **`1280x720 -> 1920x1080: fsr1`** for all **4,526+ frames (163 s)**; Title Screen live Vulkan images dropped from `316 MiB` → `218 MiB`.
- **EOS Crash Cleared (`0` SIGSEGV / `0` FATAL)**: Passed Title Screen, save commits `#1..#4`, offline dialogs (`30.0 FPS`, `RAM 1,347–1,387 MiB`), and entered **3D Hot Wheels City open-world loading** (`21%`, crisp rendering, `0` visual artifacts).
- **8 GB S23 Physical RAM OOM Profile (`t=163s`)**: Exit was purely `ActivityManager` `mem-pressure-event` (free `74 MiB`, swap used `1,509 MiB`; guest alias `+3.61 GB`, placed Vulkan pools `1.66 GiB` [`439 pools whole, 0 by parts`], live Vulkan images `802 MiB`).
  - **16 GB Lenovo Legion Y900 (`y900-16gb-1080p30`)**: ~5–6 GB peak fits with ~10 GB headroom; **ready for deployment**.
  - **8 GB Galaxy S23 follow-up knobs (optional)**: `DM_VK_PLACE_PART_MB=64` (or `low_ram_place_part_mb`) + `DM_VK_IMG_LIMIT_MB=512` + `DM_VK_TEX_SOFT=1` + lower `r.Streaming.PoolSize=384` / `r.VT.PoolSize=128` in `8gen2-8gb-bringup.ini`.

---

## 10. Stage-1 Lossless / Near-Lossless 8 GB S23 Optimization Verification (`boot6` — `PASS`)

Verified per `#67`, `#68`, `#69`, `#70`, `#71`:
- **`8gen2-8gb` Overlay (`pakchunk0-Switch2_P.{pak,utoc,ucas}`, `27,043` / `144` / `16` B)**:
  - Pak v12 (`0xdd` footer, `mount='../../../'`, all SHA-1s valid) + UTOC v8 (`uepak.Toc` PASS, `entries=0`, `cid=0x50b0aaa0cbfd1244`).
  - Confirmed `[/Script/Engine.VirtualTexturePoolConfig]` `SizeInMegabyte=128`, `r.VT.PoolSizeScale=0.25`, `r.Streaming.PoolSize=512`, `LODBias=1` preserved (no harsh texture downgrade), and `[OnlineSubsystemMilestoneEOS] bEnabled=false` + `AdditionalServices=`.
- **S23 `env-0400DBB02626E000.txt`**: All **22 active keys** verified verbatim in `0.2.7-beta` `libnxhost.so`/`classes.dex` (`DM_VK_LOW_RAM_PART_MB=16`, `DM_VK_PLACE_GRANULE_MB=4`, `DM_VK_RAM_SAVER=1`, `DM_VK_RAM_BUDGET_MB=3600`, `DM_MEM_FILEBACK=1`, `DM_MEM_FILEBACK_KINDS=shader,texture`, `DM_MEM_FILEBACK_MB=16`, `DM_VK_IMG_SUPERSEDE=1`, `DM_VK_IMG_DRAIN_MB=48`, `DM_VK_MOD_IDLE_S=15`, `DM_VK_PSO_SLOTS=1`, `DM_VK_IMGSTAT=1`, plus present & Tier-1 telemetry keys); 0 forbidden or lossy keys.
- **Y900 & Shared Profile Isolation**: `git diff` confirms `work/profile/0400DBB02626E000/{game.tsv,patches.py}`, `y900-16gb-1080p30.ini`, `Switch2Engine-offline-no-eos.ini`, and `overlays/y900-16gb-1080p30/...` (`26,691`/`144`/`16` B) are 100% untouched. Cleared for **boot6**.

---

## 11. Boot-7 Pre-Launch Verification (Stage-2 S23 RAM + ALdg / Bindless / WG-Stride Shaders — `PASS`)

Verified both parallel tracks (`#92`, `#94`, `#97`, `#98`):
- **Track 1 — Stage-2 Overlays, Y900 TAAU Revert & S23 Env (`PASS`)**:
  - `overlays\8gen2-8gb\...\pakchunk0-Switch2_P.{pak,utoc,ucas}` (`27,251`/`144`/`16` B): Pak v12 + UTOC v8 + SHA-1s valid; Levers A+B+C+D (`r.ReflectionCaptureResolution=64`, `SizeInMegabyte=64` + `r.VT.PoolSizeScale=0.125`, `Nanite=128/32`, `Streaming.PoolSize=320`/`PoolSizeForMeshes=128`/`RenderTargetPoolMin=128`), `LODBias=1` & `sg.TextureQuality=1` preserved, EOS disabled.
  - `overlays\y900-16gb-1080p30\...\pakchunk0-Switch2_P.{pak,utoc,ucas}` (`27,011`/`144`/`16` B): reverted from TSR (`=4`) back to TAAU (`r.AntialiasingMethod=2`, `r.TemporalAA.Upsampling=1`) in both Handheld & Console profiles; full `2500` pool & EOS-off intact.
  - `presets\env-0400DBB02626E000.txt`: all **26 active keys** verified verbatim in `0.2.7-beta` APK (`DM_VK_DEPTH_FEEDBACK_SPLIT=0`, `DM_VK_OQ_DEPTH_ONLY=1`, `DM_VK_OQ_PRECISE=0`, `DM_VK_TBUF_IMG_ANY=1`, `DM_VK_RAM_BUDGET_MB=3000`, `DM_OVERLAY=1`, `DM_VK_MEM_CENSUS_S=10`, `DM_VK_STATS=0`, `DM_LONGFRAME=0`, `DM_LONGFRAME_THREADS=0`); 0 forbidden/lossy keys.
- **Track 2 — Bindless Patch & Full `ALdg + Bindless + WG-stride` `dmsh_vk.lib` (`PASS`)**:
  - `tools\patches\ryujinx-bindless-handle.patch` (`24,459` B, LF): verified `git apply` cleanly transforms `0.2.7-beta` `tools.zip` `BindlessElimination.cs` + `Utils.cs` to HEAD `173910c` (`nxnative 4a0551e4`).
  - `work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib`: exact `622,612,525` B, SHA-256 `44A54C15C51D5558A89D4EEC5D8616EDFD89EFCF2A6B0ECE2D51248256C320AD`, header (`chain=6ea0b915c664`, `vk_chain=ae007b6c56ae`, `abi=7e14cf450ab9`, `game=0400DBB02626E000`, `inputs=dfea5181cace`), `42,914` strictly sorted entries, `55,735` modules (`spirv-val` Vulkan 1.3 PASS), **0** bindless failures across all 42,914 shaders, `084f9881c2db1bc1` present with 14 live bindings (`9` `tex_ubo+samp_ubo` + `1` `img_ubo`).
  - `Swap2-Native\` untouched. Cleared `@device-ops` to push, wipe `vk_pipelines*`, and launch **boot7**.

---

## 12. Boot-8 Pre-Launch Verification (Ampere `LOP3.LUT` `tex_ubo`/`samp_ubo` Swap Fix — `PASS`)

Verified per `#108`, `#109`, `#110`:
- **Patch (`tools\patches\ryujinx-ubo-tex-samp-order.patch`, `2,861` B, LF)**: Verified `git apply --check` clean on HEAD `BindlessElimination.cs`; strictly scoped to `!isMasked`, `SeparateSamplerHandle`, `slot >= NvnFirstUniformSlot` (`c[3..16]`), same bank, `off > soff`.
- **Rebuilt `dmsh_vk.lib` (`work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib`)**:
  - Size: **`622,567,436` B**, SHA-256 **`306E5D939083DD6BBF90F9FF6C8509419D4FF06F5D84D6A37C55B48D508FD9AA`**.
  - Header: `chain=6ea0b915c664`, `vk_chain=ae007b6c56ae`, `abi=7e14cf450ab9`, `game=0400DBB02626E000`, `inputs=dfea5181cace`; **`42,914`** strictly sorted entries, **`55,735`** modules (`vk_android_build.py --check` / `spirv-val` Vulkan 1.3 PASS).
  - Independent `index.json` audit across all 42,914 shaders: **0** bindless failures, **0** `tex_ubo+samp_ubo` bindings with `off > soff` (down from `3,122` shaders / `12,607` bindings), and all 8 Garage lighting/SSR/SkyLight/Shadow/Translucency/TAAU shaders verified `off <= soff`.
  - `Swap2-Native\` untouched. Cleared `@device-ops` to push, wipe `vk_pipelines*`, and run **boot8**.

---

## 13. Boot-9 Pre-Launch Verification (Graphics `DMSH_VK_DIM_UINT` + `TEX_UBO` `DMSH_VK_BF_FETCH1D` — `PASS`)

Verified per `#119`, `#121`, `#125`, `#126`:
- **Patched `dmsh_vk.lib` (`work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib`)**:
  - Size: **`647,115,660` B**, SHA-256 **`3907C1A18631989C85395B41972B7EDCA3B8AD99DCBCE20CCEDED55702764C1D`**.
  - Header: `chain=6ea0b915c664`, `vk_chain=ae007b6c56ae`, `abi=7e14cf450ab9`, `game=0400DBB02626E000`, `inputs=dfea5181cace`; **`42,914`** strictly sorted entries, **`55,735`** modules (`vk_android_build.py --check` / `spirv-val --target-env vulkan1.3` PASS).
  - Independent `index.json` audit across all 42,914 shaders: **0** bindless failures, **0** `off > soff` swapped bindings (zero regressions), **`28,395`** `BF_FETCH1D` bindings (`14,122` shaders) and **`5,220`** `DIM_UINT` bindings (`2,731` graphics shaders / `3,331` retyped variants).
  - Spot-checked all 6 live Garage shaders: `016a3350bb52b81a` (`b=2,3` `BF_FETCH1D`), `4dd87ffbbbd7bc24` & `60ac2962f0c345b0` (`b=258` `DIM_UINT`), `4088316610fc8b84` (`b=260` `DIM_UINT`), `c7aeed38343db76d` (`b=261,263,265,267,268`), and stencil reader `2cc04610ad5f94ea` (`b=257` untouched).
  - `Swap2-Native\` untouched. Cleared `@device-ops` to push, wipe `vk_pipelines*`, and launch **boot9**.
