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

## 4. `ALdg` + Upstream `BindlessElimination (4a0551e4)` + `Workgroup ArrayStride` Full Rebuild (2026-12-29)
- Rebuilt `tools\dmsh_xlate_fixed\dmsh_xlate.dll` (`0` warnings, `0` errors) from `tools\ryujinx_fixed\` (copied from `Swap2-Native` HEAD `173910c`, which already includes upstream `BindlessElimination.cs` `4a0551e4` + `Workgroup ArrayStride` fixes) + `tools\patches\ryujinx-aldg-pred-ra-clobber.patch`.
- Full clean rebuild of all **42,919** shaders (`Fresh results count: 0`, 403.1 s via 8-worker `tools\build_shaders_parallel.py`):
  - **42,914 / 42,919 OK (99.988%)**: `vs 13,897/13,897`, `ps 23,745/23,745`, `gs 2/2`, `cs 5,270/5,275` (`5` unsupported Ampere `0x394` CS; `0` `spirv-val failed`).
  - **0** `Failed to find handle source for bindless access` errors across all 42,914 shaders (`1,398` phi bindless handles resolved: `779` 1-way, `323` 2-way, `293` 3-way, `3` 4-way; `084f9881c2db1bc1` has 14 bindings incl. 9 `tex_ubo+samp_ubo` + 1 `img_ubo`).
  - Stamped `d:\playground\swap2-hotwheels\work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib`:
    - Size: **`622,612,525` bytes** (`2,875.5 MB` raw SPIR-V)
    - SHA-256: **`44A54C15C51D5558A89D4EEC5D8616EDFD89EFCF2A6B0ECE2D51248256C320AD`**
    - Header: `chain=6ea0b915c664`, `vk_chain=ae007b6c56ae`, `abi=7e14cf450ab9`, `game=0400DBB02626E000`, `inputs=dfea5181cace`
  - Verified via `vk_android_build.py --check`: **all 55,735 / 55,735 modules decompress and pass `spirv-val --target-env vulkan1.3` (`EXIT 0`)**.

## 5. `ryujinx-ubo-tex-samp-order.patch` Incremental Rebuild (3,122 Swapped Shaders, 2026-12-29)
- Applied `tools\patches\ryujinx-ubo-tex-samp-order.patch` cleanly to `tools\ryujinx_fixed\` (`BindlessElimination.cs`) and rebuilt `tools\dmsh_xlate_fixed\dmsh_xlate.dll` (`0` warnings, `0` errors).
- Deleted ONLY the `3,122` `.r` files from `work\bindless\swapped_3122_keys.txt` (`3,072` non-VS + `50` VS) and rebuilt via `tools\build_shaders_parallel.py` (`140.4 s`, `EXIT 0`).
- Verification across all **42,914** shaders in `index.json`:
  - `Failed to find handle source for bindless access`: **0**
  - `tex_ubo+samp_ubo` with `off > soff`: **0 shaders / 0 bindings** (down from `3,122` / `12,607`)
  - Same-offset `tex_ubo`/`samp_ubo` conflicts: **2,465 → 12** (only 12 `ps_game.bin#1735..1864` cross-pair overlaps, all `off < soff`)
  - All 8 Garage lighting/SSR/SkyLight/Shadow/Translucency/TAAU shaders (`084f9881c2db1bc1`, `4dd87ffbbbd7bc24`, `60ac2962f0c345b0`, `89b3968b29b9d449`, `ed6648ae4724dd03`, `c7aeed38343db76d`, `ef4f13e272fa6417`, `f6b40c2020536b61`) verified `off <= soff`.
- Stamped `d:\playground\swap2-hotwheels\work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib`:
  - Size: **`622,567,436` bytes**
  - SHA-256: **`306E5D939083DD6BBF90F9FF6C8509419D4FF06F5D84D6A37C55B48D508FD9AA`**
  - Header: `chain=6ea0b915c664`, `vk_chain=ae007b6c56ae`, `abi=7e14cf450ab9`, `game=0400DBB02626E000`, `inputs=dfea5181cace`
  - Verified via `vk_android_build.py --check`: **all 55,735 / 55,735 modules decompress and pass `spirv-val --target-env vulkan1.3` (`EXIT 0`)**.


## 6. Boot9 Graphics Shader ABI Fixes (`DMSH_VK_DIM_UINT` + `DMSH_VK_BF_FETCH1D`)
- **Applied**: `work/bindless/patch_vk_results.py --apply` over `work/pack/shaders/lib/v-56169c5a249b/results/` (report: `work/pack/boot9_patch_apply_report.json`):
  - **14,402 shaders updated**: **14,122** `DMSH_VK_BF_FETCH1D` (`flags |= 0x4` on `KIND_TEX_UBO` wrapped 1D fetches across `vs`/`ps`/`cs`), **2,731** graphics `OpTypeImage(u32)` + `DMSH_VK_DIM_UINT` (`dim |= 0x80`, **3,331** retyped SPIR-V variants validated with `spirv-val --target-env vulkan1.3`, `0` fail, `0` retype errors), **2,451** with both.
  - Stencil `.y`-only readers (`2cc04610ad5f94ea`, `4c460737558ab9d2`, `745511698b295112`) preserved untouched (`flags=0x0, dim=0x1`).
- **Repacked & Restamped Output**:
  - `work/pack/android-pack/shaders/v-ae007b6c56ae/dmsh_vk.lib` (`647,115,660` B, SHA-256 `3907C1A18631989C85395B41972B7EDCA3B8AD99DCBCE20CCEDED55702764C1D`, header `chain=6ea0b915c664`, `vk_chain=ae007b6c56ae`, `abi=7e14cf450ab9`, `42,914` entries, `55,735` modules).
  - Binary binding spot-checks in final stamped `dmsh_vk.lib`:
    - `016a3350bb52b81a` (`vs`): `b=2,3` `flags=0x4, dim=0x1` (`BF_FETCH1D`).
    - `4dd87ffbbbd7bc24` (`ps`), `60ac2962f0c345b0` (`ps`): `b=258` `flags=0x0, dim=0x81` (`DIM_UINT | 2D`).
    - `4088316610fc8b84` (`ps`): `b=260` `flags=0x0, dim=0x81` (`DIM_UINT | 2D`).
    - `c7aeed38343db76d` (`ps`): `b=261(dim=0x81)`, `b=263(flags=0x4,dim=0x81)`, `b=265(dim=0x82)`, `b=267(dim=0x89)`, `b=268(flags=0x4,dim=0x1)`.
    - `2cc04610ad5f94ea` (`ps`): `b=257(flags=0x0, dim=0x1)` (unchanged).
  - Verified via `vk_android_build.py --check`: **all 55,735 / 55,735 modules decompress and pass `spirv-val --target-env vulkan1.3` (`EXIT 0`)**.


## 7. Boot10 `main` NSO Rebuild (`CopySharedMips` CPU Tail-Copy Fix)
- **Command**: `tools/apk-0.2.7-tools/scripts/pack_android.py --in-process --code-only --out work/pack/android-pack "<nup>"` (`DM_GAMES_DIR=\playground\swap2-hotwheels\work\profile`, `DM_REWRITE_J=1`, `EXIT 0`; `main` 534.0s, `sdk` 11.7s, `subsdk0` reused).
- **Rewrite Verification (`0` `[RED]` across all logs)**:
  - `main` (`e23ebab4466a4e0105140f2196f75e67`): `cuts 10, obs 2, gates 203, PATCH_OFF -0x5c0000`, safe `UE_CVAR`s (`rhi.SyncInterval`, `r.Streaming.PoolSize`), `FMallocBinned3` (`0xac100`, `0x13570`, slot 26), engine region (`0x13550`).
  - `main.patched.bin`: `171,056,916` B, SHA-256 `712D62A1A0E12B8680D742CA43917B1131DFF6714D40D6253E01501DE95B89C1`, `main.android.key` = `748d300b083a1904cca469c6d2fe13a574e09a7c51f0187672a4cc45559f5dfd target=android`.
  - Binary Capstone verification in `main.patched.bin`: `0x141a980` = `b #0xac200` (exact match), `0xac200..0xac4e0` = all `184/184` instructions (`736` B) bit-for-bit identical to `main.cuts.tsv`.
  - `sdk.patched.bin`: `17,596,276` B, SHA-256 `C9AF9D46802761879DF3C4DC2208374FD0B65AA95D489457DF05DBF11908478B` (`cuts 2, obs 5, gates 110`).
  - `pack.tsv` (`shaders\tshaders/v-ae007b6c56ae/dmsh_vk.lib`), `game_profile.tsv`, and `shaders/v-ae007b6c56ae/dmsh_vk.lib` preserved intact. `Swap2-Native/` git status clean.


## 8. Boot11 `main` NSO Rebuild (Cut #4: Pure-Texture NVN2 Pool Separation)
- **Command**: `tools/apk-0.2.7-tools/scripts/pack_android.py --in-process --code-only --out work/pack/android-pack "<nup>"` (`DM_GAMES_DIR=\playground\swap2-hotwheels\work\profile`, `DM_REWRITE_J=1`, `EXIT 0`; `main` 474.8s, `sdk` 11.3s, `subsdk0` reused).
- **Rewrite Verification (`0` `[RED]` across all logs)**:
  - `main` (`e23ebab4466a4e0105140f2196f75e67`): `cuts 21, obs 2, gates 203, PATCH_OFF -0x5c0000`, `ue_cvar` (`rhi.SyncInterval`, `r.Streaming.PoolSize`), `ue_malloc` (`0xac100`, `0x13570`, slot 26), engine region (`0x13550`).
  - `main.patched.bin`: `171,056,916` B, SHA-256 `81D6EC19502F6D5C522F8532F1684CF805D855D4D81003F408465727F7742B1A`, `main.android.key` = `856e3d5c9a660aa9eb63b0dbd1d2086bb04cb8122b7bb24c275b2c127188cd70 target=android`.
  - Binary Capstone verification in `main.patched.bin`: **20/20** custom `CUTS` match bit-for-bit (`CopySharedMips` `0x141a980` + 184-insn cave `0xac200..0xac4e0`, Cut #4 10 single-word edits `0x13ba078/0x13c42cc/0x13e308c/0x13e2d08/0x13bb7d8/0x13bb84c/0x13ba620/0x13d02d4/0x13d0540/0x13d0650` + 42-insn cave `0xac4e0..0xac588`) and `0x13570` (`OBS_UE_MALLOC`) intact.
  - `sdk.patched.bin`: `17,596,276` B, SHA-256 `C9AF9D46802761879DF3C4DC2208374FD0B65AA95D489457DF05DBF11908478B`, `sdk.android.key` = `f5f60db3e20c824cf09b11579b6c95de78bd65e074986b950e14872324019446 target=android`.
  - `subsdk0.patched.bin` (`CD81A819...`), `pack.tsv`, `game_profile.tsv`, and `shaders/v-ae007b6c56ae/dmsh_vk.lib` (`3907C1A1...`) preserved untouched; `Swap2-Native/` git status clean.


## 9. Boot13 Zero-Copy `UNIFORM_TEXEL_BUFFER` (`VkBufferView`) Rewrite (`FETCH1D` Elimination for VS/FS)
- **Applied**: `work/bindless/patch_fetch1d_to_tbuf.py --apply --jobs 12` over `work/pack/shaders/lib/v-56169c5a249b/results/` (30.1s):
  - **12,030 shaders converted** (`10,913` VS / `21,598` bindings + `1,117` FS / `1,234` bindings = **`22,832` zero-copy `IMG_UBO + UNIFORM_TEXEL_BUFFER` bindings**, `12,446 / 12,446` modules `spirv-val --target-env vulkan1.3` PASS, `0` FAIL, `0` rewrite errors).
  - Remaining `DMSH_VK_BF_FETCH1D`: `0` VS, `0` FS, `5,563` CS (preserved for CS `img_retype_of`).
- **Repacked & Restamped Output**:
  - `work/pack/android-pack/shaders/v-ae007b6c56ae/dmsh_vk.lib`: **`681,721,308` B**, SHA-256 `CFAA262DDCCCDDAC907EA45AD6774D8DD8C28BBBA34C2BD52F60942BE3015417` (previous `boot9` SHA-256 `3907C1A1...`), header `chain=6ea0b915c664`, `vk_chain=ae007b6c56ae`, `abi=7e14cf450ab9`, `42,914` entries, `55,735` modules.
  - Binary binding spot-checks in final stamped `dmsh_vk.lib`:
    - `016a3350bb52b81a` (`vs`): `b=2,3` `k=23(IMG_UBO), d=4(UNIFORM_TEXEL_BUFFER), f=0x0, dim=0x5(BUFFER), sk=0, sr=-1, so=0xffff`.
    - `c7aeed38343db76d` (`ps`): `b=263` `k=23, d=4, f=0x0, dim=0x85(UINT|BUFFER)`, `b=268` `k=23, d=4, f=0x0, dim=0x5(FLOAT|BUFFER)`; `b=261(0x81), 265(0x82), 267(0x89)` preserved.
    - `4dd87ffbbbd7bc24`, `60ac2962f0c345b0` (`b=258 dim=0x81`), `4088316610fc8b84` (`b=260 dim=0x81`), `2cc04610ad5f94ea` (`b=257 dim=0x1`) preserved.
  - Verified via `vk_android_build.py --check`: **all 55,735 / 55,735 modules decompress and pass `spirv-val --target-env vulkan1.3` (`EXIT 0`)**. `Swap2-Native/` git status clean.


## 10. Boot15 Subgroup Half-Shuffle SSA Promotion (`vka_spv_shuffle_halves` Unlock)
- **Applied**: `work/bindless/patch_shuffle_halves_vars.py --apply` over `work/pack/shaders/lib/v-56169c5a249b/results/` (5.88s):
  - **141 shaders / 143 modules / 14,784 shuffles** promoted from single-store `Function` variables to pure SSA (`139` CS / `139` modules / `14,528` shuffles + `2` PS / `4` modules / `256` shuffles; `143 / 143` `spirv-val --target-env vulkan1.3` PASS, `0` FAIL, `0` rewrite errors).
  - Includes `3dbb0b2e5a3c11e6` (`512/512` `direct 0->512`, `421,876` B uncompressed) and all 5 `512`-shuffle LocalExposure CS permutations (`f981198d`, `e375e552`, `3dbb0b2e`, `3a97b594`, `10f16a35`).
- **Repacked & Restamped Output**:
  - `work/pack/android-pack/shaders/v-ae007b6c56ae/dmsh_vk.lib`: **`684,767,260` B**, SHA-256 `E03248648E4856ED0F71A2CBEAD91516B2C0A5F03451D851BC027E2A9E039637` (prev `boot13` `CFAA262D...`), header `chain=6ea0b915c664`, `vk_chain=ae007b6c56ae`, `abi=7e14cf450ab9`, `42,914` entries, `55,735` modules.
  - All `boot9`/`boot13` bindings preserved unchanged (`21,598` VS + `1,234` FS `IMG_UBO+UNIFORM_TEXEL_BUFFER`; `0` VS/FS + `5,563` CS `BF_FETCH1D`).
  - Verified via `vk_android_build.py --check`: **all 55,735 / 55,735 modules decompress and pass `spirv-val --target-env vulkan1.3` (`EXIT 0`)**. `Swap2-Native/` git status clean.


## 11. Boot16 `main` NSO Rebuild (Cut #5: Offline Startup Popup Elimination)
- **Command**: `tools/apk-0.2.7-tools/scripts/pack_android.py --in-process --code-only --out work/pack/android-pack "<nup>"` (`DM_GAMES_DIR=\playground\swap2-hotwheels\work\profile`, `DM_REWRITE_J=1`, `EXIT 0`; `main` 426.9s, `sdk` 9.5s, `subsdk0` reused).
- **Rewrite Verification (`0` `[RED]` across all logs)**:
  - `main` (`e23ebab4466a4e0105140f2196f75e67`): `cuts 23, obs 2, gates 203, PATCH_OFF -0x5c0000`, `ue_cvar` (`rhi.SyncInterval`, `r.Streaming.PoolSize`), `ue_malloc` (`0xac100`, `0x13570`, slot 26), engine region (`0x13550`).
  - `main.patched.bin`: `171,056,916` B, SHA-256 `C3F12F4427064FCE7C54153DED8A095D94F30B361335A841873C4239A8117D96`, `main.android.key` = `54596bde5ef2c8b2b3668e5d630160e459f27bb31da80f74969626cd9eea0a6e target=android`.
  - Binary Capstone verification in `main.patched.bin`: **22/22** custom `CUTS` match bit-for-bit, including Cut #5 (`0x04bcf274`: `mov w8, #0`; `0x0531f240`: `ldur x1, [x0, #0x64]; mov w2, wzr; mov w3, wzr; b #0x405c86c`), Cuts #1–#4, and `0x13570` (`OBS_UE_MALLOC`) intact.
  - `sdk.patched.bin`: `17,596,276` B, SHA-256 `C9AF9D46802761879DF3C4DC2208374FD0B65AA95D489457DF05DBF11908478B`, `sdk.android.key` = `43484a416940846ce57e545a89af25c63198713781f6ff2c48aec71455ff3a05 target=android`.
  - `subsdk0.patched.bin` (`CD81A819...`), `pack.tsv`, `game_profile.tsv`, and `shaders/v-ae007b6c56ae/dmsh_vk.lib` (`E0324864...`) preserved untouched; `Swap2-Native/` git status clean.

## 12. Boot17 `main` NSO Rebuild (Updated Cut #5B: `0x04bb34b4` — BOTH Offline Popups Eliminated)
- **Command**: `tools/apk-0.2.7-tools/scripts/pack_android.py --in-process --code-only --out work/pack/android-pack "<nup>"` (`DM_GAMES_DIR=\playground\swap2-hotwheels\work\profile`, `DM_REWRITE_J=1`, `EXIT 0`; `main` 413.0s, `sdk` 9.4s, `subsdk0` reused).
- **Rewrite Verification (`0` `[RED]` across all logs)**:
  - `patches.py` SHA-256: `D971F1A4B7D5978A3D5EF4BD0B590EA11CF9D8ED00A03376926EB170738C3B2A` (`0x0531f240` reverted; Cut #5A `0x04bcf274` kept; Cut #5B updated to `0x04bb34b4` 64 B inline `CANCEL` path).
  - `main.patched.bin`: `171,056,916` B, SHA-256 **`0768DF4F3EE77180A0408C714E564E658E799CFB2F7F1F9C0F4636C9A9FAE03A`**, `cuts 23, obs 2, gates 203, PATCH_OFF -0x5c0000`.
  - Capstone verified `0x04bcf274` (`mov w8, #0`), `0x04bb34b4..0x04bb34f4` (16 insns inline `CANCEL` ending in `b #0x4bb3710`), and `0x0531f240` reverted (`pacibsp; sub sp, sp, #0x140`).
  - `sdk.patched.bin` (`C9AF9D46...`) and `shaders/v-ae007b6c56ae/dmsh_vk.lib` (`E0324864...`) unchanged.
- **Live S23 Verification (`boot17`, `work/device/boot17_{title2,t5,t15,t30,t45}.png`, `boot17.log`)**: **PASS** — pressing `A` **once** on `PRESS ANY BUTTON` skipped **BOTH** offline network popups completely and went straight to `SETTINGS / INTERFACE` (`+ Continue`) at `30.1 FPS`, `33.2 ms`, `RAM 1,706 MB`, `SoC 39.1°C`, `save size 674.2 KB` intact, `0` crashes.
