import json, re

pscan = open(r'd:\playground\swap2-hotwheels\work\device\boot7c_pscan.log', encoding='utf-8', errors='replace').read()
idx = json.load(open(r'd:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\index.json', encoding='utf-8'))['shaders']
keys = sorted(set(re.findall(r'\b([0-9a-f]{16})\b', pscan)))
present = [k for k in keys if k in idx]
print(f'Shaders in boot7c_pscan.log: {len(present)}')
swapped_cnt = 0
for k in present:
    sh = idx[k]
    swapped = [(b['reg'], b['off'], b['sreg'], b['soff']) for b in sh.get('bindings', []) if b.get('kind') == 'tex_ubo' and b.get('skind') == 'samp_ubo' and b['reg'] == b['sreg'] and b['off'] > b['soff']]
    if swapped:
        swapped_cnt += 1
    if swapped or k in ('60448baaf1107a8d', '733f2349d87798db', 'd2cb3ad9e2c8c50f', 'f3fcf1ae9cc7c63a', '708c3f617c445c88', '10faf140f52e17c6', 'afb6e68c91fb3ce5', '42d069caae9a7c3b', '643b18c0f87e5d02', '99d9d25c7baef45a', 'fd52f9038918908a'):
        print(f'  {k} ({sh["stage"]} {sh["source"]}): bindings={len(sh["bindings"])} SWAPPED={len(swapped)} {swapped[:5]} notes={sh.get("notes",[])[:2]}')
print(f'Total pscan shaders with SWAPPED tex_ubo/samp_ubo: {swapped_cnt} / {len(present)}')
