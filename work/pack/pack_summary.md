# Hot Wheels Infinite Rush (`0400DBB02626E000` v0 / 1.0.9) — Android Pack & Shader Build Summary

## 1. Final Output Paths
- **Ready-to-push Android pack** (~770.8 MiB total): `d:\playground\swap2-hotwheels\work\pack\android-pack\`
  - Code modules: `main.patched.bin` (163.1 MiB), `subsdk0.patched.bin` (1.4 MiB), `sdk.patched.bin` (16.8 MiB) + `*.fixups.tsv`, `*.gates.tsv`, `*.sites.tsv`, `*.cuts.tsv`, `*.obs.tsv`, `*.changed.tsv`, `*.android.key`, `*.reuse.tsv`, `build_src.sha256`
  - Metadata: `pack.tsv` (format 2, includes `shaders` row), `game_profile.tsv` (format 1, 0 `UE_SET` rows), `game.tsv`
  - Rewrite logs: `rewrite_main.log`, `rewrite_subsdk0.log`, `rewrite_sdk.log` (**0 `[RED]` lines**)
  - Vulkan shader library (`0.2.7-beta` stamped):
    - `d:\playground\swap2-hotwheels\work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib` (`615,108,365` bytes)
    - `d:\playground\swap2-hotwheels\work\pack\android-pack\shaders\v-ae007b6c56ae\inputs.tsv` (`game=0400DBB02626E000`, `inputs=dfea5181cace`)
- **Unstamped reference shader build & split tables**: `d:\playground\swap2-hotwheels\work\pack\shaders\`
  - `pkg/` (split NVN2 shader package)
  - `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv`, `pso_pairs.tsv`
  - `lib\v-56169c5a249b\dmsh_vk.lib`, `index.json`, `_vk_build.json`, `vk_delta.tsv`, `inputs.tsv`
  - `ue_work\archives\ShaderArchive-{Global,hotwheels3_Chunk0}-SF_GLSL_SWITCH2-SP_GLSL_SWITCH2.ushaderbytecode`
- **Staged Windows toolchain** (`Swap2-Native/` left 100% untouched): `d:\playground\swap2-hotwheels\tools\`
  - `spirv-val.exe` + `SPIRV-Tools*.dll` + `libSPIRV-Tools-shared.so` (conda-forge `spirv-tools 2026.5`)
  - `dmsh_xlate_win\dmsh_xlate.cmd` + DLLs (`.NET 10.0.11` wrapper matching `dmsh_chain.lock`)
  - `apk-0.2.7-tools\` (extracted `assets/pack/tools.zip` from `swap2-native-0.2.7-beta.apk`)
  - `run_vk_build_win.py` (Windows `os.pread` + `O_BINARY` + `@keyfile` launcher for unmodified `vk_android_build.py`)
  - `build_shaders_parallel.py` (8-worker sharded parallel driver bypassing CPython GIL in `vk_android_spv.py`)
- **Windows toolchain audit**: `d:\playground\swap2-hotwheels\work\pack\toolchain_readiness.md`

## 2. Code Rewrite Results (`0.2.7-beta` `pack_android.py --in-process --no-shaders`)
- Packed with `tools\apk-0.2.7-tools\scripts\pack_android.py` so `*.android.key`, `ue_cvar.py` (5 safe cvars), and `game_profile.tsv` match `swap2-native-0.2.7-beta.apk` (`com.swap2native`) byte-for-byte.
- **0 `[RED]` lines** across all 3 modules:
  - **`main`** (`e23ebab4466a4e0105140f2196f75e67`, 377.0 s):
    - `ue_cvar.py`: `rhi.SyncInterval` (`0xbd08b10`), `r.Streaming.PoolSize` (`0xbe54b60`) — both `< 32` chars (avoids `0.2.7-beta` `libnxhost.so` fatal `UE_CVAR` length abort).
    - `ue_malloc.py`: `FMallocBinned3` ctor `0xac100`, call `0x13570` cut → NOP + `OBS_UE_MALLOC`, vtable `0x8644090`, slot `26` (`0x1a`).
    - `ue_region.py`: reserved at `0x13550` in `nninitStartup` (`0x130c0`), size store at `0x1354c` → `OBS_UE_REGION`.
    - Sites: `plain 95836, cond 3280, tpidr_r 880, pcrel 272, br 30, sp 6, obs 2, spin 201`; `cuts 1, obs 2, gates 203, patch 4,546,324 B, PATCH_OFF -0x5c0000`.
  - **`subsdk0`** (`2f1ad4154aecbb0c128030906af67685`, 1.4 s): `plain 2369, cond 15, pcrel 10, br 1, spin 5`; `cuts 0, obs 0, gates 5, patch 108,972 B, PATCH_OFF 0x150000`.
  - **`sdk`** (`820cd7d096aac448693f504400cc2375`, 9.6 s): `4` key-A PAC → key B; `cuts 2` (`sdk_patches.py` `AddressRegionManager` node area `0x3fe00000 → 0x3e00000`); `obs 5` (`VammManager` + `StandardAllocator`); `svc 57, cntpct 43, ctr 2, spin 5`; `gates 110, patch 819,060 B, PATCH_OFF 0x1000000`.
  - **NROs**: `nro_collect.py` found `EOSSDK-Switch2-Shipping.nro` (online SDK) and refused it cleanly (0 runtime NROs to rewrite).

## 3. Shader Decode, Split & Vulkan Library Build Results
- **Decode**: `uepak.job(..., decode=ooz.decompress)` via `pyooz 0.0.8` decoded both IoStore v8 Oodle Mermaid (`8C 0A`) shader archives in **1.59 s** (50,363 raw entries, 0 errors).
- **Split**: `shader_split.py` (`DM_UE_SHADERS`, `J=1`, empty RomFS dir so 15.5 GB `.ucas` is not loaded into RAM) split **42,919 unique NVN2 shaders** (`5,275 cs`, `2 gs`, `23,745 ps`, `13,897 vs`; `36,420 game`, `6,499 global`; `5,275` compute facts; `27,794` variation pairs with a 2-PS cover; **0 `[RED]` lines**).
- **Vulkan SPIR-V Build**: 8-worker parallel `vk_android_build.py` (349.4 s total):
  - **42,914 / 42,919 shaders OK (99.988%)**: `vs 13,897/13,897 (100%)`, `ps 23,745/23,745 (100%)`, `gs 2/2 (100%)`, `cs 5,270/5,275 (99.91%)`.
  - Only **5 compute shaders** failed translation (`NotSupportedException: Ampere instruction ... is not implemented` in Ryujinx).
  - **55,735 SPIR-V modules** (`base 42,914`, `uint 9,641`, `uint_mixed 2,966`, `shuffle_lds 214` for Turnip), `615.1 MB` compressed (`2,832.1 MB` raw SPIR-V), `0` unrecognized binding kinds.
- **`0.2.7-beta` Header Stamp & Validation**:
  - Restamped header fields per `ShaderLibs.copyStamped` (`chain="6ea0b915c664"`, `vk_chain="ae007b6c56ae"`, verified `abi="7e14cf450ab9"`) into `android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib` so `PackFind.shaderTier()` marks the external profile's pack `READY` automatically.
  - Verified via `vk_android_build.py --check`: **all 55,735 / 55,735 modules decompress and pass `spirv-val --target-env vulkan1.3` (exit 0)**.
