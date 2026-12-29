# Hot Wheels Infinite Rush (0400DBB02626E000) build-specific patches, keyed by NSO build ID.
# SDK cuts live in dm/tools/sdk_patches.py (sdk 820cd7d096aac448693f504400cc2375 is already registered there).
CUTS = {
    # v0 (1.0.9, UE 5.7.4, CL 1909827):
    # 1) UE 5.7.4 FMallocBinned3 fixed-malloc globals: dm/tools/ue_malloc.py cuts nninitStartup's call to
    #    FMallocBinned3::FMallocBinned3 (main+0x13570 -> bl #0xac100) to NOP + OBS_UE_MALLOC (installing host malloc vtable
    #    at *(main+0x9ecb0f0)). In UE 5.7.4, the tail of FMallocBinned3::FMallocBinned3 (main+0xac638..0xac650) is the ONLY
    #    place that sets *(main+0xa3188f8) = this (GMallocBinned3 / GFixedMalloc) and *GOT[0x9e2d5e8] (main+0xa341568,
    #    GFixedMallocLocationPtr) = &main+0xa3188f8. Without it, GameThread SIGSEGVs at main+0x14a610 (ldr x8, [x0=0]).
    #    Repurpose unused mov x1, xzr at 0x1356c (x0 = main+0x9ecb0f0) to call the ctor tail at 0xac638, storing x0 and
    #    returning right into OBS_UE_MALLOC at 0x13570.
    # 2) Unhooked nn::fs::GetCacheStorageMax(int*, int64_t*): dm/host/hle_fs.c hooks MountCacheStorage/CreateCacheStorage/
    #    GetCacheStorageSize/OpenCacheStorageList but not _ZN2nn2fs18GetCacheStorageMaxEPiPl, so sdk+0x3e68ac calls
    #    nn::am::GetApplicationFunctions() -> NULL and SIGSEGVs at sdk+0x3e68b0 (ldr x8, [x0=0]). All 6 callers in main
    #    pass non-null stack pointers; Switch2Engine.ini declares CacheStorageIndexMaxHexValueCorrected=0 and
    #    CacheStorageDataAndJournalSizeMaxKB=0 (non-indexed 48 KB single cache mounted via hooked MountCacheStorage("cache")).
    #    Replace the 16-byte PLT stub at main+0x7a2b5b0 in place with: *x0=0; *x1=0; return 0 (RES_OK).
    # 3) UE 5.7.4 NVN2RHI streamed packaged BC texture corruption (Bug #1): when UE5 streams a cooked packaged 2D BC
    #    texture up (e.g. 64x64 lv=7 -> 512x256 lv=10), RHIAsyncReallocateTexture2D / FTexture2DStreamIn calls
    #    CopySharedMips (main+0x141a980) -> nvnCommandBufferCopyTextureToTexture to copy the already-resident tail mips
    #    before UE5's async IO writes the new pre-swizzled fine mips (lv 0..2) directly into CPU-mapped pool storage.
    #    In Swap2-Native 0.2.7-beta, copy_t2t sets im->gpu_owned = 1 and vka_mipcopy.h:61 rejects block-compressed
    #    formats (bw != 1), so vka_tex_prepare permanently drops all subsequent CPU writes of lv 0..2 and leaves GPU
    #    VRAM stuck on stale recycled pool bytes. Because OldTex and NewTex share the exact same packaged layout[0]
    #    (tileH copied from OldTex->Desc.ExtData), their shared pre-swizzled mip tails are 100% byte-for-byte identical
    #    (verified across 3,150 format/size/tileH/drop combinations). Hook main+0x141a980 into dead space inside the
    #    cut FMallocBinned3 ctor (main+0xac200..0xac4e0, after vtable store at 0xac188): for packaged (bit 2 of +0xe8)
    #    non-RT/non-UAV/non-sparse/non-linear 2D textures with matching format, valid CPU pointers ([res+0x90]), and
    #    identical tail byte length from nvnTextureGetViewOffset, memcpy the shared mip tail on the CPU so im->gpu_owned
    #    stays 0 and ST_TRACK cleanly uploads all streamed mips. All other textures fall back bit-identically to 0x141a988.
    # 4) UE 5.7.4 NVN2RHI pure-texture pool separation (100% lossless DMA-BUF & fileback fix): stock UE5 puts ALL
    #    non-compressible textures into Type 2 (flags=0x64 = CPU_CACHED|GPU_CACHED|SHADER_CODE, mixed with vertex/index/
    #    uniform buffers; Type 0 has zeroed buckets and falls through to Type 2 at 0x13ba598), and unconditionally calls
    #    nvnMemoryPoolGetBufferAddress at all 4 allocate sites (0x13ba620, 0x13d02d4, 0x13d0540, 0x13d0650) including on
    #    Type 1 (0xa1 compressible RTs/depth) and on Free() (0x13d0830) for CPU_NO_ACCESS pools. In Swap2-Native
    #    0.2.7-beta, SHADER_CODE causes nvnTextureInitialize (hle_nvn.c:923) to place texture pools as unswappable GPU
    #    DMA-BUF ("a texture in a shader-code pool") while GetBufferAddress places Type 1 RT pools ("the pool's address").
    #    FNVN2Texture (sole nvnTextureInitialize caller 0x13e2f18) never reads [res+0x98] (gpu_addr) and never calls
    #    nvnTextureGetTextureAddress (0 callers). Repurpose Type 0 for all non-compressible textures (flags=0x24, 4
    #    sub-allocator buckets matching Type 2, 1 MiB cutoff written at startup to *(u32*)(main+0x9e817dc)), keep the 3
    #    non-texture w1=0 callers (0x13ba078 GPU-only buffers, 0x13c42cc shader scratch, 0x13e308c ZCull) on Type 2,
    #    change Type 1 flags 0xa1 -> 0xa4 (CPU_CACHED|GPU_CACHED|COMPRESSIBLE so Free calls nvnMemoryPoolMap instead of
    #    GetBufferAddress and fbk stays 0 with 0 tmpfile syscalls / 0 DMA-BUF), and skip GetBufferAddress for pool_type
    #    < 2 via a 168-byte .text-only cave at 0xac4e0..0xac588 (176 B free before 0xac638). Type 2/3/4/5 are untouched.
    # 5) Startup offline network-failure popup skip (68 B total, 0 cave bytes, 100% NULL- & save-safe): in Swap2-Native
    #    offline play, nn::nifm::IsNetworkAvailable returns 0 so Title Screen "PRESS ANY BUTTON" triggers two blocking
    #    in-game UE5 dialogs before Main Menu / Garage / Open World:
    #    (a) Popup #1 ("A communication error has occurred. [A] OK") from UMpProfileInitializationFsmState::ShowErrorDialog
    #        (main+0x4bcf1f0, called after 0x4bceb44 already disables online operations and sets State 11 / exit "Error").
    #        At main+0x4bcf274, replace ldrb w8, [x19, #0x49] (this->bShowErrors) with mov w8, #0 so it takes the built-in
    #        bShowErrors==false path (0x4bcf2b0), leaving NumActiveDialogs ([+0x170]) == 0 and letting State 11 immediately
    #        emit "Error".
    #    (b) Popup #2 ("Milestone services can not be reached. Some contents will not be accessible. [A] RETRY / CANCEL",
    #        loc key DIALOG-OL_MILENET-CONTENTS-LOCKED, used by UGCServicesInitializationFsmStateBP,
    #        StartupInitializeContestTimersFsmContainerStateBP, FSMCS_StartupSyncAffiliateRewards, and
    #        StartupClientUploadProfileFSMStateBP — all subclasses of UIgnitionOnlineOperationsWithLoginState) from
    #        UIgnitionOnlineOperationExecutableFSMState::OnEnter (main+0x4bb343c, button array [4=RETRY, 8=CANCEL]).
    #        Right after MainState (x20) is resolved and stored to [x19+0x48] at main+0x4bb34b0, replace 0x4bb34b4..0x4bb34f4
    #        (16 insns, 64 B, 0 branch targets into range) with the exact CANCEL callback path (0x4bb73d8..0x4bb740c):
    #        set bDialogShown ([x19+0x58]) = 1 and DialogPtr ([x19+0x50]) = NULL (so Tick 0x4bb3728 & OnExit 0x4bb33c8 are
    #        no-ops), call MainState->OnOperationsCancelled() (0x4bc3bc0) if x20 != NULL, build FName("Error") at [sp],
    #        call UFsmState::Transition(this, FName("Error"), 0, 0) (0x405c86c), and branch to epilogue 0x4bb3710 (retab).
    #    OnlineSubsystemNintendo, MileNetOnline, nn::account, and save0: (nn::fs::MountSaveData) remain 100% untouched.
    # 6) Skip persistent 5-page first-boot options wizard (4 B, 0 cave bytes, 0 progression/reward side effects):
    #    UFirstBootGameOptionsFSMState::OnExit (main+0x5337a7c) sets UHWPlayerProfile::FirstOptionSetup (+0x10d6) = 1
    #    in RAM only with no MarkDirty/Save call, and on Y900 (save0:/PlayerProfile, mgvs GVAS) FirstOptionSetup and all
    #    23 top-level 0x0040000001000000 flags remain absent (false) on disk across relaunches, while Settings (zh-Hans,
    #    bIsUsingInches=true) DO persist. UFirstBootOptionsSwitchFSMState::OnEnter (main+0x5337af8) checks [profile+0x10d6]
    #    at main+0x5337b2c: 0 -> [x19+0x50] (launch wizard), !=0 -> [x19+0x48] (skip wizard). Replace ldrb w8, [x0, x8]
    #    with mov w8, #1 (0x52800028); w8 is only read by cmp w8, #0 at 0x5337b38 and overwritten at 0x5337b3c. Unlike
    #    [FirstBoot] SkipFirstBoot=true (QA path running 0x55c0b00/0x55c0ec4 on 6 reward IDs & vehicle bitset and forcing
    #    bIsFirstBootCompleted=1), this leaves Career, PlayerProfile, FirstRace, unlocks, and save0: 100% untouched.
    'e23ebab4466a4e0105140f2196f75e67': [
        (0x1356c, 'e1031faa', '33640294', 'nninitStartup: mov x1, xzr → bl #0xac638 to initialize UE 5.7.4 fixed-malloc globals before OBS_UE_MALLOC'),
        (0xac640, '137d04f9', '007d04f9', 'FMallocBinned3 ctor tail: str x19, [x8, #0x8f8] → str x0, [x8, #0x8f8] (store FMallocBinned3 object main+0x9ecb0f0)'),
        (0xac654, 'ff030791', 'c0035fd6', 'FMallocBinned3 ctor tail: add sp, sp, #0x1c0 → ret (return to nninitStartup+0x13570 with x0 preserved)'),
        (0x7a2b5b0, 'f0200190', '1f0000b9', 'PLT nn::fs::GetCacheStorageMax: str wzr, [x0] (*outMaxIndex = 0; avoids unhooked sdk+0x3e68b0 NULL GetApplicationFunctions)'),
        (0x7a2b5b4, '117240f9', '3f0000f9', 'PLT nn::fs::GetCacheStorageMax: str xzr, [x1] (*outMaxSize = 0; matches Switch2Engine.ini non-indexed cache storage)'),
        (0x7a2b5b8, '10820391', 'e0031f2a', 'PLT nn::fs::GetCacheStorageMax: mov w0, wzr (ResultSuccess)'),
        (0x7a2b5bc, '20021fd6', 'c0035fd6', 'PLT nn::fs::GetCacheStorageMax: ret'),
        (0x141a980, '7f2303d5', '2046b217', 'NVN2RHI CopySharedMips: b #0xac200 to CPU-memcpy shared packaged 2D mip tails without CopyTextureToTexture setting gpu_owned=1 on BC textures'),
        (0xac200, '7fa21ab9a88208b9940000b4800240f9810a40b904000014c0060091010082526c9efd9737fc805274130590604e0df9d70fa07261a21ab9807a04f9219dfd97a88248b92a008052090880528c7a44f9e12300910200825203008e5204008252f42300910b01168bed0308cb0efd44d36b010d8a0d3c43a9e00308aabf010ceb4c0508aa6b019f9a1f410071ab010b8bcd0500d18c11c0daad11c0da8c851f116bba02a929010dcb0d0500518c7d05534d050daa8c050051e933899aad11c0daad1500528c010d0aed032baaed010d8b0f008092ad11c0daef21c99a29010c8bed030d4b6ca600a9ec032faa4a21cd9a4925c99a6ca601a9e2000094aa8248b9e8031faae9031f2a0b00a4524a7d02536a721ab96a1305904a11229115000014ee031f2a0d0180526f725ab9f0010c8bcc010c4b10f27dd3ac0d4c0b102200d10f0acf9a8c651d12ac010c4b8c791f538cf901118c611912eefd0011ce651a12c901090b29010c0b1fd100f1a00300548c0e088b8e3140296d1e088b08050091ae7100b9ac7900b9af8248b9ec7d0c1bac7500b9cc7d03534c792878ad7540b96c09cd1abf01176bc2fbff540e0880522f0080520d0180521f2003d51f2003d5f0030d2aad250f0bce651a53ef651a53df010c6b63ffff54ee0f104bd3ffff17a88248b9010082522901080be803084b290500513401080a88fe3f9115517492e00315aaf39dfd97a0873da9a0a300d1e1031faae20315aaf29efd97b5835df8e1031f2ae20314aae00315aaf1fbe59568fd03b0f8031faa084142fd1900a4521a08805210000014ea031f2a080180524a01144b694300910a0d4a0be00315aae11f80524a651d1202010a4b220100b9e0fbe595b5021c8b180700911fd300f1a00800547b1e188b68725ab9767740b9756300f9340bd61adf02176b820100540a0880522b00805209018052ec03092a29250b0b4a651a536b651a535f01146b63ffff54ea0f0c4b03000014ea031f2a090180520b01148b4a01144b2a0d4a0b', 'ff0303d1fd7b0ba9fb730aa9f96b09a9f76308a9f55b07a9f35306a9e00704a9e20f05a9611400b4421400b43f0002eb00140054f30301aaf40302aaf503032ae00313aa080040f9082140f900013fd6001300b4f30300aae00314aa080040f9082140f900013fd6401200b4f40300aa7f0214ebe011005468a2433989a243390801090a68111036764240f9361100b4974240f9f71000b4d84a40f9b81000b4f94a40f9791000b4d6220091f7220091e00316aab0e205b0104245f900023fd61f040071610f0054e00317aab0e205b0104245f900023fd61f040071a10e0054e00316aab0e205b0103e45f900023fd6fa03002ae00317aab0e205b0103e45f900023fd64803002a1f111e72210d0054e00316aab0e205b0105645f900023fd6fa03002ae00317aab0e205b0105645f900023fd65f03006bc10b0054e00316aab0e205b0105245f900023fd61f0000710d0b0054fa03002ae00317aab0e205b0105245f900023fd61f0000712d0a0054fb03002abf021b6bc20900545f031b6b5c339b1a6803154b9f03086b9c33881a1c09003453031c4b74031c4be00316aab0e205b0109245f900023fd61f0000710d080054fa03002ae00317aab0e205b0109245f900023fd61f0000712d070054fb03002a150080d233020034e0030091b0e205b010ee44f900023fd6e0030091e103132ae2031c2ab0e205b010f244f900023fd6e00316aae1030091b0e205b0103a45f900023fd6f50300aa130080d234020034e0030091b0e205b010ee44f900023fd6e0030091e103142ae2031c2ab0e205b010f244f900023fd6e00317aae1030091b0e205b0103a45f900023fd6f30300aabf021aeb420200547f021beb02020054420315cb680313cb5f0008eb810100542003138b0103158bddfbe595f35346a9f55b47a9f76348a9f96b49a9fb734aa9fd7b4ba9ff030391c0035fd6e00744a9e20f45a9f35346a9f55b47a9f76348a9f96b49a9fb734aa9fd7b4ba9ff0303917f2303d5ffc302d12bb94d14', 'CPU packaged 2D shared-mip-tail memcpy helper in dead cut FMallocBinned3 ctor space (fallback to 0x141a988 for non-packaged/RT/layered textures)'),
        (0x13ba078, '2109680a', '41008052', 'GPU-only buffer alloc: bic w1 -> mov w1, #2 (keep on Type 2)'),
        (0x13c42cc, 'e1031f2a', '41008052', 'NVN shader scratch alloc: mov w1, wzr -> mov w1, #2 (keep on Type 2)'),
        (0x13e308c, 'e1031f2a', '41008052', 'NVN ZCull save alloc: mov w1, wzr -> mov w1, #2 (keep on Type 2)'),
        (0x13e2d08, '48008052', '08008052', 'FNVN2Texture CPU-accessible pool_type: mov w8, #2 -> mov w8, #0 (pure-texture Type 0)'),
        (0x13bb7d8, '29148052', '89148052', 'NVN2 Type 1 (compressible RT) flags: 0xa1 -> 0xa4 (CPU_CACHED|GPU_CACHED|COMPRESSIBLE so Free uses Map, not GetBufferAddress)'),
        (0x13bb84c, 'fdbe9995', '25c3b397', 'NVN2 pool-table init tail: bl #0xac4e0 to enable Type 0 pure-texture buckets (flags=0x24, cutoff=1 MiB, no SHADER_CODE)'),
        (0x13ba620, 'bf061c72', 'c1c7b317', 'FNVN2Memory::Allocate dedicated: skip nvnMemoryPoolGetBufferAddress for pure-texture pool_type < 2'),
        (0x13d02d4, '7f061c72', '9a70b317', 'SubAllocator::Allocate path 1: skip nvnMemoryPoolGetBufferAddress for pure-texture pool_type < 2'),
        (0x13d0540, '7f061c72', '0570b317', 'SubAllocator::Allocate path 2 (new chunk): skip nvnMemoryPoolGetBufferAddress for pure-texture pool_type < 2'),
        (0x13d0650, '7f061c72', 'c76fb317', 'SubAllocator::Allocate path 3 (fallback): skip nvnMemoryPoolGetBufferAddress for pure-texture pool_type < 2'),
        (0xac4e0, '6bf17dd360030291e103142a6b2100d16809c89a4a651d12e4031f2a29010a4b08fd001108657a92b502088b28fd0011e20315aa1c651a125a0200947a8f0ab8e9031baab5021c8b75831ff8288d00fc740700b9df02176b82f8ff546a3300910c088052080180522b0080522e0080521f2003d51f2003d51f2003d51f2003d5ed03082a08250e0b8c651a53ce651a536b0500119f01146b43ffff54ae7d03536c0300b92b0100b9', '016140fd010100fd016d40fd010d00fd017940fd011900fd018540fd012500fd89048052090900b9092100b9093900b9095100b9a9ee04b00a02a0522add07b9c8fbe51568a240391f0900714200005444384c14bf061c723b384c14c8a240391f090071420000546d8f4c147f061c72628f4c1488a240391f0900714200005402904c147f061c72f78f4c14e80f40f908a140391f0900714200005440904c147f061c7234904c14', 'Pure-texture NVN2 pool init + skip-GetBufferAddress trampolines in dead cut FMallocBinned3 ctor space (0xac4e0..0xac588)'),
        (0x4bcf274, '68264139', '08008052', 'UMpProfileInitializationFsmState::ShowErrorDialog: ldrb w8, [x19, #0x49] (bShowErrors) -> mov w8, #0 (skip Popup #1 cleanly)'),
        (0x4bb34b4, 'b30000b488000034e00313aa1ce7dd96c8024039ffcf03a9930000b468000034e00313aa16e7dd96e0e30091e1030191d488e296602640f9ee3f0094e8630091', '28008052686201397f2a00f9740000b4e00314aabe41009401ac01b021340c91e0030091cab6d996e10340f9e00313aae2031f2ae3031f2ae0a4d29788000014', 'UIgnitionOnlineOperationExecutableFSMState::OnEnter: execute CANCEL path (OnOperationsCancelled + Transition("Error")) inline to skip Popup #2 (DIALOG-OL_MILENET-CONTENTS-LOCKED)'),
        (0x5337b2c, '08686838', '28008052', 'UFirstBootOptionsSwitchFSMState::OnEnter: ldrb w8, [x0, x8] (FirstOptionSetup +0x10d6) -> mov w8, #1 (skip repeating 5-page setup wizard cleanly with zero progression/save side effects)'),
    ],
}

BINDING = [
    {'what': 'UE 5.7.4 FMallocBinned3 fixed-malloc pointer init (main+0xa3188f8 / main+0xa341568)',
     'now': 'build', 'goal': 'engine', 'purpose': 'UE 5.7.4 ue_malloc compatibility',
     'why': 'ue_malloc.py cuts FMallocBinned3::FMallocBinned3 completely, skipping its tail stores to the fixed-malloc singleton and GFixedMallocLocationPtr; '
            'an engine-wide ue_malloc.py / hle_uemalloc.c enhancement could discover and initialize those two globals automatically across UE 5.7+ builds'},
    {'what': 'PLT stub for nn::fs::GetCacheStorageMax(int*, int64_t*) returning (0, 0, RES_OK)',
     'now': 'build', 'goal': 'host', 'purpose': 'missing HLE_FORCE hook in Swap2-Native 0.2.7-beta hle_fs.c',
     'why': 'Swap2-Native 0.2.7-beta hooks MountCacheStorage/CreateCacheStorage/GetCacheStorageSize but omits _ZN2nn2fs18GetCacheStorageMaxEPiPl, '
            'causing sdk+0x3e68b0 to dereference NULL from nn::am::GetApplicationFunctions(); adding an HLE_FORCE hook in hle_fs.c fixes this host-wide'},
    {'what': 'CPU memcpy of shared packaged 2D mip tails in NVN2RHI CopySharedMips (main+0x141a980)',
     'now': 'build', 'goal': 'host', 'purpose': 'avoid CopyTextureToTexture marking streamed packaged BC textures gpu_owned=1 in Swap2-Native 0.2.7-beta',
     'why': 'vka_exec.c:copy_t2t sets im->gpu_owned=1 and vka_mipcopy.h:61 rejects block-compressed formats (bw!=1), permanently dropping subsequent CPU writes '
            'of fine streamed mips into guest storage; adding BC tiled mip writeback or per-level gpu_owned tracking in vka_tex.c fixes this host-wide'},
    {'what': 'Pure-texture NVN2 memory pool separation (Type 0 flags=0x24 + Type 1 flags=0xa4 + skip GetBufferAddress for pool_type < 2)',
     'now': 'build', 'goal': 'host', 'purpose': 'keep non-buffer texture pools out of unswappable GPU DMA-BUF and enable DM_MEM_FILEBACK_KINDS=texture in Swap2-Native 0.2.7-beta',
     'why': 'UE5 Switch 2 NVN2RHI sets SHADER_CODE (0x40) on Type 2 pools holding textures and unconditionally calls nvnMemoryPoolGetBufferAddress on every pool; '
            'teaching hle_nvn.c/vka_mem.c to defer placement of non-linear/non-buffer texture pools and ignore unused GetBufferAddress calls would fix this host-wide'},
    {'what': 'Skip Title Screen offline communication/MileNet retry popups (main+0x4bcf274 & main+0x4bb34b4)',
     'now': 'build', 'goal': 'build', 'purpose': 'game-specific Milestone Ignition/hotwheels3 offline UX polish',
     'why': 'In offline emulation (nn::nifm::IsNetworkAvailable == 0), UMpProfileInitializationFsmState and UIgnitionOnlineOperationExecutableFSMState '
            'present two blocking dialogs after PRESS ANY BUTTON; .ini overrides cannot suppress either without hitting an infinite '
            'State 5 hang or MileNet NULL dereference, so taking the built-in bShowErrors==false and CANCEL (OnOperationsCancelled + "Error") '
            'paths is a clean 68-byte build-specific cut'},
    {'what': 'Skip repeating 5-page first-boot options wizard (main+0x5337b2c)',
     'now': 'build', 'goal': 'build', 'purpose': 'game-specific Hot Wheels Infinite Rush offline/save UX fix',
     'why': 'UFirstBootGameOptionsFSMState::OnExit (main+0x5337a7c) sets FirstOptionSetup (+0x10d6) in RAM without saving, '
            'leaving the 5-page wizard repeating on relaunch; forcing mov w8, #1 at main+0x5337b2c takes the built-in skip '
            'branch [x19+0x48] without invoking the side-effectful QA [FirstBoot] SkipFirstBoot=true path'},
]
