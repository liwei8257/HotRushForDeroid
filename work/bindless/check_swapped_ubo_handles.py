import json, collections

idx = json.load(open(r'd:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\index.json', encoding='utf-8'))['shaders']

swapped_shaders = []
gt_shaders = 0
total_ubo_tex_shaders = 0
total_ubo_tex_binds = 0
gt_binds = 0
same_slot_conflict_shaders = 0

for k, sh in idx.items():
    offs = set()
    soffs = set()
    has_ubo = False
    has_gt = False
    for b in sh.get('bindings', []):
        if b.get('kind') == 'tex_ubo' and b.get('skind') == 'samp_ubo' and b.get('off') != b.get('soff'):
            has_ubo = True
            total_ubo_tex_binds += 1
            t_key = (b.get('reg'), b.get('off'))
            s_key = (b.get('sreg'), b.get('soff'))
            offs.add(t_key)
            soffs.add(s_key)
            if b.get('reg') == b.get('sreg') and b.get('off') > b.get('soff'):
                has_gt = True
                gt_binds += 1
    if has_ubo:
        total_ubo_tex_shaders += 1
    if has_gt:
        gt_shaders += 1
    conflict = offs & soffs
    if conflict:
        same_slot_conflict_shaders += 1
        swapped_shaders.append((k, sh['stage'], sh['source'], sorted(conflict), sh.get('notes', [])[:2]))

print(f'Total shaders with separate tex_ubo+samp_ubo: {total_ubo_tex_shaders} ({total_ubo_tex_binds} bindings)')
print(f'Shaders with off > soff (same UBO):           {gt_shaders} ({gt_binds} bindings)')
print(f'Shaders with PROVEN conflict (same (reg,off) used as BOTH tex and samp!): {same_slot_conflict_shaders}')
print('\nFirst 25 PROVEN conflict shaders:')
for x in swapped_shaders[:25]:
    print(' ', x)

# Also check how many of the 143 shaders logged in boot7 have off > soff or conflict!
import re
log = open(r'd:\playground\swap2-hotwheels\work\device\app_logs\0400DBB02626E000-20261229-104652.log', encoding='utf-8', errors='replace').read()
b7_keys = set(re.findall(r'\b([0-9a-f]{16})\b', log))
b7_conf = [x for x in swapped_shaders if x[0] in b7_keys]
print(f'\nPROVEN conflict shaders logged in boot7: {len(b7_conf)}')
for x in b7_conf:
    print(' ', x)
# Also check boot7 shaders with off > soff
b7_gt = []
for k in sorted(b7_keys):
    sh = idx.get(k)
    if not sh: continue
    pairs = [(b['reg'], b['off'], b['sreg'], b['soff']) for b in sh.get('bindings', []) if b.get('kind') == 'tex_ubo' and b.get('skind') == 'samp_ubo' and b.get('off') != b.get('soff') and b.get('reg') == b.get('sreg') and b.get('off') > b.get('soff')]
    if pairs:
        b7_gt.append((k, sh['stage'], sh['source'], len(pairs), pairs[:4]))
print(f'\nboot7 shaders with off > soff: {len(b7_gt)}')
for x in b7_gt[:30]:
    print(' ', x)
