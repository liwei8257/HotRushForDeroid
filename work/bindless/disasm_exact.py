import struct, json, os
from backports import zstd

PACK_RES = r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\results"

# Exact SPIR-V 1.6 opcodes (verified against Khronos spirv.core.grammar.json)
OPS = {
    0:"OpNop", 1:"OpUndef", 5:"OpName", 11:"OpExtInstImport", 12:"OpExtInst",
    15:"OpEntryPoint", 16:"OpExecutionMode", 17:"OpCapability",
    19:"OpTypeVoid", 20:"OpTypeBool", 21:"OpTypeInt", 22:"OpTypeFloat",
    23:"OpTypeVector", 24:"OpTypeMatrix", 25:"OpTypeImage", 26:"OpTypeSampler",
    27:"OpTypeSampledImage", 28:"OpTypeArray", 29:"OpTypeRuntimeArray",
    30:"OpTypeStruct", 32:"OpTypePointer", 33:"OpTypeFunction",
    41:"OpConstantTrue", 42:"OpConstantFalse", 43:"OpConstant", 44:"OpConstantComposite",
    50:"OpSpecConstant", 54:"OpFunction", 55:"OpFunctionParameter", 56:"OpFunctionEnd",
    57:"OpFunctionCall", 59:"OpVariable", 61:"OpLoad", 62:"OpStore", 65:"OpAccessChain",
    71:"OpDecorate", 72:"OpMemberDecorate", 79:"OpVectorShuffle",
    80:"OpCompositeConstruct", 81:"OpCompositeExtract", 82:"OpCompositeInsert",
    83:"OpCopyObject", 87:"OpImageSampleImplicitLod", 88:"OpImageSampleExplicitLod",
    89:"OpImageSampleDrefImplicitLod", 90:"OpImageSampleDrefExplicitLod",
    95:"OpImageFetch", 96:"OpImageGather", 97:"OpImageDrefGather",
    98:"OpImageRead", 99:"OpImageWrite", 100:"OpImage",
    109:"OpConvertFToU", 110:"OpConvertFToS", 111:"OpConvertSToF", 112:"OpConvertUToF",
    113:"OpUConvert", 114:"OpSConvert", 115:"OpFConvert", 124:"OpBitcast",
    126:"OpSNegate", 127:"OpFNegate", 128:"OpIAdd", 129:"OpFAdd", 130:"OpISub",
    131:"OpFSub", 132:"OpIMul", 133:"OpFMul", 134:"OpUDiv", 135:"OpSDiv", 136:"OpFDiv",
    137:"OpUMod", 142:"OpVectorTimesScalar", 148:"OpDot",
    156:"OpIsNan", 157:"OpIsInf", 164:"OpLogicalEqual", 165:"OpLogicalNotEqual",
    166:"OpLogicalOr", 167:"OpLogicalAnd", 168:"OpLogicalNot", 169:"OpSelect",
    170:"OpIEqual", 171:"OpINotEqual", 172:"OpUGreaterThan", 173:"OpSGreaterThan",
    174:"OpUGreaterThanEqual", 175:"OpSGreaterThanEqual", 176:"OpULessThan",
    177:"OpSLessThan", 178:"OpULessThanEqual", 179:"OpSLessThanEqual",
    180:"OpFOrdEqual", 181:"OpFUnordEqual", 182:"OpFOrdNotEqual", 183:"OpFUnordNotEqual",
    184:"OpFOrdLessThan", 185:"OpFUnordLessThan", 186:"OpFOrdGreaterThan", 187:"OpFUnordGreaterThan",
    188:"OpFOrdLessThanEqual", 189:"OpFUnordLessThanEqual", 190:"OpFOrdGreaterThanEqual",
    191:"OpFUnordGreaterThanEqual",
    194:"OpShiftRightLogical", 195:"OpShiftRightArithmetic", 196:"OpShiftLeftLogical",
    197:"OpBitwiseOr", 198:"OpBitwiseXor", 199:"OpBitwiseAnd", 200:"OpNot",
    201:"OpBitFieldInsert", 202:"OpBitFieldSExtract", 203:"OpBitFieldUExtract",
    204:"OpBitReverse", 205:"OpBitCount",
    245:"OpPhi", 246:"OpLoopMerge", 247:"OpSelectionMerge", 248:"OpLabel",
    249:"OpBranch", 250:"OpBranchConditional", 251:"OpSwitch", 252:"OpKill",
    253:"OpReturn", 254:"OpReturnValue", 255:"OpUnreachable",
    333:"OpGroupNonUniformElect", 334:"OpGroupNonUniformAll", 335:"OpGroupNonUniformAny",
    337:"OpGroupNonUniformBroadcast", 338:"OpGroupNonUniformBroadcastFirst",
    339:"OpGroupNonUniformBallot", 345:"OpGroupNonUniformShuffle",
}
NO_RES = {0,5,15,16,17,56,62,71,72,99,246,247,249,250,251,252,253,254,255}
RES_NO_TY = {11,19,20,21,22,23,24,25,26,27,28,29,30,32,33,248}
GLSL450 = {1:"Round",3:"Trunc",4:"FAbs",8:"Floor",31:"Sqrt",32:"InverseSqrt",37:"FMin",38:"UMin",40:"FMax",43:"FClamp",50:"Fma",79:"NMin",80:"NMax",81:"NClamp"}

def read_str(ws):
    return b"".join(struct.pack("<I", w) for w in ws).split(b"\x00",1)[0].decode("utf-8","replace")

def load_spv(key, var_idx=0):
    d = open(os.path.join(PACK_RES, f"{key}.r"), "rb").read()
    jlen = struct.unpack_from("<I", d, 8)[0]
    raw = zstd.decompress(d[12+jlen:])
    offs = []
    p = 0
    while True:
        i = raw.find(b"\x03\x02\x23\x07", p)
        if i < 0: break
        offs.append(i); p = i + 4
    off = offs[var_idx]
    end = offs[var_idx+1] if var_idx + 1 < len(offs) else len(raw)
    return raw[off:end]

def dump(key, var_idx=0, lo=0, hi=999999):
    buf = load_spv(key, var_idx)
    ws = struct.unpack(f"<{len(buf)//4}I", buf[:len(buf)//4*4])
    names, types, consts, insns = {}, {}, {}, []
    i = 5
    while i < len(ws):
        wc, op = ws[i] >> 16, ws[i] & 0xffff
        if not wc or i+wc > len(ws): break
        ops = ws[i+1:i+wc]
        insns.append((op, ops))
        if op == 5: names[ops[0]] = read_str(ops[1:])
        elif op == 20: types[ops[0]] = "bool"
        elif op == 21: types[ops[0]] = f"{'i' if ops[2] else 'u'}{ops[1]}"
        elif op == 22: types[ops[0]] = f"f{ops[1]}"
        elif op == 23: types[ops[0]] = f"v{ops[2]}{types.get(ops[1],f'%{ops[1]}')}"
        elif op == 25: types[ops[0]] = f"Img({types.get(ops[1],f'%{ops[1]}')},dim={ops[2]})"
        elif op == 27: types[ops[0]] = f"SImg({types.get(ops[1],f'%{ops[1]}')})"
        elif op == 32: types[ops[0]] = f"*{types.get(ops[2],f'%{ops[2]}')}"
        elif op == 43:
            ty = types.get(ops[0], "")
            if ty == "f32": consts[ops[1]] = f"{struct.unpack('<f',struct.pack('<I',ops[2]))[0]:.6g}f"
            elif ty == "i32": consts[ops[1]] = f"{struct.unpack('<i',struct.pack('<I',ops[2]))[0]}"
            else: consts[ops[1]] = f"{ops[2]}u"
        elif op == 41: consts[ops[1]] = "true"
        elif op == 42: consts[ops[1]] = "false"
        i += wc
    def fid(x):
        if x in consts: return consts[x]
        if x in names: return f"%{x}({names[x]})"
        return f"%{x}"
    lines = []
    for op, ops in insns:
        if op in (5,19,20,21,22,23,24,25,26,27,28,29,30,32,33,41,42,43,44,72): continue
        if op == 71:
            if ops[1] in (11,30,33): lines.append(f"  Dec {fid(ops[0])} {ops[1]}={ops[2:]}")
            continue
        if op == 59:
            if ops[2] != 7: lines.append(f"  Var {fid(ops[1])} : {types.get(ops[0],ops[0])} sc={ops[2]}")
            continue
        on = OPS.get(op, f"Op{op}")
        if op == 248: lines.append(f"L{ops[0]}:")
        elif op in NO_RES:
            if op in (15,16,17): continue
            lines.append(f"  {on} " + ", ".join(fid(a) for a in ops))
        elif op in RES_NO_TY: continue
        else:
            ty = types.get(ops[0], f"%{ops[0]}")
            res = fid(ops[1])
            rest = ops[2:]
            if op == 12:
                lines.append(f"  {res}:{ty} = {GLSL450.get(rest[1],f'Ext{rest[1]}')}(" + ", ".join(fid(a) for a in rest[2:]) + ")")
            elif op == 81:
                lines.append(f"  {res}:{ty} = Extract {fid(rest[0])}[{rest[1:]}]")
            elif op == 79:
                lines.append(f"  {res}:{ty} = Shuffle {fid(rest[0])},{fid(rest[1])} {rest[2:]}")
            else:
                lines.append(f"  {res}:{ty} = {on} " + ", ".join(fid(a) for a in rest))
    print(f"=== {key} v{var_idx} ({len(lines)} lines) ===")
    for idx, l in enumerate(lines):
        if lo <= idx < hi:
            print(f"{idx:4d}: {l}")

dump("2cc04610ad5f94ea", 1, 0, 200)
dump("4dd87ffbbbd7bc24", 0, 480, 620)
