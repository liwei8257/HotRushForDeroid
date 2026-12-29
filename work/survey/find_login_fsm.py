import pathlib
import re
import struct

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()

# 1. Dump all UTF-16LE *FsmState strings and nearby Login/Online/Popup/Error strings
def find_u16_regex(substr_list):
    for sub in substr_list:
        needle = sub.encode('utf-16-le')
        pos = 0
        out = []
        while True:
            idx = data.find(needle, pos)
            if idx < 0: break
            a = idx
            while a >= 2 and data[a-1] == 0 and 0x20 <= data[a-2] < 0x7f and idx - a < 140:
                a -= 2
            b = idx + len(needle)
            while b + 2 <= len(data) and data[b+1] == 0 and 0x20 <= data[b] < 0x7f and b - idx < 180:
                b += 2
            s = data[a:b].decode('utf-16-le', errors='replace')
            out.append((a, s))
            pos = idx + len(needle)
        print(f'\n=== U16 *{sub}* ({len(out)}) ===')
        seen = set()
        for off, s in out:
            if s in seen: continue
            seen.add(s)
            print(f'  {off:#010x}: {s[:130]}')
            if len(seen) >= 80:
                print('  ... truncated')
                break

find_u16_regex(['FsmState', 'Milenet', 'MileNet', 'Login', 'SwitchNetwork'])

# 2. Check ASCII strings around bSwitchNetworkInterfaceEnabled (0x08276007)
print('\n=== ASCII strings near 0x08276007 (UIgnitionCoreSettings props) ===')
chunk = data[0x08275c00:0x08276600]
for m in re.finditer(rb'[\x20-\x7e]{4,}', chunk):
    print(f'  {0x08275c00 + m.start():#010x}: {m.group().decode()}')

# 3. Check nn::nifm / nn::err / nn::account symbols in dynstr
print('\n=== Dynamic symbols matching nifm|ShowError|ShowApplicationError|NetworkRequest ===')
for m in re.finditer(rb'_ZN2nn(4nifm|3err|7account)[^\x00]{1,120}', data[:0x9e00000]):
    s = m.group().decode('ascii', errors='replace')
    if any(k in s for k in ['nifm', 'Error', 'Request', 'Network', 'IsNetwork', 'Submit', 'Cancel', 'Handle']):
        print(f'  {m.start():#010x}: {s}')
