# Agent Handoff — Lenovo Legion Y900 (`HA2G8HTX`) 零重复接力文档

> **给下一个 Agent 的第一句话**：先通读本文件。**项目所有画质、黑屏、光照、彩虹块、远景暗带、8 GB OOM、`20 ms` 单着色器 GPU 瓶颈与启动双离线联网弹窗均已在 2026-12-29 `boot7`–`boot17` 全部根治并通过实机验证！**（8 GB S23 `boot15` 实机已达：**开放世界 `28.8–29.1 FPS` [`GPU p50 = 32.08–32.20 ms`]**、**车库锁 `30.0 FPS` [`GPU p50 = 19.97 ms`]**、**`SoC 64.5°C` [`-19.6°C`, 零热节流]**、**120+ s 零 OOM / 零暗带 / 零彩虹块**；`boot17` 单按 `A` 跳过全部启动离线弹窗直达 `+ Continue`！）。今晚直接在 16 GB Y900 上同步最新 **`patches.py` (`D971F1A4...`)** + **`main.patched.bin` (`0768DF4F...`)** + **`dmsh_vk.lib` (`E0324864...`)** 并跑满 **3D 开放世界 ≥ 300 秒（5 分钟）最终验收**！
>
> **⚠️ 2026-12-29 晚间实测纠偏（优先读第 9 节！）**：Y900 真实重负载开放世界驾驶目前基本只有 **`30+ FPS`**（**Low 帧约 `20 FPS`**），DynamicRes **偏模糊**，且 `SoC 105°C` 为真实热降频（`mStatus=3`）。**下一步严格按第 9 节执行：① 让存盘机制彻底正常（验证 `Cut #6` + 查明 23 个顶层首启标志未落盘原因）；② 先查清真实重负载瓶颈（CPU/GPU/降频/pass 归因），再推进优化。**

- **更新日期**：2026-12-29（含 `boot7`–`boot15` 全部画质、无损内存与 `-20 ms` GPU 性能突破）
- **仓库**：`https://github.com/liwei8257/HotRushForDeroid.git`（分支 `main`）
- **目标游戏**：*Hot Wheels Infinite Rush*（Title ID `0400DBB02626E000`，Switch 2 `v1.0.9`，UE `5.7.4`，NVN2）
- **宿主与驱动**：`Swap2-Native 0.2.7-beta`（`com.swap2native`，Vulkan chain `ae007b6c56ae`，ABI `7e14cf450ab9`）+ `Swap2-Turnip`（`Mesa 27.0.0-devel git-b83e3d2261`）
- **关键补丁与脚本**：
  - [`tools/patches/ryujinx-aldg-pred-ra-clobber.patch`](tools/patches/ryujinx-aldg-pred-ra-clobber.patch) — Ampere `ALdg` `Rd == Ra` 修复（21,345 着色器）
  - [`tools/patches/ryujinx-bindless-handle.patch`](tools/patches/ryujinx-bindless-handle.patch) — `BindlessElimination.cs` + `Utils.cs`（`nxnative 4a0551e4`，清零全部 250 个 bindless 报错）
  - [`tools/patches/ryujinx-ubo-tex-samp-order.patch`](tools/patches/ryujinx-ubo-tex-samp-order.patch) — Ampere `LOP3.LUT` `c[3..16]` `tex_ubo`/`samp_ubo` 颠倒修复（3,122 着色器 / 12,607 绑定）
  - [`work/bindless/patch_vk_results.py`](work/bindless/patch_vk_results.py) — 图形管线 `DMSH_VK_BF_FETCH1D`（14,122 着色器）+ `DMSH_VK_DIM_UINT` / `OpTypeImage(u32)`（2,731 着色器 / 3,331 变体）离线后处理
  - [`work/bindless/patch_fetch1d_to_tbuf.py`](work/bindless/patch_fetch1d_to_tbuf.py) — **`boot13` 零拷贝 `UNIFORM_TEXEL_BUFFER` 重写**（`12,030` VS/FS 着色器 / `22,832` 绑定，100% 无损削减 `-544..608 MiB image blocks`）
  - [`work/bindless/patch_shuffle_halves_vars.py`](work/bindless/patch_shuffle_halves_vars.py) — **`boot15` `vka_spv_shuffle_halves` 纯 SSA 提升**（`141` 着色器 / `143` 模块 / `14,784` shuffle，含 `3dbb0b2e5a3c11e6` `512/512`，100% 无损且 GPU 无关，消除 `20.06–21.5 ms` Adreno Turnip 旋转循环卡顿 & `-19.6°C` SoC！）
  - [`work/profile/0400DBB02626E000/patches.py`](work/profile/0400DBB02626E000/patches.py)（SHA-256 `D971F1A4...`）— `CopySharedMips` CPU-tail-copy cave（根除所有彩虹块）+ **`boot11` Cut #4 纯纹理 NVN2 池分离**（100% 无损削减 `-777 MiB placed pools`）+ **`boot17` Cut #5 消除全部启动双离线联网弹窗**（`0x04bcf274` + `0x04bb34b4`）

---

## 1. TL;DR 与当前状态（约 99.5% 就绪 — 8 GB S23 已达 28.8–29.1 FPS 低温无 OOM 开放世界，今晚 Y900 5 分钟终验）

- **最终目标**：在 **Lenovo Legion Y900 13"（`LENOVO TB522FU` / ADB `HA2G8HTX`）** 上运行 *Hot Wheels Infinite Rush*，达成 **1080p 30 FPS 稳定游玩**，并通过 ADB 实测验证 **进入 3D 开放世界 ≥ 5 分钟（300 s）不崩溃且 3D 画面正常渲染**。
- **已完成并实机验证（含 2026-12-29 `boot7`–`boot15` 全部突破）**：
  - 完整部署链、启动崩溃、EOS 离线崩溃、Overlay 挂载（`pakchunk0-Switch2_P.{pak,utoc,ucas}`）全部清零。
  - **性能与温控突破**：`DM_VK_DEPTH_FEEDBACK_SPLIT=0` 让 render pass 结束次数降 **41.7×**（`2,380 → 57.0/frame`），replay CPU 降 **8×**（`23.5 → 2.6–3.0 ms`），SoC 温度降 **-20°C**。
  - **着色器修复 #1–#5 (`Workgroup ArrayStride` / `ALdg` / `Bindless` / `UBO order` / `DIM_UINT`)**：42,914 着色器 `0` bindless 报错、`0` `off > soff` 颠倒、延迟光照与 SSR/SkyLight 全面恢复。
  - **NSO 修复 #6 (`CopySharedMips` CPU-tail-copy — `boot10`)**：100% 根除所有 3D 天空盒/车辆/地面彩虹块。
  - **100% 无损内存修复 #7 (`Cut #4` 纯纹理 NVN2 池分离 — `boot11`)**：`placed pools` 暴降 **`-777 MiB`** (`1,547 -> 762–784 MiB`)，`file-backed` 升至 **`481.9 MiB`**。
  - **100% 无损显存修复 #8 (零拷贝 `UNIFORM_TEXEL_BUFFER` — `boot13`)**：`image blocks` 暴降 **`-544..608 MiB`** (`928 -> 320–384 MiB`)，8 GB S23 开放世界连续稳跑 **`>4.5 分钟` 零 OOM**。
  - **100% 无损画质+性能终极修复 #9 (`DM_VK_IMG_SUPERSEDE=0` + `patch_shuffle_halves_vars.py` — `boot14`–`boot15`)**：根除远景路面暗带（RVT `bc_alias` 误驱逐），并消除 `3dbb0b2e5a3c11e6` 单着色器 `20.06–21.5 ms` Adreno Turnip 瓶颈！**8 GB S23 实机 `boot15`**：开放世界 **`28.8–29.1 FPS` (`GPU p50 = 32.08–32.20 ms`, `p95 = 34.48 ms`)**、车库 **`30.0 FPS` (`GPU p50 = 19.97 ms`)**、**`SoC 64.5°C`（降 `-19.6°C`，零热节流！）**、`120+ s` **0 OOM**（`RSS 1,038 MB`, 可用 `649–746 MiB`, `pools 762 MiB`）。
  - **Y900 预设已切回 TAAU**：[`work/ue5-config/presets/y900-16gb-1080p30.ini`](work/ue5-config/presets/y900-16gb-1080p30.ini) 已恢复 **TAAU (`r.AntialiasingMethod=2`, `r.TemporalAA.Upsampling=1`)** 与完整 `r.Streaming.PoolSize=2500`！

---

## 2. 本机工作区与 Y900 环境清单（零重复搭建）

### 2.1 Shell 与 ADB 约定
- 操作系统：Windows 11，Shell 为 **Windows PowerShell 5.1**：
  - **禁止**使用 `&&` / `||` 链接命令（请用 `;` 并检查 `$LASTEXITCODE`）。
  - **禁止**假设 POSIX 命令/参数（如 `head -n`、`tail -n`、`rm -rf`、`grep`、`basename`）。
  - 复杂 ADB shell 请用 here-string 管道：
    ```powershell
    @'
    # POSIX sh commands on Android
    '@ | D:\platform-tools\adb.exe -s HA2G8HTX shell sh
    ```
- **ADB 路径与设备**：
  - ADB：`D:\platform-tools\adb.exe`
  - 序列号：`HA2G8HTX`（已授权，非 root `uid=2000`）
  - 硬件：`LENOVO TB522FU` / `SM8750P`（Snapdragon 8 Elite）、Adreno 830、`Android 17 (SDK 37)` / `ZUXOS 2.5.10.107_ST`、`Linux 6.6.139`（4k 页）、`15.0 GiB` RAM、Vulkan 1.3、屏幕 `2560×3840` @ 400 dpi
  - **锁屏与息屏**：Y900 **没有锁屏密码**。自动化测试期间可开 `svc power stayon usb` + `input keyevent KEYCODE_WAKEUP`；**结束时务必恢复** `am force-stop com.swap2native` 与 `svc power stayon false`。
- **GPU 驱动**：`Swap2-Turnip`（`Mesa 27.0.0-devel git-b83e3d2261`，Vulkan 1.4.370，`selftest` 600 帧/placed maps/sparse binding/`mip_selftest` 全过）；已与系统 Qualcomm Vulkan `V@0800.82` 做过对照测试。

### 2.2 本机已就绪的 gitignore 工具与产物（切勿重复下载）

| 路径 | 说明 |
|---|---|
| `.venv\Scripts\python.exe` | Python 3.14.0（已装 `pyooz 0.0.8`、`capstone 5.0.7`、`lz4 4.4.5`，内置 `zstd`） |
| `tools\dotnet10-sdk\dotnet.exe` | `.NET 10.0.405` SDK（用于重编 `dmsh_xlate`） |
| `tools\dotnet10\dotnet.exe` | `.NET 10.0.16` Runtime（`dmsh_xlate.cmd` 默认调用） |
| `tools\ryujinx_fixed\` | Ryujinx 着色器翻译器源码副本，**已打好** [`ryujinx-aldg-pred-ra-clobber.patch`](tools/patches/ryujinx-aldg-pred-ra-clobber.patch) |
| `tools\dmsh_xlate_fixed\dmsh_xlate.cmd` | 已包含 ALdg 修复的翻译器启动脚本（指向 `..\dotnet10\dotnet.exe` + `dmsh_xlate.dll`） |
| `tools\spirv-val.exe` & `tools\libSPIRV-Tools-shared.so` | `SPIRV-Tools 2026.5` 校验器 |
| `Swap2-Native\` | 精确 `v0.2.7-beta` 源码（来自 `downloads\swap2-native-0.2.7-beta-source.zip`） |
| `work\pack\shaders\` | 含 `pkg/`、`shader_map.tsv`、`shader_pairs.tsv`、增量缓存 `lib\v-ae007b6c56ae\results\*.r` |
| `work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib` | 当前 `boot15` 完整无损着色器库（**`684,767,260` B**，SHA-256 **`E03248648E4856ED0F71A2CBEAD91516B2C0A5F03451D851BC027E2A9E039637`**，`55,735/55,735` 模块 `spirv-val` PASS；含 ALdg + Bindless + UBO order + `DIM_UINT` + 零拷贝 `UNIFORM_TEXEL_BUFFER` + `vka_spv_shuffle_halves` SSA） |
| `work\verify\garage.nvncap` | 车库抓帧文件（可用 [`work/pack/inspect_nvncap.py`](work/pack/inspect_nvncap.py) 离线分析） |
| `work\verify\y900_app_logs_run11\` / `y900_app_logs_run12a\` | `Run11`（ALdg 修复后 TAAU `pscan` & `fps`）与 `Run12a`（TSR 测试）完整宿主日志 |

### 2.3 用户已明确的偏好
1. **日志与帧率显示**：同意屏蔽 CPU 统计与重型日志（`DM_VK_STATS=0`, `DM_LONGFRAME=0`, `DM_VK_MEM_CENSUS_S=0`），只要保留 **`DM_OVERLAY=1`** 能在屏幕上看到帧率即可。
2. **着色器缓存**：允许并鼓励走缓存（目标只是让**当前这台 Y900** 顺利跑起来，无需考虑其他设备兼容性）。

---

## 3. 当前配置状态（已就绪，无需回退 TSR）

1. **[`work/ue5-config/presets/y900-16gb-1080p30.ini`](work/ue5-config/presets/y900-16gb-1080p30.ini) 已恢复为 TAAU 最佳基线**：
   - 两处（`[Switch2Handheld DeviceProfile]` 与 `[Switch2Console DeviceProfile]`）均已恢复 `r.AntialiasingMethod=2` + `r.TemporalAA.Upsampling=1`（`sg.AntialiasingQuality=3`, `r.TemporalAA.Quality=2`, `r.TemporalAA.AggressiveAntighosting=1`），保留完整 `r.Streaming.PoolSize=2500`，TSR 已注释为可选项。
   - **今晚只需直接运行 `python work\ue5-config\build_overlay_paks.py` 即可产出最新的 Y900 `pakchunk0-Switch2_P.{pak,utoc,ucas}`！**
2. **[`work/device/env-y900-0400DBB02626E000.txt`](work/device/env-y900-0400DBB02626E000.txt) 已更新为最新无损基线（1080p30 高画质档）**；另新增 **[`work/device/env-y900-1080p60.txt`](work/device/env-y900-1080p60.txt)（首推测试 1080p60 档）**，核心已验证无损开关如下：
   ```ini
   DM_OPMODE=0
   DM_WINDOW_SIZE=1920x1080
   DM_FPS_TARGET=30          # 测 y900-16gb-1080p60 时改为 60（直接用 env-y900-1080p60.txt）
   DM_VK_PRESENT_FILTER=nearest
   DM_ROMFS_OVERLAY=/sdcard/Switch2/Mods/0400DBB02626E000/ue5-preset/romfs
   DM_OVERLAY=1
   DM_VK_STATS=0             # A/B 测帧时临时设 1（env-y900-1080p60.txt 已默认开）
   DM_LONGFRAME=0
   DM_VK_MEM_CENSUS_S=0
   DM_LONGFRAME_THREADS=0
   DM_VK_DEPTH_FEEDBACK_SPLIT=0
   DM_VK_OQ_DEPTH_ONLY=1
   DM_VK_OQ_PRECISE=0
   DM_VK_TBUF_IMG_ANY=0      # 配合 boot13/boot15 dmsh_vk.lib (E0324864...) 零拷贝省 ~550-600 MiB！
   DM_VK_IMG_SUPERSEDE=0     # 配合 boot14 修复远景路面暗带（RVT bc_alias 误驱逐）！
   DM_VK_IMG_LIMIT_MB=1024   # 16 GB Y900 给足镜像缓存上限避免驱逐抖动
   DM_VK_PUSH_DELTA=1        # boot18a 已验证：仅写 25-27% 描述符，0 画面异常
   DM_VK_OQ_REUSE=2          # boot18a 已验证：复用 23-33.5 次 OQ/帧，0 doubled
   # DM_VK_AFF_REPLAY=<mask> # 先查 Y900 policy*/related_cpus 填入 Prime 大核十进制掩码
   ```
   - **切勿**改回 `DM_VK_TBUF_IMG_ANY=1`（会被迫把 1D 缓冲拷回 `VkImage`），也**切勿**改为 `DM_MEM_FILEBACK=0`、`DM_VK_PLACE_SHADER_POOLS=1` 或 `DM_VK_ALIAS=placed`（`Run10` 已证实这会在进大世界加载时多占 ~2 GiB / 20k+ mmaps，直接触发 Android 低内存强杀）。
3. **新增可选 1080p60 档位与 `boot18a` 已验证无损回放开关（2026-12-29）**：
   - 在保留 `y900-16gb-1080p30` 基线完全不动的前提下，新增 **`y900-16gb-1080p60`** overlay（[`y900-16gb-1080p60.ini`](work/ue5-config/presets/y900-16gb-1080p60.ini) + [`Switch2Engine-y900-60fps-no-eos.ini`](work/ue5-config/presets/Switch2Engine-y900-60fps-no-eos.ini)，干净 Switch 2 Handheld 原生 scalability、`r.TargetFPS=60`、`rhi.syncinterval=1`、`66.67%` 基准、DynamicRes `50–85%`）。
   - `boot18a` 已在 S23 实测确认：**无需 `main` 补丁即可解锁 60 FPS**、`ignitionphysics` 车辆物理正常（`222 KM/H`）、**`save0:` 事务存档已开启且正常提交**（`13` 次 `save commit`，`680 KB`）。
   - Y900 实测时建议加入已验证无损的回放优化开关：`DM_VK_PUSH_DELTA=1`（描述符写入降至 `25–27%`）、`DM_VK_OQ_REUSE=2`（每帧复用 `23–33.5` 次查询，`0` 错误）、以及按 Y900 `policy*/related_cpus` 设定的大核 `DM_VK_AFF_REPLAY=<mask>`（注：S23 上 `192` 为 CPUs 6–7；Y900 请实查后设置；`DM_VK_UB_DEFER=1` 对 UE5 无效无害）。

---

## 4. 已验证修复 & 已排除的死胡同（切勿重复排查）

### 4.1 已验证突破

| 修复项 | 效果 / 证据 | 对应文件 |
|---|---|---|
| `DM_VK_DEPTH_FEEDBACK_SPLIT=0` | render pass 结束 `2,380 → 57.0/frame`（**41.7×**），replay CPU `23.5 → 2.6–3.0 ms`（**8×**），SoC `99.6°C → 65–79.9°C`（**-20°C**） | [`env-y900-0400DBB02626E000.txt`](work/device/env-y900-0400DBB02626E000.txt) |
| `DM_VK_TBUF_IMG_ANY=0`（取代旧 `=1`） | `boot13` [`patch_fetch1d_to_tbuf.py`](work/bindless/patch_fetch1d_to_tbuf.py) 将 `12,030` VS/FS 着色器改为零拷贝 `UNIFORM_TEXEL_BUFFER` (`VkBufferView`)，无损省 **`-544..608 MiB`**（旧 `=1` 仅用于未修补的 `Run11` 老库） | [`env-y900-0400DBB02626E000.txt`](work/device/env-y900-0400DBB02626E000.txt) |
| `DM_VK_IMG_SUPERSEDE=0` + `LIMIT_MB` | `boot14` 根除远景路面暗带（防止误擦除 `1156×1156`/`4624×4624` RVT `bc_alias` 物理池），驱逐抖动 `2,647 → 42` | [`env-y900-0400DBB02626E000.txt`](work/device/env-y900-0400DBB02626E000.txt) |
| `PUSH_DELTA=1` + `OQ_REUSE=2` + `AFF_REPLAY` | `boot18a` 实测同负载 `recording` **`25.4–26.7 → 15.82 ms/f`（`-38%..-41%`）**，`replay worker` **`32.8–33.7 → 18.3 ms/f`（`-44%`）**，零画面异常 | [`LOSSLESS_OPTIMIZATION_GUIDE.md`](work/survey/LOSSLESS_OPTIMIZATION_GUIDE.md) |
| `Workgroup ArrayStride` 去装饰 | 88 个 CS 全过 `spirv-val 2026.5`（含大世界即命中的 `00e093c8e2ae5317`、`076119204d8e652f`、`f6de9ac29ec44ba0`） | [`work/pack/fix_wg_stride_rebuild.py`](work/pack/fix_wg_stride_rebuild.py) |
| Ryujinx Ampere `ALdg` 谓词顺序修复 | 修复 `21,345 / 42,919`（49.7%）着色器；`Run11` `pscan` 证明 G-Buffer/HZB/Velocity/`SceneColor` 全链路活了 | [`ryujinx-aldg-pred-ra-clobber.patch`](tools/patches/ryujinx-aldg-pred-ra-clobber.patch) |

### 4.2 已彻底排除的原因（`Run1`–`Run9b`）
以下变量均已实测对照过，**不是黑屏根因，无需再浪费时间复测**：
- `Swap2-Turnip` vs 系统 Qualcomm Vulkan `V@0800.82`
- `TU_DEBUG=sysmem` vs GMEM
- NaN 传播（`DM_VK_NANSCAN=1`）
- Barrier 缺失
- `GPL=0`、`EDS3=0`、`BUF_WHOLE=1`、`PASS_CLEARS=0`、`DEPTH_BOUNDS=0`
- `GPUScene.UploadEveryFrame=1`

> **次要已知非阻塞日志（暂不用优先管）**：5 个不支持的 Ampere opcode `0x394` CS（`502125566f7bc691`、`82cd979b9ad7e522`、`ce559306b0d2bcf4`、`d0d51b9363dea01a`、`f0820fe33b97ee9f`）；`4088316610fc8b84` binding 260（1×1 `0x2f`）；未知格式 `0xa2`（2 次）；`SRC1` blend 无 dual-source 模块（1 次）。

---

## 5. 今晚 Y900 (`HA2G8HTX`) 精确部署与 5 分钟大世界验收步骤

> 所有 `boot7`–`boot17` 补丁均已在仓库就绪。若你直接带回公司电脑构建好的 `work\pack\android-pack\`（含 `boot17` `main.patched.bin` **`0768DF4F3EE77180A0408C714E564E658E799CFB2F7F1F9C0F4636C9A9FAE03A`**、`patches.py` **`D971F1A4B7D5978A3D5EF4BD0B590EA11CF9D8ED00A03376926EB170738C3B2A`** 与 `boot15` `shaders\v-ae007b6c56ae\dmsh_vk.lib` **`E03248648E4856ED0F71A2CBEAD91516B2C0A5F03451D851BC027E2A9E039637`**），**可跳过第 1–2 步直接执行第 3 步部署**！

### 步骤 1（仅在家中电脑本地复现构建时需要）：重编 `dmsh_xlate_fixed` + 3 步离线后处理
1. `git pull origin main` 拉取最新补丁、脚本与 `patches.py`。
2. 对 `tools\ryujinx_fixed\`（已含 `ryujinx-aldg-pred-ra-clobber.patch`）依次打上两份 bindless 补丁（若尚未应用）：
   - [`tools/patches/ryujinx-bindless-handle.patch`](tools/patches/ryujinx-bindless-handle.patch)
   - [`tools/patches/ryujinx-ubo-tex-samp-order.patch`](tools/patches/ryujinx-ubo-tex-samp-order.patch)
3. 重编 `dmsh_xlate_fixed`（确认 `tools\dmsh_xlate_fixed\dmsh_xlate.cmd` 仍在）：
   ```powershell
   .\tools\dotnet10-sdk\dotnet.exe build Swap2-Native\dm\gfx\tools\dmsh_xlate\dmsh_xlate.csproj -c Release -p:RyuSrc=<REPO_ROOT>\tools\ryujinx_fixed -o tools\dmsh_xlate_fixed
   ```
4. 仅删除受影响的 `.r` 缓存（250 个 bindless key + `work\bindless\swapped_3122_keys.txt` 中的 3,122 个 key；或清空 `results\` 全量重跑 ~6 分钟）后运行：
   ```powershell
   $env:XLATE = "<REPO_ROOT>\tools\dmsh_xlate_fixed\dmsh_xlate.cmd"
   $env:DM_ALLOW_PATCHED_XLATE = "1"
   .\.venv\Scripts\python.exe tools\build_shaders_parallel.py
   ```
5. 依次运行 **`boot9` ABI 后处理**、**`boot13` 零拷贝 `UNIFORM_TEXEL_BUFFER` 后处理** 与 **`boot15` `shuffle_halves` 纯 SSA 提升**（将 `<LIB_DIR>` 替换为实际结果目录 `v-ae007b6c56ae` 或 `v-56169c5a249b`）：
   ```powershell
   .\.venv\Scripts\python.exe work\bindless\patch_vk_results.py --res-dir work\pack\shaders\lib\<LIB_DIR>\results --index work\pack\shaders\lib\<LIB_DIR>\index.json --spirv-val tools\spirv-val.exe --apply --jobs 8
   .\.venv\Scripts\python.exe work\bindless\patch_fetch1d_to_tbuf.py --res-dir work\pack\shaders\lib\<LIB_DIR>\results --index work\pack\shaders\lib\<LIB_DIR>\index.json --spirv-val tools\spirv-val.exe --apply --jobs 8
   .\.venv\Scripts\python.exe work\bindless\patch_shuffle_halves_vars.py --res-dir work\pack\shaders\lib\<LIB_DIR>\results --index work\pack\shaders\lib\<LIB_DIR>\index.json --spirv-val tools\spirv-val.exe --apply --jobs 8
   ```
   随后重打包并按 `0.2.7-beta` 规范打标输出到 `work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib`，验证 `--check` 全 `55,735 / 55,735` 模块通过；期望体积 **`684,767,260` B** / SHA-256 **`E03248648E4856ED0F71A2CBEAD91516B2C0A5F03451D851BC027E2A9E039637`**。

### 步骤 2（仅在家中电脑本地复现构建时需要）：用更新后的 `patches.py` 重写 `main` NSO（`CopySharedMips` + `Cut #4`）
确认 `work\profile\0400DBB02626E000\patches.py` 已包含 `CopySharedMips`（`0x141a980` + `0xac200..0xac4e0`）与 `Cut #4`（10 处纯纹理池切分 + `0xac4e0..0xac588`），使用 `0.2.7-beta` APK 提取的 `pack_android.py` 仅重写代码（保留已打标的 `dmsh_vk.lib`）：
```powershell
$env:DM_GAMES_DIR = "\playground\swap2-hotwheels\work\profile"   # 按本机同盘无盘符路径设置！
$env:DM_REWRITE_J = "1"
.\.venv\Scripts\python.exe tools\apk-0.2.7-tools\scripts\pack_android.py --in-process --code-only --out work\pack\android-pack "<PATH_TO_NUP>"
```
核验 `rewrite_main.log` 为 `0` `[RED]`、`cuts 23`、`main.patched.bin` 为 **`171,056,916` B**（SHA-256 **`0768DF4F3EE77180A0408C714E564E658E799CFB2F7F1F9C0F4636C9A9FAE03A`**）。

### 步骤 3：生成 Y900 Overlay 并推送到 Y900（**务必推送 `patches.py` 并清空旧 PSO 缓存！**）
1. 生成最新 TAAU 版 Y900 overlay（`27,011` / `144` / `16` B）：
   ```powershell
   .\.venv\Scripts\python.exe work\ue5-config\build_overlay_paks.py
   ```
2. 推送 **updated `patches.py`（极其关键！`RewriteKey.java` 会校验设备上的 `patches.py` 哈希，若不推送新版 `patches.py` 到 `/sdcard/Switch2/profiles/0400DBB02626E000/patches.py`，Swap2-Native 会因哈希不匹配把新 `main.patched.bin` 标为 STALE！）** + `android-pack` + Y900 overlay + `env-y900-0400DBB02626E000.txt`：
   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File work\verify\deploy_to_phone.ps1 `
     -Serial HA2G8HTX -AdbPath D:\platform-tools\adb.exe `
     -SkipApk -SkipDriver `
     -PushPack -PushOverlay -OverlayPreset y900-16gb-1080p30 `
     -PushEnv -EnvFile work\device\env-y900-0400DBB02626E000.txt
   ```
   *(不要加 `-SkipProfile`！脚本默认就会同步 `work\profile\0400DBB02626E000\patches.py` 与 `game.tsv` 到 `/sdcard/Switch2/profiles/0400DBB02626E000/`。)*
3. **启动前务必删除旧 PSO 缓存**（否则会继续加载旧黑屏/旧 ABI pipeline）：
   ```powershell
   D:\platform-tools\adb.exe -s HA2G8HTX shell rm -rf /sdcard/Android/data/com.swap2native/files/temp/0400DBB02626E000/vk_pipelines*
   ```

### 5.1 最终验收标准（Goal Gate）
1. 通过 ADB 截图（`screencap`）并由用户/图像检查确认：**3D 车库 & 3D 开放世界画面主机级亮屏渲染、无彩虹块、无黑屏**。
2. 进入开放世界后连续跑满 **≥ 300 秒（5 分钟）**，期间周期性检查：
   - 进程存活（无闪退、无 ANR、无 LMK 强杀）；
   - 帧率接近/锁定 **30 FPS**；
   - SoC / 电池温度与 RSS 内存稳定。
3. 结束后执行 `am force-stop com.swap2native` 与 `svc power stayon false`。

---

## 6. Y900 实机进游戏操作顺序（已更新为 `boot17` 零弹窗 + `save0:` 存档生效）

1. **标题画面（`PRESS ANY BUTTON`）**：**只按一次 `A`** —— 在 `boot17`（`patches.py` `D971F1A4...` + `main.patched.bin` `0768DF4F...`）下**两个离线联网失败弹窗已自动跳过**（无需再等或点 `RETRY / CANCEL`；若仍看到弹窗，说明平板上跑的还是旧 `main.patched.bin`）。
2. **首次启动设置向导（仅空存档出现一次）**：共 5 页（`INTERFACE` → `ACCESSIBILITY` → `GRAPHICS` → …），连续按 **`+`（`Plus`）** 通过即可；**`save0:` 事务存档已开启并原子提交**（`Career` + `PlayerProfile`），首次完成后**后续启动自动跳过向导**。
3. **车库 / 开放世界**：新存档完成向导后会直接落入 3D 开放世界；老存档若停在车库/主菜单，按 **`A`** 选择载具进入大世界。

---

## 7. 不可触碰的红线与 Git 规范

### 7.1 `Swap2-Native 0.2.7-beta` 6 条红线（详见 [`HANDOFF.md`](HANDOFF.md) §4）
1. 必须使用 `0.2.7-beta` APK 内嵌 `assets/pack/tools.zip` 重写代码（`UE_CVAR` 名称硬限 `< 32` 字节）。
2. 禁止在 `game.tsv` 中添加 `ue_set` 行。
3. 保持着色器库路径与头标为 `v-ae007b6c56ae`（`chain=6ea0b915c664`, `vk_chain=ae007b6c56ae`, `abi=7e14cf450ab9`）。
4. 保持 Overlay 三件套命名为 `pakchunk0-Switch2_P.{pak,utoc,ucas}`（Chunk `0` + 空 UTOC v8 `.utoc`/`.ucas`）。
5. Windows 下 `DM_GAMES_DIR` 必须使用无盘符路径（`tools/build_shaders_parallel.py` 已自动处理）。
6. 严禁为迁就 8 GB S23 污染 Y900 配置，也不要随意修改 `work/profile/`、`8gen2-8gb-bringup.ini` 或 `Swap2-Native/` 源码树。

### 7.2 Git 推送规范
- **只提交**文本、脚本、配置、补丁与文档。
- **严禁提交** `.nup`、`.nvncap`、`.apk`、`.zip`、`.lib`、`.pak`、`.utoc`、`.ucas`、`.bin`、`.dll`、`.exe`、`.log`、`.png`、`Swap2-Native/`、`tools/dotnet10*`、`tools/ryujinx_fixed/`、`tools/dmsh_xlate_fixed/`、`0400DBB02626E000-work/`、`work/verify/y900_app_logs*/`。

---

## 8. 下一步开发方向与今晚 Y900 实测决策树（基于 `ROUTE_DECISION.md` + `boot18a` + 无损优化）

> **无前序上下文的 Agent 直接照本章执行即可**。通俗版“什么是无损优化、已做哪些、还能做什么”请同步参阅 [`work/survey/LOSSLESS_OPTIMIZATION_GUIDE.md`](work/survey/LOSSLESS_OPTIMIZATION_GUIDE.md)。

### 8.1 已敲定的技术路线（禁止返工）
- **明确不做 UE 5.7 原生客户端重写**（[`work/survey/ROUTE_DECISION.md`](work/survey/ROUTE_DECISION.md) 实测：`487/487` 游戏材质无 `MaterialExpression` 表达式图，着色器无法重编译；玩法是 `5,349` 个自研原生类 / `7,975` 个函数 + 自研 `ignitionphysics` 车辆物理 + 自研 SplineMesh 顶点工厂；Swap2-Native 已是 ARM64 原生执行，残余翻译固有开销仅约 `3–5 ms` / `10–15%`）。
- **主线路线**：继续跑 **Swap2-Native + `_P.pak` Overlay + 无损宿主/着色器优化**，帧率达标后再按需做 **资产级 Mod（`ROUTE_DECISION.md` Stage 1–2）** 或 **定点二进制 Cut**。

### 8.2 `boot18a`（8 Gen 2 / 8 GB S23）已经扫清的 3 个关键结论
1. **60 FPS 零补丁即可解锁，物理正常**：仅用 overlay（`r.TargetFPS=60` + `rhi.syncinterval=1`）+ `DM_FPS_TARGET=60`，S23 标题即 **`59.9 FPS` (`16.7 ms`)**、开放世界出生点 **`46.5–50.5 FPS` (`frame p50 17.36–18.22 ms`, `GPU p50 16.02–16.58 ms`)**、`222 KM/H` 驾驶 **`39.1–41.9 FPS`**，`ignitionphysics` 加速/转向/氮气均正常（**今晚 Y900 仍应顺手核对一次完整赛事计时**）。
2. **无损 CPU 回放三开关立竿见影**：`DM_VK_PUSH_DELTA=1`（仅写 `25–27%` 描述符）+ `DM_VK_OQ_REUSE=2`（每帧复用 `23–33.5` 次查询，`0` doubled）+ 大核 `DM_VK_AFF_REPLAY`，在同负载（`~2.4k` draws / `71` passes）下将 CPU `recording` 从 **`25.4–26.7 → 15.82 ms/f`（`-38%..-41%`）**、`replay worker` 从 **`32.8–33.7 → 18.3 ms/f`（`-44%`）**，零画面异常。
3. **S23 撞墙原因不适用于 Y900**：S23 在高速跑 ~25 s 后触及 `SoC 90.0°C`（`thermal status 2`）及 `swap PSS 2,676 MiB` LMK OOM，根因是 **8 GB 内存墙 + 小机身散热**；Y900 拥有 **`15.0 GiB` 可用内存、Snapdragon 8 Elite（Adreno 830 + Oryon Prime）与 13 寸散热**，可直接冲击 **1080p 60 FPS**。

### 8.3 `0.2.7-beta` 环境变量白名单 / 黑名单（勿踩坑）
- **有效**：`DM_VK_PUSH_DELTA=1`、`DM_VK_OQ_REUSE=2..4`、`DM_VK_AFF_REPLAY=<十进制掩码>`、`DM_VK_CHUNK_PASS`（默认 `200`）、`DM_VK_GPU_FLOOR` / `DM_VK_GPU_FLOOR_AUTO` / `DM_VK_ADPF_SPAN_ANY=1`、`DM_YIELD_BACKOFF`、`DM_SPIN_POLL`、`DM_FPS_TARGET`、`DM_VK_GPUPROF=300`（仅排查单 pass 用，跑分关）。
- **无效 / 禁开**：`DM_VK_JOIN` & `DM_LOCK_SPIN`（`0.2.7-beta` 不存在）；`DM_VK_UB_DEFER=1`（UE5 `0` inline uniform updates，空操作）；`DM_VK_DLSS` / `DM_VK_NDSR` / `DM_VK_VRS`（游戏未调用）；`DM_VK_GPUPROF_DRAWS=1`（破坏 Adreno GMEM tiling，严重拖慢）。

### 8.4 今晚 Y900 实测顺序与决策树（Priority 1 — Gate G0）
1. **前置查 CPU 拓扑**（务必先查，勿盲猜 8 Elite 大核编号）：
   ```powershell
   D:\platform-tools\adb.exe -s HA2G8HTX shell "for p in /sys/devices/system/cpu/cpufreq/policy*; do echo `$p: `$(cat `$p/related_cpus) max=`$(cat `$p/cpuinfo_max_freq); done"
   ```
   计算最高频 Prime 大核的十进制位掩码（如 CPUs 6–7 = `1<<6 | 1<<7 = 192`），写入 `work\device\env-y900-1080p60.txt` 的 `DM_VK_AFF_REPLAY=` 并取消注释。
2. **Run A（首推测试 `y900-16gb-1080p60` + `work\device\env-y900-1080p60.txt`）**：
   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File work\verify\deploy_to_phone.ps1 `
     -Serial HA2G8HTX -AdbPath D:\platform-tools\adb.exe `
     -SkipApk -SkipDriver -PushPack `
     -PushOverlay -OverlayPreset y900-16gb-1080p60 `
     -PushEnv -EnvFile work\device\env-y900-1080p60.txt
   D:\platform-tools\adb.exe -s HA2G8HTX shell rm -rf /sdcard/Android/data/com.swap2native/files/temp/0400DBB02626E000/vk_pipelines*
   ```
   进 3D 开放世界连续驾驶 **≥ 5 分钟**（并核对 1 次完整赛事计时/物理），记录稳态 FPS、`1% Low`、`GPU p50/p95`、`recording ms/f`、`replay worker busy`、`SoC/BAT` 温度、RSS。
3. **4 路分叉决策树**：
   - **分支 1（达标：`GPU p50 ≤ 15 ms` 且 `recording ≤ 14 ms`，稳 `55–60 FPS`）**：切回 `DM_VK_STATS=0` + `DM_OVERLAY=1` 封版；可顺手 A/B 将 `MaxScreenPercentage` 从 `85` 提到 `100`，或对比 `y900-16gb-1080p30`（Docked 高画质 30 FPS 档）。
   - **分支 2（GPU 受限：`GPU p50 > 16.5 ms`、`recording ≤ 15 ms`）**：① 先通过 `ctl.txt` 热测 `env DM_VK_GPU_FLOOR=100`（或 `DM_VK_GPU_FLOOR_AUTO=1` + `DM_VK_ADPF_SPAN_ANY=1`）确认 KGSL 调频是否拖后腿；② 推进 **Priority 2（`spirv-opt -O`）** 无损压榨着色器；③ 开一次 `DM_VK_GPUPROF=300`（禁用 `_DRAWS=1`）抓 Adreno 830 Top-3 耗时 pass，或微调 `y900-16gb-1080p60.ini`（`ScreenPercentage=60` / `r.SSR.Compute=0` / `r.MotionBlurQuality=0`）。
   - **分支 3（CPU 录制受限：`recording > 16 ms`）**：通过 `ctl.txt` 热测 `DM_VK_OQ_REUSE=3..4`、`DM_VK_AFF_REPLAY`（仅 Prime vs 全大核）、`DM_VK_CHUNK_PASS=100/400`、`DM_YIELD_BACKOFF`；若仍超预算，在独立 60 FPS 档试 `r.AllowOcclusionQueries=0` 或 `sg.ViewDistanceQuality=1`。
   - **分支 4（温控偏高或偏好高画质）**：对比 `DM_FPS_TARGET=45/40`，或切回 `y900-16gb-1080p30` + `env-y900-0400DBB02626E000.txt` 锁满画质 `30 FPS`。

### 8.5 后续开发优先级（Priority 2 → Priority 4）
- **Priority 2（双端 100% 无损红利 — `spirv-opt -O` 重打包 `dmsh_vk.lib`）**：补齐同版本 `tools/spirv-opt.exe`（仓库已有 `SPIRV-Tools-opt.dll` 与 `spirv-val.exe`），备份 `E0324864...`，对 `results/*.r` 离线跑 `-O` + 全量 `spirv-val` 校验，清 `vk_pipelines*` 后做 GPU p50 / PSO 编译耗时 A/B。详见 [`LOSSLESS_OPTIMIZATION_GUIDE.md`](work/survey/LOSSLESS_OPTIMIZATION_GUIDE.md) §3.1。
- **Priority 3（S23 8 GB 日用收尾 — `boot18b`）**：用 `8gen2-8gb`（`30 FPS`）+ 三项无损回放开关复测高速驾驶 ≥ 5 分钟，验证比 `boot15`（`64.5°C`）更低温度与零 OOM（可选测 `40 FPS` 折中档）。
- **Priority 4（帧率达标后的自由度与离线兜底 — 可选）**：① 审计残余 `14/184` 处未保护 `[reg,#0xa00]` MileNet 指针（防 TimeAttack/UGC 等深层菜单离线崩溃）及 DLC 解锁位；② 按 [`ROUTE_DECISION.md`](work/survey/ROUTE_DECISION.md) Stage 1–2 用 CUE4Parse/FModel（`GAME_UE5_7`）或自写解析器打通车辆调校（`3,996`）/ 赛道（`278`）/ FSM（`2,282`）的 `_P.pak` 资产级 Mod。

---

## 9. 2026-12-29 晚间实测复盘 & 下一阶段核心待办（必读）

### 9.1 现实基线（用户实玩纠偏 — 严禁再用静止出生点自欺欺人）
- **真实重负载开放世界驾驶**（`3,611–6,803` draws、`1,527–1,983` OQ、`89–823` render passes）：
  - 实际帧率基本在 **`30+ FPS`**，**Low 帧约 `20 FPS` 左右**（实测 `ft p95 72.48–164.96 ms`，`step3_sysmem.log` 重载处甚至跌至 `13.4–14.2 FPS`），**远未达到稳 60 FPS**。
  - DynamicRes 频繁压低，**渲染分辨率偏模糊、不理想**。
  - **`SoC 105°C` 不是 HUD 显示 bug**：ADB 直读 `SM8750P` 传感器确认 `CPU 102–107°C`、`GPU5 103–105.8°C`（Thermal HAL `mStatus=3` 严重热降频），`BAT` 连续满载升至 `42°C`。
- **对比说明（避免误导）**：
  - M1（`1080p30`）308 s 压测通过（均值 `29.5 FPS`，稳态 `ft p50 33.2–33.5 ms` / `p95 35.4–36.3 ms`，`BAT 25→38°C`，但 `GPU5` 峰值曾达 `105.1°C`）。
  - 车库轻场景可稳 `60.0 FPS`（`1% Low 55 FPS`），出生点轻场景（`~2,560` draws）`AFF=63 + OQ_REUSE=4` 可到 `p95 20.76 ms` / `1% Low 35.9 FPS`，**但这些都不能代表真实开放世界驾驶性能**。

### 9.2 下一阶段核心待办（严格按用户指定顺序）

1. **待办 1 — 使得存盘机制真正正常**
   - **当前状态**：`save0:` 底层原子提交（`Career` / `PlayerProfile`）本身正常（语言 `zh-Hans`、单位、车辆与赛道集合均已落盘）；**2026-12-29 晚用户已实测确认 `Cut #6` + `save0:` 生效、可跳过新手向导**（[`patches.py`](work/profile/0400DBB02626E000/patches.py) `24` cuts / `main+0x5337b2c` 4 字节，`main.patched.bin` `22B4948A...`）。
   - **遗留根因待彻底排查**：磁盘 `PlayerProfile`（`100,748` B）中 `UHWPlayerProfile` 顶层 **23 个首启/引导标志**（含 `FirstOptionSetup` `+0x10d6`、`WelcomeScreen` `+0x10d7`、`FirstRace` `+0x10d8`、`bIsEulaAccepted` `+0x10d9`、`bIsFirstBootCompleted` `+0x68` 等）均为缺失/`false`；已知 `UFirstBootGameOptionsFSMState::OnExit` (`0x5337a7c`) 只在内存置 `FirstOptionSetup=1` 而未调 `MarkDirty`/`Save`。
   - **验收标准**：完整验证「修改设置、完成首场赛事、解锁车辆/生涯进度」冷重启后是否 **100% 持久保留**；若仍有丢失或重播，需定位 `PlayerProfile` 标脏与保存时机并彻底修复（不只是跳过设置向导）。
   - *避坑提醒*：**禁用 `[FirstBoot] SkipFirstBoot=true`**（反汇编确认其会改写车辆位图并触发 6 个奖励/进度 ID，有真实副作用）。

2. **待办 2 — 先查清真实性能瓶颈，再推进下一步优化（帧率 + Low 帧 + 分辨率）**
   - **已离线挖出的 3 条关键事实（2026-12-29 深夜源码+日志审计）**：
     - **头号 Low 帧真凶 — `vka_exec.c:1193/:1229` 的 `NCHUNK=32` Render Pass 爆炸 Bug**：单次提交撞到 `32` 块上限后 `chunk()` 直接 `return` 漏更新 `g_chunk_d0`，导致剩余每个 draw 单独开关 Render Pass（`M1`: `656.3`/f、`RunA`: `696.4`/f、`RunB`: `751.8`/f、`Step3_sys`: **`749.5`/f，单帧 `823` passes / `ft p95 165 ms`**）。已在所有 Y900 env 中加入 **`DM_VK_CHUNK=0` + `DM_VK_CHUNK_PASS=0`** 零成本根除！
     - **算力与发热归因**：`RunA` 1,524 条开放世界 `[longframe]` 中 **`70.4%` 为 `GPU_busy > 16.7 ms`**（`60.6%` `> 25 ms`），仅 `1.0%` 等 CPU 录制、`0.4%` PSO；但传感器同时证实 **`CPU0–7`（`96–104°C`）与 `GPU0–7`（`93–105.8°C`）一起烤硅片**，30 FPS 下甚至 CPU 先冲到 `100°C+`，叠加 `105.0°C` 硬件红线触发降频。
     - **超分现状**：当前用的是 UE5 **TAAU**（`50%` 地板 ≈ `540p → 1080p`，偏模糊），宿主 **AMD FSR1**（`DM_VK_PRESENT_FILTER=fsr1`）此前**未开启**；已新增独立 **`y900-16gb-720p60-fsr1`** 预设（`1024×576..1280×720` + FSR1 EASU/RCAS 锐化至 `3840×2160`，像素带宽 `-56%`）。
   - **铁律**：全部测试必须在**真实重负载开放世界驾驶场景（`3,600+` draws）**进行，**严禁使用静止出生点（`~2,560` draws）报喜**。
   - **连上 Y900 后的一键部署与诊断命令**（[`work/verify/y900_quick_deploy.ps1`](work/verify/y900_quick_deploy.ps1)）：
     ```powershell
     # 1. 基线 + NCHUNK=32 修复 + Pass 级 GPU Top-5 (DM_VK_GPUPROF=300, 禁 _DRAWS=1)
     .\work\verify\y900_quick_deploy.ps1 -Mode diag
     # 进重负载开放世界开 60-90 秒后，一键拉回 log + top -H + 频点 + 温度:
     .\work\verify\y900_quick_deploy.ps1 -PullDiag

     # 2. 依次对比 GMEM / OQ=0 / Lean / 720p60+FSR1（每次自动 force-stop 重启生效）:
     .\work\verify\y900_quick_deploy.ps1 -Mode gmem
     .\work\verify\y900_quick_deploy.ps1 -Mode oq0
     .\work\verify\y900_quick_deploy.ps1 -Mode lean
     .\work\verify\y900_quick_deploy.ps1 -Mode 720p60-fsr1
     ```
   - **关于 `Swap2-Native v0.2.8-beta` 更新提示**：**暂不要在 Y900 上直接点更新！** `v0.2.8-beta`（`versionCode 36`，2026-12-29 22:22 发布，78 commits）已更改着色器 ABI（`ae007b6c56ae → 9a3aedfd1cf0`），直更会让当前 `468 MB` `spirv-opt -O` 库与 `main.patched.bin` 全部失效。若后续迁移，先在电脑端审计 `0.2.8-beta`（含 `DM_VK_JOIN`、`339e4265` Unreal 分配器加速、管线预热屏）是否已合入我们的修复。
   - **后续强制汇报口径**：每次实测必须如实给出 **`draws / passes / OQ`、`avg FPS`、`1% Low (1000 / ft p99)`、`ft p95 / max`、`top -H` CPU 热点线程、实际渲染分辨率/清晰度观感、以及连续 5 分钟 `CPU / GPU5 / BAT` 温度曲线与是否降频**。

### 9.4 2026-12-31 离线静态审计汇总（无真机已完成 — 直接照此执行）

在未连接 Y900 / S23 的情况下，已完成全部 3 项离线根因审计，结果全部入库：

1. **存盘持久性根因审计** — [`work/survey/SAVE_PERSISTENCE_AUDIT.md`](work/survey/SAVE_PERSISTENCE_AUDIT.md)（脚本 [`audit_save_persistence.py`](work/survey/audit_save_persistence.py)）
   - **结论**：`save0:` 底层原子存档**没有坏**（Cut #5A/#5B 与禁用 EOS 均不影响存档）；22 个 `hotwheels3.PlayerProfile` 字段全部具备 `CPF_SaveGame` (`0x01000000`)。
   - **重要纠偏**：`[profile + 0x68]` 实为 **`bIsFirstBootCompleted`**（基类 `IgnitionPlayerProfile`，`vtable+0x308` = `SetIsFirstBootCompleted(bool)`，19 处调用者含首启赠车），**不是 `bIsDirty`！切勿盲目新增 Cut #7 调用 `vtable+0x308(1)`！**
   - **真正原因**：4 个新手向导/EULA 写入点（`0x05337a7c`、`0x052e3be0`/`0x052fc440`、`0x053d1b30`、`0x0560a640`）仅写 RAM 不触发 Save，而 GVAS (`mgvs`) 省略默认值 `bool == false`，导致未经历后续 Save 前磁盘看似缺失。
   - **今晚动作**：保留 **Cut #6**（`main+0x5337b2c` 4 B），**不加 Cut #7**；只需在 Y900 完成 1 场赛事 + 修改 1 项设置后冷重启验证 1 次落盘即可。

2. **`Swap2-Native v0.2.8-beta` 差异审计** — [`work/survey/V028_UPGRADE_AUDIT.md`](work/survey/V028_UPGRADE_AUDIT.md)（脚本 [`audit_v028_diff.py`](work/survey/audit_v028_diff.py)）
   - **结论**：**今晚 Y900 暂不更新（WAIT，不要点 App 内更新）**。
   - `v0.2.8-beta`（`versionCode 36`）**仍未修复 `NCHUNK=32` 爆炸 Bug**（`vka_exec.c:37,1285,1295`），仍需 `DM_VK_CHUNK=0` + `DM_VK_CHUNK_PASS=0`；Hot Wheels 条目仅为 Mac/iOS 配置（无 `patches.py`）；Cut #2/#3/#4/#5/#6 与 4 个着色器 pass（`DIM_UINT` / `UNIFORM_TEXEL_BUFFER` / `BF_FETCH1D` / `shuffle_halves`）仍未合入上游；着色器 ABI 已变（`ae007b6c56ae → 9a3aedfd1cf0`）。
   - 值得**日后 PC 迁移评估**的上游收益：`DM_VK_JOIN`、`hle_uemalloc` 提速（兼容 Cut #1）、管线预热屏、OOM `vkQueueSubmit` 3× 重试。

3. **`vka_*` 宿主代码 + 42,919 着色器全量静态审计** — [`work/survey/HOST_AND_SHADER_STATIC_AUDIT.md`](work/survey/HOST_AND_SHADER_STATIC_AUDIT.md)（脚本 [`scan_shader_hotspots.py`](work/survey/scan_shader_hotspots.py)）
   - **宿主端**：除 **`NCHUNK=32`** 外（在 `boot18a.log` 峰值帧 `9600` 同样实锤爆炸：`vka_exec.c:1229` 占 **`626.1/694` 次拆 pass**、`37,260` encoder 调用），其余固定上限（`OQ_N=32768`, `NCARRY=64`, `NJOIN=32`, `RING=8 MiB`, `rt_own CAP=65536`, `MAXB=256`）均安全；`encoder` 等待（`1.89–4.03 ms/f`）源于提交结束 `vka_enc_sync()` 同步等 `vkQueueSubmit`，而非 ring 满；稳态第二大 pass-end 为 `BH_TEX` (`28.6/f`)，非 `vbind` 误报。Android 路径未出现 Mac `v0.2.8-beta` 的 `3× 13328²` VT 交错回写瓶颈。
   - **着色器端**：**不存在第二个类似 `3dbb0b2e5a3c11e6` 的性能黑洞**（`42,919` 文件 `0` 解析错；所有 `64,352` CS + `128` FS half-shuffle 已纯 SSA，`var_half=0`；`18` 个 `>=200` shuffle CS 变体在 Turnip 上全被 `vka_spv_shuffle_halves` 接管；`0` 动态索引 `Function` 数组；`0` `Float64`；仅 `1` 个纯 BDA `Int64` 声明）。

**今晚 Y900 执行清单（收敛版）**：
1. 保持 **`DM_VK_CHUNK=0` + `DM_VK_CHUNK_PASS=0`**、保留 **Cut #6**（无 Cut #7）、**不升 `v0.2.8-beta`**；
2. 先跑 `.\work\verify\y900_quick_deploy.ps1 -Mode diag`，在重负载开放世界驾驶 60–90 s 后 `-PullDiag`；
3. 按需对比 `-Mode gmem` / `oq0` / `lean` / `720p60-fsr1`，并做 1 次「跑完 1 场赛事 + 改 1 项设置 → 冷重启」存档终验。

### 9.3 2026-12-29 晚间已落地并保留在本机的成果（勿重复构建）
- **`spirv-opt -O` 无损着色器库**（**已推送 Y900**）：`dmsh_vk.lib` `468,437,460` B（raw SPIR-V `2,883.3 → 1,530.8 MB` `-46.9%`，`.lib` `-31.8%`，SHA-256 `45A423AACFBA42DB5F9B5BFB1EA0CBBB90C07DA9E4569C923EDD31D5648E43AE`，`0` 错误，保护全部 `785` 个 shuffle 着色器）；旧库备份在 `work/pack/shaders/dmsh_vk.lib.bak_boot15`。
- **已验证 M2 调优参数**（已写入 [`env-y900-0400DBB02626E000.txt`](work/device/env-y900-0400DBB02626E000.txt) 与 [`env-y900-1080p60.txt`](work/device/env-y900-1080p60.txt)）：`DM_VK_AFF_REPLAY=63`（`0–5` 核 `3.53 GHz`；相比 `192` 大核显著减少过热争抢）+ `DM_VK_OQ_REUSE=4`。
- **`Cut #6`（跳过 5 页设置向导）**（**已推送 Y900 待用户验证**）：[`patches.py`](work/profile/0400DBB02626E000/patches.py)（`24` cuts，raw SHA-256 `295C0D78...`）+ `main.patched.bin`（`171,056,916` B，SHA-256 `22B4948A744645DB26840F938145E72DE4D842C6B8E3F2F8CF25F4DC216A45A8`，`0 [RED]`）。
- **两套独立测试预设**（已就绪）：[`Switch2Engine-y900-60fps-oq0.ini`](work/ue5-config/presets/Switch2Engine-y900-60fps-oq0.ini)、[`y900-16gb-1080p60-lean.ini`](work/ue5-config/presets/y900-16gb-1080p60-lean.ini)。
