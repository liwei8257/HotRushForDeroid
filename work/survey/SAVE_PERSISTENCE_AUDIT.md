# Workstream 1 — 存盘机制离线根因审计（`0400DBB02626E000`）

> **审计日期**：2026-12-31（纯离线反汇编 `main.patched.bin` + 反射元数据 `game_classes.tsv`，零真机依赖）
> **复现脚本**：[`work/survey/audit_save_persistence.py`](audit_save_persistence.py)
> **结论先行**：**底层 `save0:` 存盘系统没有坏，不需要（也不应该）盲目加 `Cut #7`。** `PlayerProfile` 中那 23 个首启/引导标志在磁盘上缺失/`false`，不是因为 `CPF_SaveGame` 缺失，也不是因为离线补丁（Cut #5A/#5B）或 EOS 禁用破坏了存档——而是因为 **GVAS 默认省略 `false` 布尔值**，且 UI 侧写标志时**只改内存不主动落盘**，依赖后续真正的存档事件（改设置、完赛、解锁车辆）顺带写入。

---

## 1. 关键事实（100% 字节级反汇编核验）

### 1.1 `CPF_SaveGame`（`0x01000000`）完全正常
解码 `hotwheels3.PlayerProfile`（`fcp=0x9709220`，45 项属性）、`ignitiongameplay.IgnitionPlayerProfile`（基类，`fcp=0x9257d60`，`size=0x2e8`，43 项属性）与 `hotwheels3.GameSpecificPlayerProfileSaveGame`（`fcp=0x95f5168`，41 项属性）：

- **`PlayerProfile` 顶层标志全部带有 `CPF_SaveGame` (`0x0040000001000000`)**：
  - `FirstGift` (`+0x10d5`, `SetBitFunc=0x05085e8c`) — **`SAVE=Y`**
  - `FirstOptionSetup` (`+0x10d6`, `0x05085e9c`) — **`SAVE=Y`**
  - `WelcomeScreen` (`+0x10d7`, `0x05085eac`) — **`SAVE=Y`**
  - `FirstRace` (`+0x10d8`, `0x05085ebc`) — **`SAVE=Y`**
  - `bIsEulaAccepted` (`+0x10d9`, `0x05085ecc`) — **`SAVE=Y`**
  - `bIsMissionFirstBoot` (`+0x10da`, `0x05085edc`, ctor 默认 `1`) — **`SAVE=Y`**
  - `bMissionTutorialCompleted`..`bEpicPairInfoDialogShown` (`+0x10db..0x10e2+`) — **`SAVE=Y`**
- **`GameSpecificPlayerProfileSaveGame` 关键容器全部带有 `CPF_SaveGame`**：
  - `PlayerProfile@0x60` (`0x0124080001000000`)、`VehicleCollection@0x68`、`VehiclesObtained@0x78`、`UnlockedPerks@0x88`、`OfficialTrackProgress@0xf8`、`UserSettings@0x308`。
- **`PlayerProfile` 构造函数默认值**（`0x05086244`）：`str wzr, [x19, #0x10d5]; strh 0x0100, [x19, #0x10d9]` → `+0x10d5..+0x10d9` 全部默认 **`false`**，仅 `+0x10da` (`bIsMissionFirstBoot`) 默认 `true`。

### 1.2 纠正一个危险的误判：`+0x68` 是 `bIsFirstBootCompleted`，不是 `bIsDirty`
- 从 `IgnitionPlayerProfile`（`fcp=0x9257d60`）属性表确认：
  - **`[profile + 0x68]` = `bIsFirstBootCompleted`**（`SAVE=Y`）。
  - `PlayerProfile::vtable+0x308`（`0x04c58000`）= **`SetIsFirstBootCompleted(bool)`**：写 `[x0+0x68]`、递增 `[x0+0x3c]` 并广播 `[x0+0x28]` 委托列表。
  - `0x0214d394`（`ldrb w0, [x0, #0x68]; ret`）= `IsFirstBootCompleted()`，共 19 处调用（如 `0x051dc558` 检查若为 `0` 则执行 `GrantFirstBootVehicles` `0x55c0b00` → `SetIsFirstBootCompleted(1)` → `SetFirstRace(1)`）。
- **风险提示**：**绝对不要**为了省掉向导就在 `OnExit` 里盲目调用 `vtable+0x308(1)`，那会跳过首启赠车与 `FirstRace` 初始化流程！现有 `Cut #6`（`main+0x5337b2c`, 4 B `mov w8, #1`）只改分支不改存档状态，远更安全。

### 1.3 为什么这 23 个标志在磁盘 `PlayerProfile` 上缺失/`false`？
逐个反汇编全部写入点：

| 标志 | 偏移 | 写入地址 | 是否立即调用 Save / SetDirty？ |
|---|---|---|---|
| `FirstOptionSetup` | `+0x10d6` | `UFirstBootGameOptionsFSMState::OnExit` (`0x05337a7c`) | **否**（`strb #1` 后直接 `retab`） |
| `WelcomeScreen` | `+0x10d7` | `0x053d1b30` | **否**（仅置位后弹出 UI） |
| `FirstRace` | `+0x10d8` | `SetFirstRace` (`0x0560a640`) | **否**（仅在 `w1=1` 时调用 `0x55dd2ac`） |
| `bIsEulaAccepted` | `+0x10d9` | `0x052e3be0` & `0x052fc440` | **否**（`strb #1` 后直接 `UFsmState::Transition`） |

再结合 UE GVAS 序列化规则（`mgvs` writer `0x04064194` → `UIgnitionSaveGame::Serialize` `0x040637f8` → `0x04064af0`）：
1. **写盘路径本身完好无损**：`SetIsSaving(true)` + 写 `mgvs` (`0x7376676d`) 头与版本 `3` + 正常调用 `SerializeTaggedProperties`，`boot18a` 已证实 `save0:` 完成 **13 次原子提交**（`Career` 589 KB + `PlayerProfile` 100 KB）。
2. **`Settings`（`zh-Hans`、单位）与 `Career` 会主动触发保存**，所以测试中修改语言/单位能立即落盘。
3. **而 `FirstOptionSetup` / `bIsEulaAccepted` / `WelcomeScreen` / `FirstRace` 只改内存**；如果测试时还没打完首场赛事或未再次触发真正的 `PlayerProfile` 写盘，这些布尔值在磁盘里就还是默认 `false`——GVAS 会直接省略默认 `false` 属性，看起来就像“23 个标志全丢了”。
4. **Cut #5A / #5B 与 `OnlineSubsystemMilestoneEOS bEnabled=false` 零干扰**：`0x04bb34f4`（被跳过的 Popup #2）仅负责构造重试对话框；`save0:`（`nn::fs::MountSaveData` / `Commit`）完全未动。

### 1.4 关于 `main.changed.tsv` 重叠检查
- `0x5337ae`、`0x5337b2`、`0x560a65`、`0x52e3c0`、`0x52fc45`、`0x53d1b6` 在 `main.changed.tsv` 中均为 **`0` 命中**。

---

## 2. 结论与建议（无需 `Cut #7`）

1. **维持现有 `Cut #6`（`main+0x5337b2c`，4 B）**：零副作用地跳过重复的 5 页首启设置向导，已实测通过。
2. **不要盲加 `Cut #7`**：`save0:` 写盘、序列化、`CPF_SaveGame` 均无缺陷；等下次真机（Y900 或 S23 均可）做 **1 次冷重启闭环验证**：
   - 修改 1 项设置 + 完成 1 场完整赛事/解锁进度 + 等待几秒让 `save commit` 落盘 → 冷重启 App；
   - 核对 `Career`、`PlayerProfile`（含 `FirstRace`、`bIsFirstBootCompleted`、语言、车辆）是否 100% 保留。
3. **仅当**冷重启后证实「完成首场赛事后 `FirstRace` / 生涯进度依然丢失」，再顺着 `SaveGameFsmState` (`0x050c2930`) / `ClientAutosaveComponent` (`0x04ef6920`) / `0x04064af0` 抓取运行时 `save commit` 次数与文件对比做定点修复。
