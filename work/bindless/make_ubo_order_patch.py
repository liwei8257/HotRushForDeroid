import difflib, os, shutil, subprocess

HEAD_BE = r'd:\playground\swap2-hotwheels\Swap2-Native\dm\third_party\ryujinx\src\Ryujinx.Graphics.Shader\Translation\Optimizations\BindlessElimination.cs'
PATCH_P = r'd:\playground\swap2-hotwheels\tools\patches\ryujinx-ubo-tex-samp-order.patch'
REL = 'dm/third_party/ryujinx/src/Ryujinx.Graphics.Shader/Translation/Optimizations/BindlessElimination.cs'

orig = open(HEAD_BE, encoding='utf-8').read().replace('\r\n', '\n')
patched = orig

# Hunk 1: TryTableHandle — canonicalize same-bank game UBO (c[3..16]) texture|sampler order (tex_off < samp_off)
old1 = """                            (Operand t, Operand sm) = IsSamplerWord(texture) && !IsSamplerWord(sampler) ? (sampler, texture) : (texture, sampler);   // either order, as TryConvertBindless"""
new1 = """                            bool swapUbo = texture.Type == OperandType.ConstantBuffer && sampler.Type == OperandType.ConstantBuffer &&
                                texture.GetCbufSlot() >= NvnFirstUniformSlot && texture.GetCbufSlot() == sampler.GetCbufSlot() &&
                                texture.GetCbufOffset() > sampler.GetCbufOffset();
                            (Operand t, Operand sm) = (IsSamplerWord(texture) && !IsSamplerWord(sampler)) || swapUbo ? (sampler, texture) : (texture, sampler);   // either order, as TryConvertBindless"""
assert old1 in patched, 'Hunk 1 not found'
patched = patched.replace(old1, new1, 1)

# Hunk 2: TryConvertBindless — track isMasked and canonicalize unmasked same-bank game UBO (c[3..16]) order
old2 = """                TextureHandleType handleType = TextureHandleType.SeparateSamplerHandle;"""
new2 = """                TextureHandleType handleType = TextureHandleType.SeparateSamplerHandle;
                bool isMasked = false;"""
assert old2 in patched, 'Hunk 2 not found'
patched = patched.replace(old2, new2, 1)

old3 = """                        if (src0 == null || src1 == null)
                        {
                            return false;
                        }
                    }"""
new3 = """                        if (src0 == null || src1 == null)
                        {
                            return false;
                        }

                        isMasked = true;
                    }"""
assert old3 in patched, 'Hunk 3 not found'
patched = patched.replace(old3, new3, 1)

old4 = """                else if (src1.Type == OperandType.ConstantBuffer)
                {
                    SetHandle(
                        resourceManager,
                        gpuAccessor,
                        texOp,
                        TextureHandle.PackOffsets(src0.GetCbufOffset(), src1.GetCbufOffset(), handleType),"""
new4 = """                else if (src1.Type == OperandType.ConstantBuffer)
                {
                    // Ampere LOP3.LUT takes only one cbuf immediate, so when the compiler hoists a shared sampler
                    // into a GPR (src0) and ORs it with a texture cbuf operand (src1), src0 and src1 arrive swapped.
                    // In UE5 Switch 2 game UBOs (c[3..16]), texture handles always precede sampler handles (off < soff).
                    if (!isMasked &&
                        handleType == TextureHandleType.SeparateSamplerHandle &&
                        src0.GetCbufSlot() >= NvnFirstUniformSlot &&
                        src0.GetCbufSlot() == src1.GetCbufSlot() &&
                        src0.GetCbufOffset() > src1.GetCbufOffset())
                    {
                        (src0, src1) = (src1, src0);
                    }

                    SetHandle(
                        resourceManager,
                        gpuAccessor,
                        texOp,
                        TextureHandle.PackOffsets(src0.GetCbufOffset(), src1.GetCbufOffset(), handleType),"""
assert old4 in patched, 'Hunk 4 not found'
patched = patched.replace(old4, new4, 1)

diff = list(difflib.unified_diff(
    orig.splitlines(keepends=True),
    patched.splitlines(keepends=True),
    fromfile='a/' + REL,
    tofile='b/' + REL,
    n=3,
))
with open(PATCH_P, 'w', encoding='utf-8', newline='\n') as f:
    f.writelines(diff)
print(f'Wrote {PATCH_P} ({os.path.getsize(PATCH_P)} bytes, {len(diff)} lines)')

# Dry-run verify git apply --check and git apply on temp copy
base = r'd:\playground\swap2-hotwheels\work\bindless\patch_ubo_test'
if os.path.exists(base): shutil.rmtree(base)
dst = os.path.join(base, REL.replace('/', '\\'))
os.makedirs(os.path.dirname(dst))
shutil.copyfile(HEAD_BE, dst)
r1 = subprocess.run(['git', 'apply', '--check', PATCH_P], cwd=base, capture_output=True, text=True)
r2 = subprocess.run(['git', 'apply', PATCH_P], cwd=base, capture_output=True, text=True)
print('git apply --check rc:', r1.returncode, r1.stderr)
print('git apply rc:', r2.returncode, r2.stderr)
got = open(dst, encoding='utf-8').read().replace('\r\n', '\n')
print('Applied file matches expected:', got == patched)
shutil.rmtree(base)
