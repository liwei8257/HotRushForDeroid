import json, os, struct, subprocess, sys

ROOT = r'd:\playground\swap2-hotwheels'
idx = json.load(open(os.path.join(ROOT, r'work\pack\shaders\lib\v-56169c5a249b\index.json'), encoding='utf-8'))['shaders']

for k in ('84fa5f2e55033f3b', '4dd87ffbbbd7bc24', '60ac2962f0c345b0', 'ed6648ae4724dd03', 'c7aeed38343db76d', '89b3968b29b9d449'):
    sh = idx[k]
    print(f'=== {k} ({sh["stage"]} {sh["source"]} {sh.get("pc_paired","")[-35:]}) ===')
    print(f'  fout={sh.get("fout")} flags={sh.get("flags")} notes={sh.get("notes")} raw={sh.get("raw")}')
    for b in sh['bindings']:
        print(f'    b={b["binding"]:3d} kind={b["kind"]:10s} reg={str(b["reg"]):4s} off={str(b["off"]):4s} skind={str(b["skind"]):10s} sreg={str(b["sreg"]):4s} soff={str(b["soff"]):4s} dim={b["dim"]}')
