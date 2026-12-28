# Agent Handoff — Lenovo Legion Y900 (`HA2G8HTX`) 零重复接力文档

> **给下一个 Agent 的第一句话**：先通读本文件。项目已完成 ~90%，所有启动崩溃、温控、OOM、着色器 `Workgroup ArrayStride` 和影响 49.7% 着色器的 `ALdg` 寄存器覆盖 bug **都已修好并验证**；**不要重做环境搭建，不要重复排查已排除项**，直接从第 5 节的「唯一剩余画面阻塞（Ryujinx `BindlessElimination.cs:67`）」接着推进。

- **更新日期**：2026-12-28（接力基准 commit：`dba9a71`）
- **仓库**：`https://github.com/liwei8257/HotRushForDeroid.git`（分支 `main`）
- **目标游戏**：*Hot Wheels Infinite Rush*（Title ID `0400DBB02626E000`，Switch 2 `v1.0.9`，UE `5.7.4`，NVN2）
- **宿主与驱动**：`Swap2-Native 0.2.7-beta`（`com.swap2native`，Vulkan chain `ae007b6c56ae`，ABI `7e14cf450ab9`）+ `Swap2-Turnip`（`Mesa 27.0.0-devel git-b83e3d2261`）
- **相关文档**：总览与 S23 路线见 [`HANDOFF.md`](HANDOFF.md)，ALdg 补丁见 [`tools/patches/ryujinx-aldg-pred-ra-clobber.patch`](tools/patches/ryujinx-aldg-pred-ra-clobber.patch)

---

## 1. TL;DR 与当前状态（约 90% 就绪）

- **最终目标**：在 **Lenovo Legion Y900 13"（`LENOVO TB522FU` / ADB `HA2G8HTX`）** 上运行 *Hot Wheels Infinite Rush*，达成 **超分/输出 1080p 30 FPS 稳定游玩**，并通过 ADB 实测验证 **进入大世界 ≥ 5 分钟（300 s）不崩溃且 3D 画面正常渲染**。
- **已完成并验证**：
  - 完整部署到 Y900（`.nup`、`0.2.7-beta` APK、`Swap2-Turnip`、profile、overlay、`env`、`android-pack`）。
  - 启动崩溃、EOS 离线崩溃、Overlay 挂载（`pakchunk0-Switch2_P.{pak,utoc,ucas}`）全部清零。
  - **性能与温控突破**：`DM_VK_DEPTH_FEEDBACK_SPLIT=0` 让 render pass 结束次数降 **41.7×**（`2,380 → 57.0/frame`），replay CPU 降 **8×**（`23.5 → 2.6–3.0 ms`），SoC 温度降 **-20°C**（`99.6°C → 65–79.9°C`，电池 `30–34°C`）。
  - **OOM 安全基线已确立**：保留 Swap2-Native 默认 `DM_MEM_FILEBACK=1`、`DM_VK_PLACE_SHADER_POOLS=0`、`DM_VK_ALIAS=prefer`。
  - **着色器修复 #1（`Workgroup ArrayStride`）**：88 个 CS 全部通过 `spirv-val 2026.5`（`42,914 / 42,919` OK，`55,735` 模块过校验；仅剩 5 个 Ampere opcode `0x394` CS 不支持）。
  - **着色器修复 #2（Ryujinx Ampere `ALdg`）**：解决影响 **`21,345 / 42,919`（49.7%）** 着色器的 `Rd == Ra` 谓词清零覆盖 bug。**`Run11` `pscan` 已证明 3D 延迟渲染管线完全恢复**：
    - G-Buffer（`7323/7326/7325`）：`0/256` → **`121/256`**（`max 0.973 / 0.988 / 0.998`）
    - HZB（`9132`，全部 10 层）：`0/256` → **`256/256`**
    - Velocity（`8879`）：`0/256` → **`47/256`**
    - 光照后 HDR 3D `SceneColor`（`7322`，`1920×1080`）：`0/256` → **`50/256`**（`max 2.531 / 1.953 / 2.938`）
- **唯一剩余画面阻塞**：
  - 3D 车库已在 `SceneColor` 画出来，但后处理计算着色器 **`084f9881c2db1bc1`**（`cs_global.bin#2889`）命中 `Ryujinx` 的 **`BindlessElimination.cs:67`** 报错：`Failed to find handle source for bindless access of type "texture2D".`，导致纹理读取被替换成 `Const(0)` 并把输出缓冲写为全黑 `0/256`。
  - 全库共有 **`250` 个**同类报错着色器（**`27` 个 CS** 含 `cs_global.bin#2880..#2896`，**`223` 个 PS**）。
- **性能预期（为什么 30 FPS 并不远）**：
  - `Run12a` 看到的 `9.4 FPS` 只是为了绕过上述 CS 临时开启了很重的 **TSR**（`r.AntialiasingMethod=4`）。
  - 在正常的 **TAAU**（`r.AntialiasingMethod=2`）+ `DM_VK_DEPTH_FEEDBACK_SPLIT=0` 下，`Run11` 日志实测车库已跑出 **`26.7–27.3 FPS`**（启动/菜单稳 **`30.0 FPS`**），replay CPU 仅 `2.6–3.0 ms`。修完 bindless 并切回 TAAU 后即非常接近稳 30 FPS。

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

## 3. 开工前必查的当前配置状态（重要！）

1. **[`work/ue5-config/presets/y900-16gb-1080p30.ini`](work/ue5-config/presets/y900-16gb-1080p30.ini) 目前停留在 `Run12a` 的 TSR 测试态**：
   - 两处（`[Switch2Handheld DeviceProfile]` 与 `[Switch2Console DeviceProfile]`）当前均开启了 `r.AntialiasingMethod=4`（TSR），而原 **TAAU** 行（`r.AntialiasingMethod=2`、`r.TemporalAA.Upsampling=1`、`sg.AntialiasingQuality=3`、`r.TemporalAA.Quality=2`、`r.TemporalAA.AggressiveAntighosting=1`）被注释掉了。
   - 实测 TSR **既没绕过 `084f9881c2db1bc1`，又把帧率从 `27–28 FPS` 拖到 `9.4 FPS`**。
   - **修复 bindless 后（或做 FXAA 测试后），务必切回 TAAU 并重跑 `python work\ue5-config\build_overlay_paks.py`！**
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

## 5. 下一步精确执行路线（推荐顺序）

### 路线 A（可选，5 分钟快速验证）
在 `work\ue5-config\presets\y900-16gb-1080p30.ini` 临时把两处 AA 设为 `r.AntialiasingMethod=1`（FXAA）+ `r.TemporalAA.Upsampling=0`，重跑 `python work\ue5-config\build_overlay_paks.py` 并推 overlay 到 Y900，验证能否直接绕过 `084f9881c2db1bc1` 并让 3D 车库亮屏。

### 路线 B（推荐主线，彻底根治 250 个 bindless 着色器）

1. **定位精确代码位置**：
   - 文件：`tools\ryujinx_fixed\src\Ryujinx.Graphics.Shader\Translation\Optimizations\BindlessElimination.cs`
   - 报错行：**第 67 行**：
     ```csharp
     gpuAccessor.Log($"Failed to find handle source for bindless access of type \"{typeName}\".");
     ```
   - 注意：Swap2-Native（`nxnative`）已在同文件 **第 77–160 行**写了 `TryTableHandle`，专门处理 UE 在 `c[2]` 中的句柄 `PhiNode`。
2. **单跑 `084f9881c2db1bc1`（`cs_global.bin#2889`）定位为何三条路径全落空**：
   - 用 `tools\dmsh_xlate_fixed\dmsh_xlate.cmd` 单独翻译 `084f9881c2db1bc1`，查明它的 `texture2D` handle 表达式为何依次未通过 `TryConvertBindless`、`TryTableHandle`、`GenerateBindlessAccess`（重点排查 `BitwiseOr` / `Shift` / `Copy` / `ConditionalSelect` / `PhiLeaves` / `IsTableWord` / `IsBindlessHandleAllowed`）。
   - 同时核对 `cs_global.bin#2880..#2896` 与其它 27 个 CS / 223 个 PS 是否同一模式。
3. **打补丁并重编 `dmsh_xlate_fixed`**：
   - 在 `tools\ryujinx_fixed\` 修改代码；
   - 导出干净 unified diff 到 `tools\patches\ryujinx-bindless-handle.patch`；
   - 使用本地 `.NET 10` SDK 重编（**确保 `tools\dmsh_xlate_fixed\dmsh_xlate.cmd` 仍在**）：
     ```powershell
     .\tools\dotnet10-sdk\dotnet.exe build Swap2-Native\dm\gfx\tools\dmsh_xlate\dmsh_xlate.csproj -c Release -p:RyuSrc=c:\Users\Wei\Desktop\hotapk\tools\ryujinx_fixed -o tools\dmsh_xlate_fixed
     ```
4. **增量重编受影响的 250 个着色器（切勿全量重编 42,919 个！）**：
   - 先删除 `work\pack\shaders\lib\v-ae007b6c56ae\results\` 下这 250 个 key 对应的 `.r` 文件（`build_shaders_parallel.py` 会跳过已缓存 `.r`）；
   - 执行增量重编：
     ```powershell
     $env:XLATE = "c:\Users\Wei\Desktop\hotapk\tools\dmsh_xlate_fixed\dmsh_xlate.cmd"
     $env:DM_ALLOW_PATCHED_XLATE = "1"
     .\.venv\Scripts\python.exe tools\build_shaders_parallel.py
     ```
   - 若这批 key 里包含那 88 个 WG-stride CS，补跑：
     ```powershell
     .\.venv\Scripts\python.exe work\pack\fix_wg_stride_rebuild.py
     ```
   - 确认输出日志中 `Failed to find handle source for bindless access` 归零（或不再包含 `084f9881c2db1bc1`），并将新生成的 `dmsh_vk.lib` + `inputs.tsv` 拷贝至 `work\pack\android-pack\shaders\v-ae007b6c56ae\`。
5. **切回 TAAU 并重新部署到 Y900**：
   - 将 [`work/ue5-config/presets/y900-16gb-1080p30.ini`](work/ue5-config/presets/y900-16gb-1080p30.ini) 两处 AA 恢复为 TAAU（`r.AntialiasingMethod=2`、`r.TemporalAA.Upsampling=1` 等 5 行取消注释，注释/删除 TSR 行）；
   - 运行 `python work\ue5-config\build_overlay_paks.py` 重建 overlay；
   - 运行 [`work/verify/deploy_to_phone.ps1`](work/verify/deploy_to_phone.ps1)（如 APK/驱动/`.nup` 已在平板上可加 `-SkipApk -SkipDriver` 并省去 `-PushNup`）推送 pack + overlay + [`work/device/env-y900-0400DBB02626E000.txt`](work/device/env-y900-0400DBB02626E000.txt)；
   - **清理平板上旧的 Swap2-Native PSO 缓存**（避免继续命中旧黑屏 pipeline）。

### 5.1 最终验收标准（Goal Gate）
1. 通过 ADB 截图（`screencap`）并由用户/图像检查确认：**3D 车库 & 3D 开放世界画面真实亮屏渲染**（不只是 UI 叠加层）。
2. 进入开放世界后连续跑满 **≥ 300 秒（5 分钟）**，期间周期性检查：
   - 进程存活（无闪退、无 ANR、无 LMK 强杀）；
   - 帧率接近 **30 FPS**；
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
