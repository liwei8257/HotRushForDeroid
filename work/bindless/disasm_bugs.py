import struct, json, os, sys
from backports import zstd

PACK_RES = r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\results"

# Minimal readable SPIR-V disassembler
OPCODES = {
    0: "OpNop", 1: "OpUndef", 2: "OpSourceContinued", 3: "OpSource", 4: "OpSourceExtension",
    5: "OpName", 6: "OpMemberName", 7: "OpString", 8: "OpLine", 10: "OpExtension",
    11: "OpExtInstImport", 12: "OpExtInst", 14: "OpMemoryModel", 15: "OpEntryPoint",
    16: "OpExecutionMode", 17: "OpCapability", 19: "OpTypeVoid", 20: "OpTypeBool",
    21: "OpTypeInt", 22: "OpTypeFloat", 23: "OpTypeVector", 24: "OpTypeMatrix",
    25: "OpTypeImage", 26: "OpTypeSampler", 27: "OpTypeSampledImage", 28: "OpTypeArray",
    29: "OpTypeRuntimeArray", 30: "OpTypeStruct", 32: "OpTypePointer", 33: "OpTypeFunction",
    41: "OpConstantTrue", 42: "OpConstantFalse", 43: "OpConstant", 44: "OpConstantComposite",
    54: "OpFunction", 55: "OpFunctionParameter", 56: "OpFunctionEnd", 57: "OpFunctionCall",
    59: "OpVariable", 61: "OpLoad", 62: "OpStore", 65: "OpAccessChain",
    71: "OpDecorate", 72: "OpMemberDecorate", 79: "OpVectorExtractDynamic",
    80: "OpVectorInsertDynamic", 81: "OpVectorShuffle", 82: "OpCompositeConstruct",
    83: "OpCompositeExtract", 84: "OpCompositeInsert", 86: "OpTranspose",
    87: "OpImageSampleImplicitLod", 88: "OpImageSampleExplicitLod",
    89: "OpImageSampleDrefImplicitLod", 90: "OpImageSampleDrefExplicitLod",
    95: "OpImageFetch", 96: "OpImageGather", 97: "OpImageDrefGather", 98: "OpImageRead",
    99: "OpImageWrite", 100: "OpImage", 101: "OpImageQueryFormat", 103: "OpImageQuerySizeLod",
    104: "OpImageQuerySize", 105: "OpImageQueryLod", 106: "OpImageQueryLevels",
    109: "OpConvertFToU", 110: "OpConvertFToS", 111: "OpConvertSToF", 112: "OpConvertUToF",
    113: "OpUConvert", 114: "OpSConvert", 115: "OpFConvert", 124: "OpBitcast",
    126: "OpSNegate", 127: "OpFNegate", 128: "OpIAdd", 129: "OpFAdd", 130: "OpISub",
    131: "OpFSub", 132: "OpIMul", 133: "OpFMul", 134: "OpUDiv", 135: "OpSDiv", 136: "OpFDiv",
    137: "OpUMod", 142: "OpVectorTimesScalar", 145: "OpMatrixTimesVector", 148: "OpDot",
    164: "OpAny", 165: "OpAll", 166: "OpIsNan", 167: "OpIsInf", 168: "OpLogicalEqual",
    169: "OpLogicalNotEqual", 170: "OpLogicalOr", 171: "OpLogicalAnd", 172: "OpLogicalNot",
    173: "OpSelect", 174: "OpIEqual", 175: "OpINotEqual", 176: "OpUGreaterThan",
    177: "OpSGreaterThan", 178: "OpUGreaterThanEqual", 179: "OpSGreaterThanEqual",
    180: "OpULessThan", 181: "OpSLessThan", 182: "OpULessThanEqual", 183: "OpSLessThanEqual",
    184: "OpFOrdEqual", 186: "OpFOrdNotEqual", 188: "OpFOrdLessThan", 189: "OpFUnordLessThan",
    190: "OpFOrdGreaterThan", 192: "OpFOrdLessThanEqual", 194: "OpFOrdGreaterThanEqual",
    196: "OpShiftRightLogical", 197: "OpShiftRightArithmetic", 198: "OpShiftLeftLogical",
    199: "OpBitwiseOr", 200: "OpBitwiseXor", 201: "OpBitwiseAnd", 202: "OpNot",
    203: "OpBitFieldInsert", 204: "OpBitFieldSExtract", 205: "OpBitFieldUExtract",
    207: "OpDPdx", 208: "OpDPdy", 209: "OpFwidth",
    245: "OpPhi", 246: "OpLoopMerge", 247: "OpSelectionMerge", 248: "OpLabel",
    249: "OpBranch", 250: "OpBranchConditional", 251: "OpSwitch", 252: "OpKill",
    253: "OpReturn", 254: "OpReturnValue", 255: "OpUnreachable",
    333: "OpGroupNonUniformElect", 334: "OpGroupNonUniformAll", 335: "OpGroupNonUniformAny",
    337: "OpGroupNonUniformBroadcast", 338: "OpGroupNonUniformBroadcastFirst",
    339: "OpGroupNonUniformBallot", 345: "OpGroupNonUniformShuffle",
    4416: "OpTerminateInvocation", 5328: "OpDemoteToHelperInvocation",
}
RESULT_NO_TYPE = {11, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 32, 33, 248}
NO_RESULT = {0, 2, 3, 4, 5, 6, 8, 10, 14, 15, 16, 17, 56, 62, 71, 72, 99, 246, 247, 249, 250, 251, 252, 253, 254, 255, 4416, 5328}
DECORATIONS = {
    0: "RelaxedPrecision", 2: "Block", 3: "BufferBlock", 6: "ArrayStride", 11: "BuiltIn",
    14: "Flat", 24: "NonWritable", 25: "NonReadable", 30: "Location", 31: "Component",
    32: "Index", 33: "Binding", 34: "DescriptorSet", 35: "Offset",
}
BUILTINS = {
    0: "Position", 1: "PointSize", 3: "ClipDistance", 4: "CullDistance", 5: "VertexId",
    6: "InstanceId", 7: "PrimitiveId", 15: "FragCoord", 17: "FrontFacing", 22: "FragDepth",
    42: "VertexIndex", 43: "InstanceIndex", 4424: "BaseVertex", 4425: "BaseInstance",
}
STORAGE = {0: "UniformConstant", 1: "Input", 2: "Uniform", 3: "Output", 4: "Workgroup", 7: "Function", 12: "StorageBuffer"}

def read_str(words):
    b = b"".join(struct.pack("<I", w) for w in words)
    return b.split(b"\x00", 1)[0].decode("utf-8", errors="replace")

def parse_r(key):
    p = os.path.join(PACK_RES, f"{key}.r")
    d = open(p, "rb").read()
    assert d[:8] == b"DMVKRES1"
    jlen = struct.unpack_from("<I", d, 8)[0]
    meta = json.loads(d[12:12+jlen].decode())
    raw = zstd.decompress(d[12+jlen:])
    # Find all SPIR-V binaries inside raw (magic 0x07230203)
    spvs = []
    pos = 0
    while True:
        idx = raw.find(b"\x03\x02\x23\x07", pos)
        if idx < 0:
            break
        # check if preceded by u32 size
        spvs.append(idx)
        pos = idx + 4
    return meta, raw, spvs

def disasm_spv(buf, max_lines=5000):
    words = struct.unpack(f"<{len(buf)//4}I", buf[:len(buf)//4*4])
    assert words[0] == 0x07230203
    names = {}
    types = {}
    consts = {}
    decos = {}
    out = []
    i = 5
    # Pass 1: collect names, types, consts, decorations
    insns = []
    while i < len(words):
        wc = words[i] >> 16
        op = words[i] & 0xFFFF
        if wc == 0 or i + wc > len(words):
            break
        ops = words[i+1:i+wc]
        insns.append((op, ops))
        if op == 5: # OpName
            names[ops[0]] = read_str(ops[1:])
        elif op == 71: # OpDecorate
            decos.setdefault(ops[0], []).append((ops[1], ops[2:]))
        elif op == 21: # OpTypeInt
            types[ops[0]] = f"{'i' if ops[2] else 'u'}{ops[1]}"
        elif op == 22: # OpTypeFloat
            types[ops[0]] = f"f{ops[1]}"
        elif op == 23: # OpTypeVector
            types[ops[0]] = f"v{ops[2]}{types.get(ops[1], f'%{ops[1]}')}"
        elif op == 25: # OpTypeImage
            dims = {0:"1D",1:"2D",2:"3D",3:"Cube",5:"Buffer"}
            types[ops[0]] = f"Img({types.get(ops[1], f'%{ops[1]}')}, dim={dims.get(ops[2], ops[2])}, depth={ops[3]}, arr={ops[4]}, ms={ops[5]}, sampled={ops[6]}, fmt={ops[7]})"
        elif op == 27: # OpTypeSampledImage
            types[ops[0]] = f"SampledImg({types.get(ops[1], f'%{ops[1]}')})"
        elif op == 32: # OpTypePointer
            types[ops[0]] = f"Ptr({STORAGE.get(ops[1], ops[1])}, {types.get(ops[2], f'%{ops[2]}')})"
        elif op == 43: # OpConstant
            ty = types.get(ops[0], "")
            if ty == "f32":
                v = struct.unpack("<f", struct.pack("<I", ops[2]))[0]
                consts[ops[1]] = f"{v:.6g}f"
            elif ty == "i32":
                v = struct.unpack("<i", struct.pack("<I", ops[2]))[0]
                consts[ops[1]] = f"{v}i"
            else:
                consts[ops[1]] = f"{ops[2]}u"
        elif op == 41:
            consts[ops[1]] = "true"
        elif op == 42:
            consts[ops[1]] = "false"
        i += wc

    def fmt_id(x):
        if x in consts:
            return f"%{x}({consts[x]})"
        if x in names:
            return f"%{x}({names[x]})"
        return f"%{x}"

    for op, ops in insns:
        opname = OPCODES.get(op, f"Op{op}")
        if op == 5:
            continue
        elif op == 71:
            dname = DECORATIONS.get(ops[1], f"Dec{ops[1]}")
            dvals = list(ops[2:])
            if ops[1] == 11 and dvals:
                dvals = [BUILTINS.get(dvals[0], dvals[0])]
            out.append(f"  Decorate {fmt_id(ops[0])} {dname} {dvals}")
        elif op == 72:
            continue
        elif op in (19,20,21,22,23,24,25,26,27,28,29,30,32,33,43,44,41,42):
            if op in (25, 27, 32):
                out.append(f"  %{ops[0]} = {types.get(ops[0], opname)}")
            continue
        elif op == 59: # OpVariable
            ty = types.get(ops[0], f"%{ops[0]}")
            sc = STORAGE.get(ops[2], ops[2])
            out.append(f"  {fmt_id(ops[1])} = OpVariable {ty} {sc}")
        elif op == 248:
            out.append(f"Label %{ops[0]}:")
        elif op in NO_RESULT:
            if op in (2,3,4,6,7,8,10,14,15,16,17):
                if op == 15:
                    out.append(f"EntryPoint {read_str(ops[2:])}")
                elif op == 16:
                    out.append(f"ExecMode {ops}")
                continue
            args = ", ".join(fmt_id(a) if op in (62, 99, 249, 250, 254) else str(a) for a in ops)
            out.append(f"    {opname} {args}")
        elif op in RESULT_NO_TYPE:
            out.append(f"  {fmt_id(ops[0])} = {opname} {ops[1:]}")
        else:
            ty = types.get(ops[0], f"%{ops[0]}")
            res = fmt_id(ops[1])
            rest = ops[2:]
            if op == 12: # OpExtInst
                args = f"ext={rest[0]} op={rest[1]} " + ", ".join(fmt_id(a) for a in rest[2:])
            elif op in (81, 83, 84): # shuffle/extract/insert
                args = fmt_id(rest[0]) + " " + str(rest[1:])
            else:
                args = ", ".join(fmt_id(a) for a in rest)
            out.append(f"    {res} : {ty} = {opname} {args}")
        if len(out) >= max_lines:
            out.append("... TRUNCATED ...")
            break
    return "\n".join(out)

KEYS = [
    "016a3350bb52b81a",
    "84fa5f2e55033f3b",
    "de12608ccd728a8f",
    "2cc04610ad5f94ea",
    "4dd87ffbbbd7bc24",
    "60ac2962f0c345b0",
]

for k in KEYS:
    meta, raw, spvs = parse_r(k)
    print(f"KEY {k} ({meta.get('refl',{}).get('source')}): raw={len(raw)} bytes, spv offsets={spvs}")
    # Extract each spv variant
    for idx_i, off in enumerate(spvs):
        # if preceded by u32 len
        sz = struct.unpack_from("<I", raw, off-4)[0] if off >= 4 else len(raw) - off
        if sz == 0 or off + sz > len(raw):
            sz = (spvs[idx_i+1] - 4 - off) if idx_i + 1 < len(spvs) else (len(raw) - off)
        spv_bytes = raw[off:off+sz]
        txt = disasm_spv(spv_bytes, max_lines=6000)
        outp = rf"d:\playground\swap2-hotwheels\work\bindless\spv_{k}_v{idx_i}.txt"
        with open(outp, "w", encoding="utf-8") as f:
            f.write(txt)
        print(f"  variant {idx_i}: {len(spv_bytes)} B -> {outp} ({txt.count(chr(10))+1} lines)")
