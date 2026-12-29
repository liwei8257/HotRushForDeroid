# UE5 Config & Shader Storage Analysis — Hot Wheels Infinite Rush (`0400DBB02626E000` v1.0.9)

All facts below are verified directly against `C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup` (`base` v0) and the 112 SHA-1-verified `.ini` files + `hotwheels3.uproject` extracted into [`extracted/`](extracted/).

---

## 1. Build & Renderer Identity

- **Project / Title**: `hotwheels3` — *HOT WHEELS INFINITE RUSH* (Publisher: Milestone S.r.l., `ProgramId=0x0400dbb02626e000`, `ApplicationVersion=9`, `ApplicationVersionString=1.0.9`)
- **Build Stamp** (`base/romfs/hotwheels3/Content/AdditionalNonUFS/Build.version`): `MLChangelist=1909827`, `MLChangelistDate=Dec 03 2026`, `Distribution=1` (Shipping)
- **Command Line** (`base/romfs/UECommandLine.txt`): `-project="../../../hotwheels3/hotwheels3.uproject"`
- **Engine / RHI**: Unreal Engine 5.7.4 (Pak v12, IoStore UTOC v8; `SDK MW+EpicGames+UnrealEngine-5_7_4`), `RHIName=Switch2`, `ModuleName=NVN2RHI`, `bSupportDesktopRenderer=True`, `bSupportMobileRenderer=False`, `ShaderFormat=SF_GLSL_SWITCH2`, `ShaderPlatform=SP_GLSL_SWITCH2` (`Engine/Platforms/Switch2/Config/BaseSwitch2Engine.ini`, `hotwheels3/Platforms/Switch2/Config/Switch2Engine.ini`, `hotwheels3/Platforms/Switch2/Config/DataDrivenPlatformInfo.ini`).
- **Key Switch 2 Renderer Flags**:
  - `bEnableRayTracing=False` (`hotwheels3/Platforms/Switch2/Config/Switch2Engine.ini:2`), `r.RayTracing=False` (`hotwheels3/Config/DefaultEngine.ini:685`)
  - `r.Shadow.Virtual.Enable=0`, `r.DistanceFields=0` (`Switch2Engine.ini:143,145`), `r.GenerateMeshDistanceFields=false` (`Switch2Engine.ini:228`)
  - `r.Nanite.ProjectEnabled=0` (`Engine/Platforms/Switch2/Config/BaseSwitch2Engine.ini:108`; note `DefaultEngine.ini:645` sets `r.Nanite=1`, `Switch2` engine config disables project Nanite)
  - `r.EarlyZPass=0` (`Switch2Engine.ini:164`, overriding `r.EarlyZPass=3` in `DefaultEngine.ini:670`), `r.AllowOcclusionQueries=1`, `r.NumBufferedOcclusionQueries=2`, `r.InstanceCulling.OcclusionCull=1`
  - `hw.gfx.subsys.scalability.level=1` (`Switch2DeviceProfiles.ini:5`), which selects `[GameLevelScalability@1]` → `AddLevels=Lighting_SW2` (`hotwheels3/Config/DefaultScalability.ini:7`)
  - `bUseASTCTextures=False` (`hotwheels3/Platforms/Switch2/Config/Switch2Engine.ini:6`; Engine-level `Engine/Platforms/Switch2/Config/Switch2Engine.ini:16-20` defines ASTC remap rows, while the project's Switch2 config sets `bUseASTCTextures=False`)
  - `SystemResourceSizeMB=40` (`hotwheels3/Platforms/Switch2/Config/Switch2Engine.ini:70`)
  - `Switch2.RespondToGraphicsScale=2` (`BaseSwitch2Engine.ini:111`)

---

## 2. Exact NS2 Handheld vs Docked Resolution, FPS Cap & Scalability

### 2.1 Resolution & Dynamic Resolution Baseline (Verified)

Engine defaults in `Engine/Platforms/Switch2/Config/BaseSwitch2DeviceProfiles.ini` set Handheld to `1920x1080` (`MinScreenPercentage=55.55`) and Console/Docked to `3840x2160` (`SecondaryScreenPercentage=66.66`, `MinScreenPercentage=62.5`) with a `16.66` ms (60 FPS) budget.

**The game overrides BOTH modes identically** in `hotwheels3/Platforms/Switch2/Config/Switch2DeviceProfiles.ini` (`[Switch2Handheld DeviceProfile]` lines 69–84 and `[Switch2Console DeviceProfile]` lines 254–269):

| Parameter | NS2 Handheld (`Switch2Handheld`) | NS2 Docked (`Switch2Console`) | Exact Source |
|---|---|---|---|
| **Output Resolution (`r.SetRes`)** | **`1920x1080`** | **`1920x1080`** | `Switch2DeviceProfiles.ini:72, 257` |
| **Secondary Viewport Scale (`r.SecondaryScreenPercentage.GameViewport`)** | **`100`** (`1920x1080`) | **`100`** (`1920x1080`) | `Switch2DeviceProfiles.ini:74, 259` |
| **Baseline Internal Resolution (`r.ScreenPercentage`)** | **`75` → `1440x810`** | **`75` → `1440x810`** | `Switch2DeviceProfiles.ini:75, 260` |
| **Dynamic Resolution Mode (`r.DynamicRes.OperationMode`)** | **`2`** (Enabled) | **`2`** (Enabled) | `Switch2DeviceProfiles.ini:77, 262` |
| **DynamicRes Min (`r.DynamicRes.MinScreenPercentage`)** | **`50` → `960x540`** | **`50` → `960x540`** | `Switch2DeviceProfiles.ini:80, 265` |
| **DynamicRes Max (`r.DynamicRes.MaxScreenPercentage`)** | **`100` → `1920x1080`** | **`100` → `1920x1080`** | `Switch2DeviceProfiles.ini:79, 264` |
| **Frame Time Budget (`r.DynamicRes.FrameTimeBudget`)** | **`33.33` ms** (30 FPS) | **`33.33` ms** (30 FPS) | `Switch2DeviceProfiles.ini:78, 263` |
| **GPU Headroom Target (`r.DynamicRes.TargetedGPUHeadRoomPercentage`)** | **`3.5`%** | **`3.5`%** | `Switch2DeviceProfiles.ini:81, 266` |
| **Target FPS (`r.TargetFPS`)** | **`30`** | **`30`** | `Switch2DeviceProfiles.ini:71, 256` |
| **VSync Interval (`rhi.syncinterval`)** | **`2`** (30 Hz on 60 Hz display) | **`2`** (30 Hz on 60 Hz display) | `Switch2Engine.ini:146` |
| **`t.MaxFPS`** | *Not set in any game `.ini`* | *Not set in any game `.ini`* | Verified across all 112 `.ini` files |

> **Key Reference Baseline (for Android 1080p @ 30 FPS tuning)**:
> - **NS2 Handheld native internal rendering resolution** starts at **1440×810 (`75%` of 1080p)** and scales dynamically between **960×540 (`50%`)** and **1920×1080 (`100%`)**, temporally upsampled to **1920×1080** at **locked 30 FPS** (`r.TargetFPS=30` + `rhi.syncinterval=2`).
> - **NS2 Docked** uses the **exact same** 1080p output, 1440×810 baseline, 540p–1080p dynamic range, and 30 FPS lock.

### 2.2 What Actually Differs Between NS2 Handheld vs Docked (Scalability & Lighting)

The Handheld vs Docked split is purely in **scalability groups** (`Switch2DeviceProfiles.ini` + `Engine/Config/BaseScalability.ini`):

| Group / CVar | NS2 Handheld (`Switch2Handheld`) | NS2 Docked (`Switch2Console`) | Practical Impact on Android |
|---|---|---|---|
| `sg.GlobalIlluminationQuality` | **`1`** (`r.Lumen.DiffuseIndirect.Allow=0`) | **`2`** (`r.Lumen.DiffuseIndirect.Allow=1`) | **Major GPU cost**: Docked turns **ON** Software Lumen Screen Probe Gather GI; Handheld turns it **OFF** |
| `sg.ReflectionQuality` | **`1`** (`r.Lumen.Reflections.Allow=0`) | **`2`** (`r.Lumen.Reflections.Allow=1`, `DownsampleFactor=2`) | **Major GPU cost**: Docked turns **ON** Lumen Reflections; Handheld uses half-res SSR (`r.SSR.Quality=2`, `r.SSR.Compute=2`) only |
| `sg.ShadowQuality` | **`1`** (`r.VolumetricFog=0` from BaseScalability; CSM 2 cascades, 2048px) | **`2`** + `r.ShadowQuality=4`, **`r.VolumetricFog=1`** (32px grid, Z=64) | Docked enables Volumetric Fog + higher shadow filter quality |
| `sg.ViewDistanceQuality` | **`2`** (`r.ViewDistanceScale=0.8`) | **`3`** (`r.ViewDistanceScale=1.0`) | Moderate draw-call & vertex load increase |
| `sg.PostProcessQuality` | **`1`** (`DoF=1`, `Bloom=35.355%`, `Tonemapper=2`, `LightShaft=0`, `RainScale=50`) | **`2`** (`DoF=2`, `Bloom=50%`, `Tonemapper=5`, `LightShaft=1`, `RainScale=60`) | Higher post-process bandwidth in Docked |
| `sg.EffectsQuality` | **`1`** | **`2`** (`fx.Niagara.QualityLevel=1`) | Higher particle complexity |
| `sg.FoliageQuality` | **`2`** | **`3`** | Higher foliage density/distance |
| `sg.TextureQuality` / Streaming Pool | **`2`**, **`r.Streaming.PoolSize=2500`** MB, `LimitPoolSizeToVRAM=0`, `MaxAniso=4`, `VT.MaxAniso=8`, `VT.MaxUploadsPerFrame=12` | **`2`**, **`r.Streaming.PoolSize=2500`** MB, `LimitPoolSizeToVRAM=0`, `MaxAniso=8`, `VT.MaxAniso=16`, `VT.MaxUploadsPerFrame=16` | **CRITICAL OOM RISK on 8 GB phone**: Both modes request a **2,500 MB** texture streaming pool + **512 MB** VT pool (`DefaultEngine.ini:1380`) + `ReplayStaticBufferSize=800` (`Switch2Engine.ini:224`) |
| `sg.ShadingQuality` | **`0`** | **`0`** | Same |
| Split-screen sub-profiles | `[Switch2Handheld2P]`, `[Switch2Handheld4P]` | `[Switch2Console2P]`, `[Switch2Console4P]` | Disables `r.SSR.Compute=0`, raises `MipBias` (1–2), disables shadows/grass in 4P |

> **Immediate Swap2-Native takeaway**: Running with **`DM_OPMODE=0` (Handheld)** avoids Software Lumen GI (`r.Lumen.DiffuseIndirect.Allow=0`), Lumen Reflections (`r.Lumen.Reflections.Allow=0`), and Volumetric Fog (`r.VolumetricFog=0`) **even before applying any `.pak` config override**, while keeping the exact same `1920x1080` output and `1440x810` (`75%`) baseline!

---

## 3. Upscaler & Anti-Aliasing Finding: NO DLSS — UE5 TAAU (`r.AntiAliasingMethod=2`)

Four independent verified sources prove **DLSS is NOT used on Switch 2**:

1. **`hotwheels3/hotwheels3.uproject:162-179`**:
   - `"Name": "NintendoDLSS", "Enabled": false` (`SupportedTargetPlatforms: ["Switch2"]`) — the Switch 2 DLSS plugin is **disabled**.
   - `"Name": "DLSS", "Enabled": true` is the PC DX12 plugin (`DefaultEngine.ini:1280` only enables `bEnableDLSSD3D12=True`).
   - `"Name": "FSR", "Enabled": true` is restricted to `SupportedTargetPlatforms: ["Win64", "WinGDK"]`.
2. **`Engine/Plugins/ignition/ignitioncore/Config/DefaultEngine.ini:43-59`**:
   - `r.NGX.DLSS.Enable=false`
   - `r.Streamline.DLSSG.Enable=0`, `r.NIS.Enable=false`
   - `r.FidelityFX.FSR.Enabled=false`, `FSR2=false`, `FSR3=false`, `FSR4=false`, `r.XeSS.Enabled=false`
3. **`hotwheels3/Platforms/Switch2/Config/Switch2DeviceProfiles.ini:83-84, 268-269`** + **`BaseSwitch2DeviceProfiles.ini:59-61`** + **`Switch2Engine.ini:162`**:
   - **`r.AntialiasingMethod=2`** (`AAM_TemporalAA` = **TAA / TAAU**, NOT `4` = TSR)
   - **`r.TemporalAA.Upsampling=1`** (inherited from `BaseSwitch2DeviceProfiles.ini:61`)
   - **`sg.AntialiasingQuality=3`** → `r.TemporalAA.Quality=2` (`BaseScalability.ini:62`)
   - **`r.TemporalAA.AggressiveAntighosting=1`** (`Switch2Engine.ini:162`)
4. **`Engine/GlobalShaderCache-SP_GLSL_SWITCH2.bin`** (extracted & decompressed from `pakchunk0-Switch2.pak`):
   - **`DLSS` occurrences: `0`** (zero DLSS shaders cooked)
   - **`FTSR` / `TSR` occurrences: `12` / `13`** (UE5 TSR shaders *are* cooked in the Global shader library, so `r.AntiAliasingMethod=4` is usable if desired, though the game ships with TAAU `=2`).
   - **`Lumen` occurrences: `42`**

### Implications for Swap2-Native (`DM_VK_DLSS`)
- Because this Switch 2 build never invokes NVN2 DLSS (`dlss_eval`), Swap2-Native's `DM_VK_DLSS=3` (Snapdragon GSR2) and `DM_VK_DLSS=4` (AMD FSR 3.1) hooks are **no-ops / inert** for *Hot Wheels Infinite Rush* v1.0.9.
- Actual upscaling is controlled by:
  1. **Inside UE5**: `r.AntiAliasingMethod=2` (TAAU, shipping default) or `r.AntiAliasingMethod=4` (UE5 TSR) scaling `r.ScreenPercentage` (50%–100%) up to `r.SetRes` (`1920x1080` or `1280x720`).
  2. **At Swap2-Native's Vulkan present pass**: `DM_VK_PRESENT_FILTER=nearest|bilinear|bicubic|fsr1` (or `DM_VK_FSR=1` + `DM_VK_FSR_SHARP`), which scales the game's final swapchain image (`DM_WINDOW_SIZE`) to the Android display panel (on Legion Y900 3840×2560, a `1920x1080` swapchain maps to `3840x2160` as an exact 2×2 integer multiple!).

---

## 4. Exact RomFS Pak & IoStore Shader Storage / Compression Format (For `@packer`)

All files in the `.nup` (`base/romfs/...`) are stored with NUP `codec=0` (raw/uncompressed) so random access is instant without unpacking the 15 GB container.

### 4.1 `pakchunk0-Switch2.pak` (Configs & Non-IoStore UFS Files)
- **Path**: `base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.pak`
- **Size**: `295,222,264` bytes (~281.55 MiB)
- **Format**: **UE 5.7.4 Pak Version 12** (`magic=0x5A6F12E1` at `EOF-0xcc`, `mount='../../../'`)
  - *Note for `dm/gfx/tools/uepak.py`*: `uepak.footer()` currently raises `ValueError: pak version 12, only 4 and 11 are read`. In Pak v12, footer/index layout matches v11 (`0xcc`), except strings in the Full Directory Index may omit trailing NUL bytes (checking `endswith(b'\0')` before stripping avoids 1-char truncation).
- **Encryption / Signing**: **UNENCRYPTED** (`encrypted_index=0`, `guid=00000000000000000000000000000000`, `PakSigningRequired=False` in `NintendoEngine.ini:5`). Zero encrypted entries.
- **Entries**: `5,173` total (`3,070` stored uncompressed, `2,103` **Oodle Mermaid** [`8C 0A`] compressed; `112` `.ini` files: `55` stored + `57` Oodle Mermaid).
- **Shader Archives in `.pak`**: **NONE** (`0` `.ushaderbytecode` files in `.pak`; only `Engine/GlobalShaderCache-SP_GLSL_SWITCH2.bin` and two `.stinfo` metadata files live in `.pak`). All cooked shader bytecode lives in IoStore.

### 4.2 `pakchunk0-Switch2.utoc` / `.ucas` (IoStore Shaders)
- **Paths**:
  - `base/romfs/hotwheels3/Content/Paks/global.utoc` (1,058 B, UTOC v8, unencrypted, 1 chunk type 5, uncompressed) + `global.ucas` (4.44 MiB)
  - `base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.utoc` (11,791,048 B, **UTOC v8**, **unencrypted**, `flags=0x9`, `block_size=65536`, `methods=['Oodle']`, `61,569` entries, `522,095` blocks: `86,935` stored + `435,160` Oodle) + `pakchunk0-Switch2.ucas` (15,525,038,080 B / 14.46 GiB)
- **IoStore Shader Chunks (`EIoChunkType` 8 & 9)**:
  - **Container (`.ucas`) block layer**: **100% UNCOMPRESSED (`method=0`, stored)** for BOTH `IO_SHADER_LIBRARY` chunks (31 blocks total) AND ALL `2,799` `IO_SHADER_CODE` group chunks (3,407 blocks total)!
  - **Inner shader-group payload layer**: **100% Oodle Mermaid (`8C 0A` header)** — `0` LZ4 groups, `0` uncompressed groups (`PackageCompressionMethod=Mermaid` in `BaseNintendoGame.ini:2`).
- **Exact Verified Shader Census**:

| Shader Library (IoStore `IO_SHADER_LIBRARY`, chunk type 8) | Chunk ID | Maps | Shaders | Stage Breakdown | Groups | Stored Size | Raw Size |
|---|---|---:|---:|---|---:|---:|---:|
| `ShaderArchive-Global-SF_GLSL_SWITCH2-SP_GLSL_SWITCH2` | `c644ad4bfff5b29100000008` | 391 | **6,541** | `4,583 cs`, `1,811 ps`, `145 vs`, `2 gs` | 463 | 19,965,141 B | 105,950,037 B |
| `ShaderArchive-hotwheels3_Chunk0-SF_GLSL_SWITCH2-SP_GLSL_SWITCH2` | `b2bb1490ef6064b800000008` | 2,016 | **43,822** | `24,385 ps`, `18,713 vs`, `724 cs` | 2,336 | 71,146,691 B | 342,973,508 B |
| **Total** | — | **2,407** | **50,363** | `26,196 ps`, `18,858 vs`, `5,307 cs`, `2 gs` | **2,799** | **91,111,832 B** (86.89 MiB) | **448,923,545 B** (428.13 MiB) |

### 4.3 Windows PC-Side Shader Decoding Verification (Major Finding for `@packer`!)
- **Verified**: Installing `pyooz` (`0.0.8`, prebuilt `cp38-abi3-win_amd64` wheel, now installed in `d:\playground\swap2-hotwheels\.venv\`) provides `ooz.decompress(comp, raw_len)`.
- **Full end-to-end test result** (`extract_all.py`):
  - **2,799 / 2,799 (100%)** IoStore `IO_SHADER_CODE` groups decoded to exact expected `raw` length with **0 failures** in ~2 seconds on Windows.
  - **50,363 / 50,363 (100%)** decoded shader records parsed cleanly via **`uepak.sage_sections()`** as **NVN2 (`0xc9`) `SP_GLSL_SAGE`** control+code records (`0` `lslg`, `0` unknown/failed).
- **Actionable path for `@packer`**: No Mac host (`OodleHost`) is required! `uepak.io_archive(toc, lib_idx, decode=ooz.decompress, chunk=chunk.get)` works directly on Windows to materialize decoded version-2 `.ushaderbytecode` archives for `shader_split.py` + `vk_android_build.py` (only ensure `uepak.py` is not blocked by Pak v12 when scanning `.pak` files — since no `.ushaderbytecode` exists in `.pak`, the IoStore path alone supplies all 50,363 shaders!).

---

## 5. How RomFS / Pak Config Overrides Work for This UE5 Layout

1. **Swap2-Native RomFS Overlay Mechanics** (verified in `dm/host/hle_fs.c:212-223, 520-526, 1159-1228`):
   - Setting `DM_ROMFS_OVERLAY=/path/to/overlay` (colon-separated roots) in `env-0400DBB02626E000.txt` causes `rom:` reads to check the overlay directory first and fall back to the `.nup` image.
   - Crucially, `h_fs_OpenDirectory` + `dir_snapshot` **merges** overlay directory entries with `.nup` image entries when the game enumerates `rom:/hotwheels3/Content/Paks`.
2. **UE5 Shipping Pak Priority & Switch 2 Chunk Filter Rules (Verified on `boot3` + Disassembly)**:
   - Because this is a `Distribution=1` Shipping build with all 112 `.ini` files packaged inside `pakchunk0-Switch2.pak` (unencrypted, `PakSigningRequired=False`):
     - Loose RomFS `.ini` overrides and `UECommandLine.txt` `-ExecCmds`/`-ini:` flags are **generally ignored or stripped** in UE5 Shipping builds once `FPakPlatformFile` mounts the base pak.
     - **CRITICAL Switch 2 Chunk Filter (`boot3` root cause #47)**:
       - At `0.60s`, `FSwitch2ChunkInstall` (`main+0x88`) reads `rom:/__chunks` (1 byte: `'0'`) and populates `InstalledChunks = {0}`.
       - During `FPakPlatformFile::MountAllPakFiles` (`main+0x1184240`), the `FindFilesAtPath` visitor (`main+0x119e18c`) runs `ParseChunkIdFromPakFilename` (`main+0x865a0`) on every `*.pak` returned by `dir_snapshot`. Any filename starting with `pakchunk<N>` is checked against `FSwitch2ChunkInstall::GetChunkLocation(N)` (`main+0xac0`).
       - **`pakchunk99-Switch2_P.pak` returned `ChunkId=99 ∉ {0}` → `EChunkLocation::NotAvailable (1)` → silently skipped at `main+0x119e224` without ever calling `OpenFile`!** That is why `boot3` never opened it and switched from the `1280x720` boot-splash swapchain back to `1920x1080` at Title Screen from stock `Switch2DeviceProfiles.ini`.
       - **Exact fix**: Name the overlay patch pak **`pakchunk0-Switch2_P.pak`** AND place a valid 144-byte empty companion **`pakchunk0-Switch2_P.utoc`** (UTOC v8, `0` entries, unique `ContainerId=0x50B0AAA0CBFD1244`, `PartitionCount=1`) + 16-byte **`pakchunk0-Switch2_P.ucas`** right beside it!
         - **Why `.utoc` + `.ucas` are mandatory (`boot4` root cause #56/#57)**: `GUseIoStore` (`main+0x9e811b0`) is `1` in this Shipping build. Inside `FPakPlatformFile::Mount` (`main+0x11884fc..0x118862c`), after `FPakFile::Initialize` validates `pakchunk0-Switch2_P.pak`, UE5 checks `FileExists("...pakchunk0-Switch2_P.utoc")`. Without `.utoc`, it sets `Status = Error("utoc not found")` (`0x7e04cf2`) and aborts at `main+0x11888ac`, discarding the already-validated `FPakFile` before adding it to `PakFiles`.
         - With all three files (`pakchunk0-Switch2_P.{pak,utoc,ucas}`): `ChunkId=0` is accepted; `FIoDispatcher::Mount` opens the empty `.utoc`/`.ucas` cleanly; `FPakPlatformFile::Mount` adds `+100` for `_P.pak` → **`PakOrder = 103` vs stock `pakchunk0-Switch2.pak` `PakOrder = 3`** (strict override without touching `rom:/__chunks` or the 15 GB `.nup`).
     - **Guaranteed Shipping-safe override**: Place all three companion files (`pakchunk0-Switch2_P.pak`, `pakchunk0-Switch2_P.utoc`, `pakchunk0-Switch2_P.ucas`) at:
       `<overlay_root>/hotwheels3/Content/Paks/pakchunk0-Switch2_P.{pak,utoc,ucas}`
       and set `DM_ROMFS_OVERLAY=<overlay_root>` in `env-0400DBB02626E000.txt`.
     - **Verified against `swap2-native-0.2.7-beta.apk`**:
       - `lib/arm64-v8a/libnxhost.so` (`h_fs_OpenDirectory` at `VA 0x1e7e28`, `dir_snapshot` at `0x1e80dc..0x1e8664`, `img_path` at `0x1e4810`) matches `dm/host/hle_fs.c` and merges overlay `hotwheels3/Content/Paks/` entries with `.nup` base files.
       - `GameActivity.java:649-652` refuses only `(DM_SAVE, DM_ROMFS, DM_TEMP, DM_ROOT, DM_AOC_DIR, HOME)`, so `DM_ROMFS_OVERLAY` is allowed in `env-0400DBB02626E000.txt`.
       - Note on `DM_UE_TEXTURE_POOL` (present in `0.2.7-beta`): `dm/host/hle_uecvar.c:36` only *raises* `r.Streaming.PoolSize` (`cur >= target` skips), so it cannot lower the game's 2500 MB pool to 768 MB; `DM_ROMFS_OVERLAY` + `pakchunk0-Switch2_P.pak` is therefore required for full preset overrides on `0.2.7-beta`.
     - Prebuilt & verified Pak v12 overlays (each bundling `Switch2DeviceProfiles.ini` + `Switch2Engine.ini` offline no-EOS fix):
       - [`overlays/8gen2-8gb/hotwheels3/Content/Paks/pakchunk0-Switch2_P.pak`](overlays/8gen2-8gb/hotwheels3/Content/Paks/pakchunk0-Switch2_P.pak) (`24,435 B`)
       - [`overlays/y900-16gb-1080p30/hotwheels3/Content/Paks/pakchunk0-Switch2_P.pak`](overlays/y900-16gb-1080p30/hotwheels3/Content/Paks/pakchunk0-Switch2_P.pak) (`26,691 B`)
3. **Zero-Pak Host-Side Controls** (work immediately via `env-0400DBB02626E000.txt` even before creating a `_P.pak`):
   - `DM_OPMODE=0` selects `[Switch2Handheld DeviceProfile]` (disabling Software Lumen GI/Reflections & Volumetric Fog).
   - `DM_WINDOW_SIZE=1280x720` or `1920x1080` sets the NVN window size presented to the game.
   - `DM_FPS_TARGET=30` caps frame pacing at 30 FPS.
   - `DM_VK_RAM_SAVER=1` + `DM_MEM_FILEBACK_KINDS=shader,texture` caps Android process RAM / backs large pools with files on 8 GB phones.

---

## 6. Tuning Presets Produced

All presets live in [`presets/`](presets/):
1. [`presets/8gen2-8gb-bringup.ini`](presets/8gen2-8gb-bringup.ini) + [`presets/Switch2Engine-8gen2-8gb-no-eos.ini`](presets/Switch2Engine-8gen2-8gb-no-eos.ini) — Stage-2 OOM-safe preset for **Snapdragon 8 Gen 2 (Adreno 740, 8 GB RAM)**: `720p` output, `540p–720p` internal DynamicRes, `LODBias=1` & `sg.TextureQuality=1` preserved, `r.ReflectionCaptureResolution=64` (`-220 MiB`), `64 MB` Virtual Texture pool (`r.VT.PoolSizeScale=0.125`, down from `512 MB` `1.02 GiB`, `-918 MiB` vs stock), `128 MB` Nanite streaming pool (`MaxPendingPages=32`), `320 MB` texture streaming pool + `128 MB` mesh/RT pools, `StripDistanceFieldDataDuringLoad=1`, `32 MB` audio cache, static replay buffer off, `15 s` GC purge, Lumen & Volumetric Fog OFF, `MilestoneEOS` disabled, locked 30 FPS.
2. [`presets/y900-16gb-1080p30.ini`](presets/y900-16gb-1080p30.ini) + [`presets/Switch2Engine-offline-no-eos.ini`](presets/Switch2Engine-offline-no-eos.ini) — Clean primary target preset for **Lenovo Legion Y900 13" (Snapdragon 8 Elite / Adreno 830, 16 GB RAM, 3840×2560)**: locked **1080p @ 30 FPS** (exact 2×2 integer fit into 3840×2160 16:9 game area), `1440x810` (`75%`) NS2 Handheld baseline with `720p–1080p` (`66.67%–100%`) DynamicRes, **TAAU (`r.AntialiasingMethod=2`)** (reverted from Run12a heavy TSR), full `2500 MB` streaming pool, full `512 MB` VT & Nanite pools, Docked-class view distance / shadows / foliage / anisotropy, zero-stutter Lumen-OFF default, `MilestoneEOS` disabled.
3. [`presets/env-0400DBB02626E000.txt`](presets/env-0400DBB02626E000.txt) — Ready-to-use `Swap2-Native` per-game environment file templates for both devices, documenting `DM_OPMODE`, `DM_WINDOW_SIZE`, `DM_FPS_TARGET`, S23 lossless `0.2.7-beta` low-RAM host switches (`DM_VK_LOW_RAM_PART_MB=16`, `DM_VK_PLACE_GRANULE_MB=4`, `DM_MEM_FILEBACK_MB=16`, `DM_VK_IMG_SUPERSEDE=1`, `DM_VK_IMG_DRAIN_MB=48`, `DM_VK_RAM_BUDGET_MB=3000`, `DM_VK_MOD_IDLE_S=15`, `DM_VK_IMGSTAT=1`), Y900 Vulkan breakthroughs (`DM_VK_DEPTH_FEEDBACK_SPLIT=0`, `DM_VK_OQ_DEPTH_ONLY=1`, `DM_VK_OQ_PRECISE=0`, `DM_VK_TBUF_IMG_ANY=1`), `DM_VK_PRESENT_FILTER`, `DM_ROMFS_OVERLAY`, and low-overhead telemetry settings.

---

## 7. Low / Zero-Overhead Runtime Telemetry Plan (FPS, CPU, GPU)

Audited directly against `dm/gfx/vk_android/{vka_fps.c,vka_exec.c,vka_perf.c,vka_gprof.c,vka_draw.c}` and `android/app/src/main/java/dev/nxnative/android/Overlay.java`.

### 7.1 What Swap2-Native Already Exposes & Exact Overhead Audit

| Mechanism / Switch | Metrics Exposed | Default | Verified Overhead |
|---|---|---|---|
| **Present FPS counter** (`vka_fps.c`, `nxhost_fps`) | Game FPS, presented FPS, frame time (ms), optional **1% Low** (10 s window); logs `[vk] fps: ...` every **15 s** to `logcat -s Swap2Native` | Always ON (`1% Low` toggleable in Overlay settings) | **~0%**: integer increments on present + 1/s atomic publish; `1% Low` off = 2 atomic loads/frame |
| **Submission GPU timestamps** (`vka_exec.c:842-915`) | **GPU busy ms/frame** (`mtl_gpu_ms`) + **GPU span ms/frame** (`vka_gpu_span_ms`; `span - busy` = CPU recording stall). Auto-calibrates Turnip/Adreno tick skew (`DM_VK_TS_TICK=1`). Does **not** use `VK_EXT_calibrated_timestamps` | Always ON (when queue has timestamps) | **~0% GPU**: 2 `vkCmdWriteTimestamp` (`TOP`/`BOTTOM_OF_PIPE`) per submission part, read async after fence — **no GPU stalls, no pass breaks** |
| **`DM_VK_STATS=1`** (`vka_exec.c:251-290`) | Every **300 frames** (~10 s @ 30 FPS): draws, render passes, clears/copies, barriers, submissions, and **CPU `recording <ms> a frame (<us> a draw)`** | `1` (ON) | **~0%**: integer counters + 1 log line per 300 frames |
| **`DM_OVERLAY=1`** (`Overlay.java`) | On-screen Android `TextView`s: FPS, frame time, 1% Low, GPU ms/frame, KGSL GPU %/MHz, CPU cluster caps, SoC/battery temp, throttle dot, App `VmRSS` / phone RAM | `1` (ON) | **Very low (~0 game GPU cost)**: zero Vulkan passes in game queue; polls JNI at 2 Hz and sysfs/`ActivityManager` on daemon thread `overlay-mem` every 2 s. Only minor SurfaceFlinger text compositing (eliminated with `DM_OVERLAY=0`) |
| **`DM_VK_MEM_CENSUS_S=10`** (`vka_ctl.c`) | `memory census` every 10 s (RSS, PSS, `MemAvailable`, images, pools) | `10` (ON) | **Negligible** (critical on 8 GB phone; set `0` for silent benchmark runs) |
| **`DM_LONGFRAME=1` / `DM_LONGFRAME_THREADS=250`** (`vka_perf.c:195-295`) | `[longframe]` spike attribution (`game wait`, `replay recording`, `pool placement`, `GPU busy vs span`, top-3 busiest threads on ≥100 ms hitches) | `1` / `250` ms | Low; `dm-lfthreads` scans `/proc/self/task` every 250 ms — set **`DM_LONGFRAME_THREADS=0`** during clean A/B FPS benchmarks to remove background `/proc` polling |
| **`DM_VK_GPUPROF=<n>`** (`vka_gprof.c`) | Per-pass GPU time breakdown every `n`-th frame | `0` (OFF) | **Medium (causes a GPU stall on each profiled frame)** — **OFF** during normal tuning/play; enable only for short single-frame bottleneck hunts (e.g. `=300`) |
| **`DM_VK_GPUPROF_DRAWS=1`** (`vka_gprof.c`) | Per-draw GPU shader ranking inside passes | `0` (OFF) | **HIGH on Adreno TBDR**: timestamps inside render passes disrupt GMEM tiling / force direct rendering — **NEVER leave on during FPS tuning** |
| **`DM_VK_PROF=1`** (`vka_draw.c`) | Per-draw CPU recording breakdown (µs/draw) | `0` (OFF) | Small CPU overhead per draw — enable only when `recording ms/frame` is high |
| **`DM_VK_PRESENT_GPUTIME=1`** (`vka_present.c`) | GPU ms of Swap2-Native's present scaling filter (`fsr1` / `nearest`) every 300 frames | `0` (OFF) | Tiny; use briefly to compare `nearest` vs `fsr1` present cost |

### 7.2 Why UE5 In-Engine Stats Should NOT Be Used Here
- *Hot Wheels Infinite Rush* (`Build.version`: `Distribution=1`) is a **UE5 Shipping build**: `STATS` (`stat unit`, `stat fps`, `stat gpu`) are compiled out and Shipping strips console/command-line `ExecCmds`. Even in non-Shipping builds, UE5 `stat` HUDs render Slate geometry inside the game loop.
- Swap2-Native's host-side counters + external ADB sampling give strictly cleaner, lower-overhead metrics without modifying the game.

### 7.3 Recommended Two-Tier Telemetry Workflow

1. **Tier 1 — Interactive Tuning (Near-Zero Overhead, On-Device)**:
   - Keep `DM_OVERLAY=1` (Compact or FPS-only style, enable **1% Low** in Launcher → Settings → Overlay items), `DM_VK_STATS=1`, `DM_VK_MEM_CENSUS_S=10`, `DM_LONGFRAME=1`, `DM_LONGFRAME_THREADS=250`.
   - Leave `DM_VK_GPUPROF=0`, `DM_VK_GPUPROF_DRAWS=0`, `DM_VK_PROF=0`, `DM_VK_PIPE_STATS=0`.
2. **Tier 2 — Zero Game-Loop Overhead Benchmarking (ADB-Side, for Clean A/B Preset Runs)**:
   - In `env-0400DBB02626E000.txt`: set `DM_OVERLAY=0`, `DM_LONGFRAME_THREADS=0`, `DM_VK_STATS=1`, `DM_VK_MEM_CENSUS_S=10` (or `0` on 16 GB Y900). This eliminates SurfaceFlinger overlay composition and in-process `/proc/self/task` polling while preserving `[vk] fps:` (15 s), 300-frame CPU recording stats, and async submission GPU busy/span times in `logcat`.
   - From PC via ADB (runs completely outside the game process):
     - Stream Swap2-Native telemetry: `adb logcat -v time -s Swap2Native | Select-String '\[vk\] fps:|replay up to frame|memory census|\[longframe\]|throttle'`
     - Poll SoC/GPU/thermal/RSS every 2 s in a separate `adb shell` loop:
       ```sh
       PID=$(pidof com.swap2native:game)
       cat /sys/class/kgsl/kgsl-3d0/gpu_busy_percentage 2>/dev/null
       cat /sys/class/kgsl/kgsl-3d0/devfreq/cur_freq 2>/dev/null
       grep -E 'VmRSS|VmSwap' /proc/$PID/status 2>/dev/null
       awk '{print $14,$15}' /proc/$PID/stat 2>/dev/null
       cat /sys/devices/system/cpu/cpufreq/policy*/scaling_cur_freq 2>/dev/null
       ```
       *(If OEM SELinux blocks KGSL sysfs reads even over `adb shell`, rely on Swap2-Native's built-in async Vulkan submission `gpu_ms` + `span` in `logcat`, which always works on any Vulkan driver.)*

