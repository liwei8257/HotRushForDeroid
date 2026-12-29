# Agent Handoff — Lenovo Legion Y900 (`HA2G8HTX`) 零重复接力文档

> **给下一个 Agent 的第一句话**：先通读本文件。**项目所有画质、黑屏、光照、彩虹块、远景暗带、8 GB OOM、`20 ms` 单着色器 GPU 瓶颈与启动双离线联网弹窗均已在 2026-12-29 `boot7`–`boot17` 全部根治并通过实机验证！**（8 GB S23 `boot15` 实机已达：**开放世界 `28.8–29.1 FPS` [`GPU p50 = 32.08–32.20 ms`]**、**车库锁 `30.0 FPS` [`GPU p50 = 19.97 ms`]**、**`SoC 64.5°C` [`-19.6°C`, 零热节流]**、**120+ s 零 OOM / 零暗带 / 零彩虹块**；`boot17` 单按 `A` 跳过全部启动离线弹窗直达 `+ Continue`！）。今晚直接在 16 GB Y900 上同步最新 **`patches.py` (`D971F1A4...`)** + **`main.patched.bin` (`0768DF4F...`)** + **`dmsh_vk.lib` (`E0324864...`)** 并跑满 **3D 开放世界 ≥ 300 秒（5 分钟）最终验收**！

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
| `work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib` | 当前 ALdg 修复版着色器库（`624,198,797` B，SHA-256 `FFC008A1C97A16549D20894BFC700BFE5E68982B129AA8043BDE373FD04717BC`） |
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
2. **[`work/device/env-y900-0400DBB02626E000.txt`](work/device/env-y900-0400DBB02626E000.txt) 已是最佳基线**，内容如下：
   ```ini
   DM_OPMODE=0
   DM_WINDOW_SIZE=1920x1080
   DM_FPS_TARGET=30
   DM_VK_PRESENT_FILTER=nearest
   DM_ROMFS_OVERLAY=/sdcard/Switch2/Mods/0400DBB02626E000/ue5-preset/romfs
   DM_OVERLAY=1
   DM_VK_STATS=0
   DM_LONGFRAME=0
   DM_VK_MEM_CENSUS_S=0
   DM_LONGFRAME_THREADS=0
   DM_VK_DEPTH_FEEDBACK_SPLIT=0
   DM_VK_OQ_DEPTH_ONLY=1
   DM_VK_OQ_PRECISE=0
   DM_VK_TBUF_IMG_ANY=1
   ```
   - **切勿**改为 `DM_MEM_FILEBACK=0`、`DM_VK_PLACE_SHADER_POOLS=1` 或 `DM_VK_ALIAS=placed`（`Run10` 已证实这会在进大世界加载时多占 ~2 GiB / 20k+ mmaps，直接触发 Android 低内存强杀）。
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
| `DM_VK_TBUF_IMG_ANY=1` | 清零全部 `94491a2226911645` 未绑定 `TEXTURE_BUFFER` 报错（`pass 63` `20/256 → 256/256`） | [`env-y900-0400DBB02626E000.txt`](work/device/env-y900-0400DBB02626E000.txt) |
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

## 6. Y900 实机进游戏操作顺序（ADB 自动化必读）

以下顺序经用户亲测纠偏，严格照做（**不要卡在重试菜单或 `+` 界面**）：
1. **标题画面（`PRESS ANY BUTTON`）**：按任意键（如 `A`）。
2. **联网重试菜单（`RETRY` / `CANCEL`）**：**方向键往下**，选择 **`CANCEL`** 跳过联网。
3. **需要按 `+` 的菜单**：**持续连续按 `+`（Plus/Start）**，直到进入主菜单/车库。
4. **车库 / 选择载具界面**：按 **`A`** 选择载具进入大世界。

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
