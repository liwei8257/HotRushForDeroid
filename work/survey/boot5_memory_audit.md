# `boot5` OOM Memory Audit & Lossless `0.2.7-beta` Host Switches

Source log: `d:\playground\swap2-hotwheels\work\device\app_logs\0400DBB02626E000-20261228-183240.log`  
Device: Samsung Galaxy S23 (`RFCW7171HKF`, SM8550 / Adreno 740 Turnip `1.4.370`, `MemTotal = 7,074 MiB`, `SwapTotal = 4,096 MiB`)  
Target: `0400DBB02626E000` (Hot Wheels Infinite Rush, UE `5.7.4`, `swap2-native-0.2.7-beta.apk`)

---

## 1. Exact OOM Peak Breakdown (`t=7880` Title → `t=7981` Frame 4,526 OOM)

`boot5` ran 163 s (4,526+ frames, 0 `SIGSEGV`, 0 `FATAL`), cleared Title Screen and EOS, and was killed by Android `ActivityManager mem-pressure-event` (`lmkd`) during the 18 s 3D Hot Wheels City open-world load (`t=7963 → t=7981`).

| Stage | CPU Anon + Swap | Unreal Heap Peak (`FMallocBinned3`) | Placed Vulkan Pools (DMA-BUF) | Vulkan Image Memory (Committed / Live) | Scratch | Kernel `MemAvailable` / Free |
|---|---:|---:|---:|---:|---:|---:|
| Title Screen (`t=7880`) | `1,242 + 0 = 1,242 MiB` | `1.75 GB` | `573 MiB` (`187` whole, `0` parts) | `294 MiB` (`5` blocks `160` + `16` ded `134`; `218` live / `200` GPU-written) | `64 MiB` | `1,754 MiB` |
| Spike #1 (`t=7971`, CPU load) | `2,008 + 46 = 2,054 MiB` | **`3.14 GB`** (`+1.39 GB`) | `560 MiB` | `454 MiB` (`10` blocks `320` + `15` ded `134`; `285.5` used) | `64 MiB` | `1,110 MiB` |
| Spike #2 (`t=7974`, GPU imgs) | `1,580 + 266` → climbing | `3.14 GB` | `1,140 MiB` | **`1,055 MiB`** (`10` blocks `320` + **`22` ded `735`**; **`842` live / `806` GPU-written**) | **`233 MiB`** (transient) | dropping fast |
| **OOM Kill (`t=7981`, f=4526)** | **`367 + 1,509 = 1,876 MiB`** (RSS `473`, swap PSS `1,477`, `695k` major faults) | **`3.14 GB`** | **`1,686 MiB` (`1.66 GiB`)** (**`439` pools whole, `0` by parts**; `14` unplaced = `0.03 GiB`) | **`932 MiB`** (`7` blocks `224` [`201` used by 451 imgs] + **`19` ded `708`**; `802` live / **`799` = 99.6% GPU-written**) | `64 MiB` | **free `74 MiB`**, swap free `1,193/4,096 MiB` → **LMK kill** |

### Why Each Contributor Grew Unchecked
1. **Unswappable Placed Vulkan Pools = `1,686 MiB` (`+1,196 MiB` during load, `439 pools whole, 0 by parts`)**:
   - `vka_mem.c:1123`: `DM_VK_PLACE_PART_MB` defaults to `1024 MiB` (and `game.tsv` has no `low_ram_place_part_mb`). Every UE5 pool `< 1 GiB` was placed **whole** as unswappable DMA-BUF via `vka_fd_alias` (`can_place()` supports `V.placed || V.fd_alias`).
   - `vka_mem.c:2003`: `DM_MEM_FILEBACK_MB` defaults to `64 MiB`, skipping `< 64 MiB` texture pools; whole-pool placement cut `3,864.4 MiB` out of file-backing, leaving only **`32.0 MiB`** file-backed at OOM.
2. **Unswappable Vulkan Images = `932 MiB` committed (`708 MiB` in 19 dedicated images + `224 MiB` in 7 blocks)**:
   - Between `t=7973` and `t=7974`, dedicated images jumped from `14 (119 MiB)` → `22 (735 MiB)`: **+8 images = `+616 MiB` (~77 MiB avg each)**, all flagged `GPU-written` (`99.6%` of live image bytes). Likely UE5 Virtual Texture physical cache pools, RDG transient/shadow/reflection atlases, and GPU-copied streaming textures.
   - **Why `DM_VK_RAM_SAVER=1` evicted `0 (0 MiB)`**:
     1. Default `DM_VK_RAM_BUDGET_MB` is `70% of MemTotal = 4,952 MiB`, which is higher than the ~`4.5 GiB` total footprint where Android LMK kills the app on a 7 GB device.
     2. `vktl_saver_evictable` and `vka_tex.c:2495` never evict `gpu_owned` images unless `DM_VK_IMG_SUPERSEDE=1` (default `0`, lossless for aliased RDG/transient storage) is enabled.
   - **Block slack**: At `t=7973`, `114.3 MiB` sat unused ("free in blocks") just below the default `DM_VK_IMG_DRAIN_MB=128` compaction trigger.
3. **CPU Unreal Heap (`FMallocBinned3`) = `3.14 GB` peak (`1,876 MiB` anon+swap at OOM)**:
   - Open-world asset deserialization spiked `+1.39 GB` (`1.75 → 3.14 GB`), pushing `1.51 GiB` into ZRAM (`695,283` major faults).
4. **Total Unswappable GPU DMA-BUF alone ≈ `2.68 GiB`** (`1,686 MiB` pools + `932 MiB` images + `64 MiB` scratch), leaving `< 4.4 GiB` for Android OS + ZRAM compressed pool + `1.88 GiB` process anon/swap on `7,074 MiB` RAM.

---

## 2. Verified Lossless `0.2.7-beta` Host Switches (Zero Visual Loss, Zero Impact on 16 GB Y900)

All env var strings verified present verbatim in `downloads/swap2-native-0.2.7-beta.apk` (`lib/arm64-v8a/libnxhost.so`) and checked against `Swap2-Native/dm/gfx/vk_android/{vka_mem.c,vka_tex.c,vka_lowram.h}`.

### Shared Profile (`game.tsv` / `patches.py` / `android-pack`)
- **Keep 100% UNCHANGED** (full Switch 2 `app_pool = 0x240000000` / 9 GiB preserved; note `vka_lowram.h:6` also confirms `low_ram_app_pool_mb` is not ported in Swap2-Native).
- Later (after `boot6` validation), `low_ram_place_part_mb` in `game.tsv` is automatically gated on `MemTotal <= 12 GiB` (`VKLR_MEM_TOTAL_MAX`), so it never touches 16 GB Y900 and does not invalidate `main.patched.bin` (`build_rows()` ignores it).

### Recommended `env-0400DBB02626E000.txt` Additions for S23 `boot6` (100% Lossless)
```ini
# Partial pool placement (<=12 GiB gated; works with Turnip vka_fd_alias)
DM_VK_LOW_RAM_PART_MB=16
DM_VK_PLACE_GRANULE_MB=4

# File-back >=16 MiB texture pools (default 64); pairs with partial placement
DM_MEM_FILEBACK=1
DM_MEM_FILEBACK_KINDS=shader,texture
DM_MEM_FILEBACK_MB=16

# Lossless GPU image memory hygiene (transient RDG aliasing + earlier block compaction)
DM_VK_IMG_SUPERSEDE=1
DM_VK_IMG_DRAIN_MB=48

# Realistic RAM saver budget for 7,074 MiB MemTotal (default 4,952 MiB never fired; lossless)
DM_VK_RAM_SAVER=1
DM_VK_RAM_BUDGET_MB=3600

# Free idle SPIR-V VkShaderModules sooner during open-world load burst (default 30s)
DM_VK_MOD_IDLE_S=15

# Optional diagnostic (0 visual/RAM cost) to log exact dimensions/formats of the 19 dedicated images:
DM_VK_IMGSTAT=1
```

### Explicitly Do NOT Set for `boot6`
- **Do NOT raise `DM_VK_IMG_PARK`** (keep default `2`; raising to `16` expands `park_cap` 32→256 and retains finalized transient GPU targets longer during load spikes).
- **Do NOT set `DM_VK_IMG_GPU_AVAIL_MB`** (lossy: `vka_tex.c:2520` evicts live GPU-written images and recreates them empty). Keep as emergency last resort only.
- **Do NOT set `DM_VK_TEX_SOFT`** yet (drops mip 0; test lossless switches + `@ue5-config`'s lossless cache trims first per #67).
- **Do NOT set `DM_MEM_CAP_GB`** (Mac/iOS self-exit cap, does not reduce RAM).

### Estimated Savings (`boot6` on 8 GB S23)
- Host lossless switches alone (`PLACE_PART_MB=16` / `GRANULE=4` + `FILEBACK_MB=16` + `IMG_SUPERSEDE=1` + `IMG_DRAIN_MB=48` + `RAM_BUDGET_MB=3600`): **`~0.6–1.1 GiB`** off unswappable DMA-BUF + block slack (exact partial-placement gain depends on how sparse UE5's NVN pools are).
- Combined with `@ue5-config`'s lossless UE5 cache trims (unused VT/Lumen/VSM/RT overhead, tighter streaming GC, modest pool sizing): **`~1.5–2.2 GiB` total reduction**, bringing S23 peak from OOM (`~4.56 GiB` process+DMA-BUF) down to `~2.4–3.0 GiB`, safely inside 7,074 MiB `MemTotal`.

---

## 3. `boot6` Follow-Up Audit (`0400DBB02626E000-20261228-184907.log`, Frame 6,793 / 282.61 s)

### Stage-1 Measured Gains (`boot5` → `boot6`)
- **Exit cause**: Pure `lmkd (freelimit)` OOM at `18:53:52.166` (0 `SIGSEGV`, 0 `FATAL`), after reaching **282.61 s / frame 6,793** (nearly 2× `boot5`'s 163 s / 4,526 frames).
- **Unreal CPU heap peak**: `3.14 GB` → **`2.26 GB`** (`-880 MiB`).
- **Live Vulkan images**: `842 MiB` (`932` committed) → **`603 MiB` peak (`569 MiB` post-prune)** (`-239 to -329 MiB`; `3×13328²` VT pools dropped from `527` pool + `519` img → `124` pool + `~124` img).
- **Total Vulkan GPU memory**: `~2,682 MiB` → **`2,270 MiB`** (`-412 MiB`; at L2139 just 3 s earlier it was only **`1,678 MiB`**).
- **Guest alias peak**: `+3.61 GB` → **`+3.04 GB`** (`-570 MiB`).
- **Verified host switch actions**:
  - `DM_VK_IMG_DRAIN_MB=48`: emptied **2 blocks (`-64 MiB`)** in `0.45 ms` (`L2082`).
  - `DM_VK_RAM_BUDGET_MB=3600`: pruned **55 CPU-backed images (`-34 MiB`)** with `0` remakes (`L2179–2182`).
  - `DM_VK_MOD_IDLE_S=15`: freed **198 idle SPIR-V modules** in `0.1 ms`.

### Root Cause of `1,602 MiB` Placed Pools (`540 pools whole, 0 by parts`)
1. `DM_VK_LOW_RAM_PART_MB=16` **did activate** (`L207–208`, `L213`: `placed by parts of 4 MiB ... pools of 16 MiB and more`).
2. **Why `0 by parts` at OOM**:
   - **~97% of the 540 pools are `< 16 MiB`** (average **`2.86 MiB`** across `1,546 MiB` — UE5 `FNVNMemoryAllocator` creates hundreds of `0.5–8 MiB` vertex/index/uniform/Nanite/texture sub-pools).
   - **All 17 pools `>= 16 MiB` (`523 MiB` total) were promoted to `whole` immediately**:
     - **11 pools (`203 MiB`: ten `16 MiB` + one `43 MiB`)**: UE5 called `nvnMemoryPoolGetBufferAddress(pool)` (`(the pool's address)`, `hle_nvn.c:624`) → requests entire pool range → forced whole.
     - **6 pools (`320 MiB`: `32 + 41 + 41 + 41 + 32 + 133 MiB`)**: UE5 allocates dedicated 1:1 pools for large textures AND flags them **`pool flags 0x64` (`CPU_UNCACHED | GPU_CACHED | SHADER_CODE`)** (`L2173`). Because of bit `0x40 = SHADER_CODE`, `hle_nvn.c:923` (`shp_use(SHK_TEX) == 2`) calls `mtl_pool_place(o->mem, o->L.size, "a texture in a shader-code pool")`, and since each texture spans 100% of its pool, `vkp_part()` places it whole!
   - **2× Memory Multiplier**: Every `SHADER_CODE`-flagged large texture pool pays **2× unswappable DMA-BUF** (both the placed NVN pool AND the Vulkan `VkImage`). Example: `serial 32281` Reflection Capture cubemap array (`128×128×774`) = **`133.0 MiB` placed pool + `160.2 MiB` `VkImage` = `293.2 MiB`**!

### Host-Side Verdict for Stage-2 Discussion (`boot7`)
- **Host lossless switches are already ~95% maximized**:
  - Lowering `DM_VK_PLACE_PART_MB` below 16 MiB (`DM_VK_LOW_RAM_PART_MB` clamps at `>=16` in `vka_tex.c:2290`) will NOT meaningfully reduce `1,602 MiB` because full-pool `(the pool's address)` and 1:1 full-pool textures still promote whole, while splitting small buffer pools risks temporary 2× `DM_VK_PLACE_JOIN_MB` spikes.
  - Do NOT set `DM_VK_PLACE_SHADER_POOLS=1` (worse: places shader-code pools eagerly).
  - Do NOT set `DM_VK_IMG_GPU_AVAIL_MB` (lossy: recreates evicted GPU-written images empty).
  - Optional minor lossless host tweak: lower `DM_VK_RAM_BUDGET_MB=3600 → 3000` (triggers earlier lossless CPU-backed texture prune during the final surge).
- **Highest-leverage remaining levers (for user discussion)**: UE5 `8gen2-8gb` config trims that hit the **2× `SHADER_CODE` pool + `VkImage` multiplier** (starting with `r.ReflectionCaptureResolution=64` for `~220 MiB` total savings), plus modest `Streaming.PoolSize` / `Nanite.Streaming.StreamingPoolSize` adjustments — keeping `game.tsv`, `patches.py`, and `y900-16gb-1080p30` **100% lossless & untouched**.
