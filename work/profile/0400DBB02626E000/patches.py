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
]
