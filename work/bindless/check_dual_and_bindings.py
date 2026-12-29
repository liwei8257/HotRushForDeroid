import glob, json, os

for p in glob.glob(r'd:\playground\swap2-hotwheels\Swap2-Native\dm\games\*\dual_want.tsv'):
    print(f'=== {p} ===')
    print(open(p).read()[:500])

idx = json.load(open(r'd:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\index.json', encoding='utf-8'))['shaders']
two_out = [(k, sh['source'], sh.get('fout'), len(sh['bindings'])) for k, sh in idx.items() if sh['stage'] == 'ps' and set(sh.get('fout', {}).keys()) == {'0', '1'}]
print(f'\nTotal PS in entire game with fout == {{0, 1}}: {len(two_out)}')
for x in two_out[:20]:
    print(' ', x)

for k in ('084f9881c2db1bc1', 'c7aeed38343db76d', '4088316610fc8b84'):
    sh = idx[k]
    print(f'\n=== {k} ({sh["stage"]} {sh["source"]} {sh.get("pc_paired","")}) ===')
    print('  fout:', sh.get('fout'), 'flags:', sh.get('flags'), 'notes:', sh.get('notes'))
    for b in sh['bindings']:
        if b['kind'] in ('tex_ubo', 'img_ubo', 'tex', 'img', 'tex_pool'):
            print('   ', b)
