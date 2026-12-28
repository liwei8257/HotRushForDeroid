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
    'e23ebab4466a4e0105140f2196f75e67': [
        (0x1356c, 'e1031faa', '33640294', 'nninitStartup: mov x1, xzr → bl #0xac638 to initialize UE 5.7.4 fixed-malloc globals before OBS_UE_MALLOC'),
        (0xac640, '137d04f9', '007d04f9', 'FMallocBinned3 ctor tail: str x19, [x8, #0x8f8] → str x0, [x8, #0x8f8] (store FMallocBinned3 object main+0x9ecb0f0)'),
        (0xac654, 'ff030791', 'c0035fd6', 'FMallocBinned3 ctor tail: add sp, sp, #0x1c0 → ret (return to nninitStartup+0x13570 with x0 preserved)'),
        (0x7a2b5b0, 'f0200190', '1f0000b9', 'PLT nn::fs::GetCacheStorageMax: str wzr, [x0] (*outMaxIndex = 0; avoids unhooked sdk+0x3e68b0 NULL GetApplicationFunctions)'),
        (0x7a2b5b4, '117240f9', '3f0000f9', 'PLT nn::fs::GetCacheStorageMax: str xzr, [x1] (*outMaxSize = 0; matches Switch2Engine.ini non-indexed cache storage)'),
        (0x7a2b5b8, '10820391', 'e0031f2a', 'PLT nn::fs::GetCacheStorageMax: mov w0, wzr (ResultSuccess)'),
        (0x7a2b5bc, '20021fd6', 'c0035fd6', 'PLT nn::fs::GetCacheStorageMax: ret'),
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
]
