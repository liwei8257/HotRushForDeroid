import json, re, zipfile

idx = json.load(open(r'd:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\index.json', encoding='utf-8'))['shaders']
log = open(r'd:\playground\swap2-hotwheels\work\device\app_logs\0400DBB02626E000-20261229-104652.log', encoding='utf-8', errors='replace').read()
keys = sorted(set(re.findall(r'\b([0-9a-f]{16})\b', log)))

print('=== boot7 PS shaders with EXACTLY 2 fout locations (0 and 1 -> dual_want.tsv candidates!) ===')
for k in keys:
    sh = idx.get(k)
    if not sh or sh['stage'] != 'ps':
        continue
    fout = sh.get('fout', {})
    if set(fout.keys()) == {'0', '1'}:
        print(f'  {k} ({sh["source"]}): fout={fout} bindings={len(sh["bindings"])} notes={sh.get("notes",[])[:2]}')

print('\n=== ALL boot7 PS shaders with 2+ fout locations ===')
for k in keys:
    sh = idx.get(k)
    if not sh or sh['stage'] != 'ps':
        continue
    fout = sh.get('fout', {})
    if len(fout) >= 2:
        print(f'  {k} ({sh["source"]}): fout={fout} bindings={len(sh["bindings"])}')

print('\n=== Check 60ac2962f0c345b0 & 4dd87ffbbbd7bc24 & c7aeed38343db76d ===')
for k in ('60ac2962f0c345b0', '4dd87ffbbbd7bc24', 'c7aeed38343db76d', '4088316610fc8b84', '970831d64579c22b', '100f3f4d267a290c'):
    sh = idx.get(k)
    if not sh:
        continue
    print(f'  {k} ({sh["source"]}): fout={sh.get("fout")} flags={sh.get("flags")} bindings={len(sh["bindings"])} notes={sh.get("notes",[])[:2]}')

# Check diagnostic env vars in 0.2.7-beta libnxhost.so
with zipfile.ZipFile(r'd:\playground\swap2-hotwheels\downloads\swap2-native-0.2.7-beta.apk') as z:
    so = z.read('lib/arm64-v8a/libnxhost.so')
for k in ('DM_NVN_DUAL_WANT', 'DM_VK_PASSSCAN', 'DM_VK_NANSCAN', 'DM_VK_DEPTH_FEEDBACK_SPLIT', 'DM_VK_COMP_CTL', 'TU_DEBUG', 'DM_NVN_CAPTURE'):
    print(f'0.2.7-beta has {k}:', (k.encode() + b'\x00') in so)
