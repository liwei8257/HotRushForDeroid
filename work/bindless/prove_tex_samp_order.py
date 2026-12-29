import json, collections

idx = json.load(open(r'd:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\index.json', encoding='utf-8'))['shaders']

# Check EVERY shader with separate tex_ubo + samp_ubo:
# 1. What (reg, sreg) pairs exist?
reg_pairs = collections.Counter()
# 2. Compare offsets of definite-textures (img_ubo, tex_ubo where off==soff, tex_ubo where dim is array/cube/3d/etc.) vs paired (off, soff)
# Specifically: for every shader, collect:
#   - single_tex_offs: offsets used by img_ubo or tex_ubo with off==soff (definitely texture/image, NEVER sampler!)
#   - sep_pairs: list of (reg, off, sreg, soff) where off != soff
single_in_max = 0
single_in_min = 0
single_in_max_examples = []
diff_bank_pairs = []

# Also check degree (how many distinct partners each offset has): samplers are reused across many textures!
min_more_shared = 0
max_more_shared = 0
equal_shared = 0
min_shared_examples = []

for k, sh in idx.items():
    single_tex = set()
    sep_pairs = []
    for b in sh.get('bindings', []):
        kd = b.get('kind')
        if kd == 'img_ubo':
            single_tex.add((b['reg'], b['off']))
        elif kd == 'tex_ubo':
            if b.get('skind') != 'samp_ubo' or (b['reg'] == b['sreg'] and b['off'] == b['soff']):
                single_tex.add((b['reg'], b['off']))
            else:
                reg_pairs[(b['reg'], b['sreg'])] += 1
                if b['reg'] != b['sreg']:
                    diff_bank_pairs.append((k, b['reg'], b['off'], b['sreg'], b['soff']))
                else:
                    sep_pairs.append((b['reg'], b['off'], b['soff']))
    if not sep_pairs:
        continue
    # Check if any single_tex offset is the MAX (larger) offset of a sep_pair vs MIN (smaller) offset
    for reg, o0, o1 in sep_pairs:
        lo, hi = (o0, o1) if o0 < o1 else (o1, o0)
        if (reg, hi) in single_tex:
            single_in_max += 1
            if len(single_in_max_examples) < 10:
                single_in_max_examples.append((k, sh['stage'], sh['source'], reg, lo, hi))
        if (reg, lo) in single_tex:
            single_in_min += 1
    # Check partner degree for conflict shaders (where same offset is in both o0 and o1)
    partners = collections.defaultdict(set)
    for reg, o0, o1 in sep_pairs:
        partners[(reg, o0)].add(o1)
        partners[(reg, o1)].add(o0)
    for reg, o0, o1 in sep_pairs:
        lo, hi = (o0, o1) if o0 < o1 else (o1, o0)
        dlo = len(partners[(reg, lo)])
        dhi = len(partners[(reg, hi)])
        if dhi > dlo:
            max_more_shared += 1
        elif dlo > dhi:
            min_more_shared += 1
            if len(min_shared_examples) < 15:
                min_shared_examples.append((k, sh['stage'], sh['source'], reg, lo, dlo, hi, dhi))
        else:
            equal_shared += 1

print('1. (reg, sreg) pairs:', dict(reg_pairs))
print('   diff_bank_pairs count:', len(diff_bank_pairs), diff_bank_pairs[:5])
print(f'2. Definite-texture (img_ubo / texelFetch) offset matches MIN(off,soff): {single_in_min}')
print(f'   Definite-texture (img_ubo / texelFetch) offset matches MAX(off,soff): {single_in_max}')
if single_in_max_examples:
    print('   single_in_max_examples:', single_in_max_examples)
print(f'3. Sharing degree (reused sampler has more partners):')
print(f'   MAX(off,soff) more shared (hi=sampler): {max_more_shared}')
print(f'   MIN(off,soff) more shared (lo=sampler): {min_more_shared}')
print(f'   Equal degree:                           {equal_shared}')
if min_shared_examples:
    print('   min_shared_examples (lo has more partners than hi):')
    for x in min_shared_examples:
        print('    ', x)
