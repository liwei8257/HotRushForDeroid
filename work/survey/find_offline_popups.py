import pathlib
import re
import struct

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
print(f'main.patched.bin size: {len(data):#x} ({len(data)} B)')

# Check if raw image or NSO0 header
print('magic:', data[:16])

# Search UTF-8 and UTF-16LE strings for key terms
def search_strings(pat_ascii, label):
    rx_a = re.compile(pat_ascii.encode('ascii'), re.I)
    hits_a = []
    for m in rx_a.finditer(data):
        s = m.start()
        # expand to null-terminated printable ASCII
        a = s
        while a > 0 and 0x20 <= data[a-1] < 0x7f and s - a < 120:
            a -= 1
        b = m.end()
        while b < len(data) and 0x20 <= data[b] < 0x7f and b - s < 200:
            b += 1
        txt = data[a:b].decode('ascii', errors='replace')
        hits_a.append((a, txt))
    # UTF-16LE
    u16 = ''.join(ch + '\x00' for ch in pat_ascii)
    # Use simple literal search for UTF-16LE
    print(f'\n=== ASCII [{label}] ({len(hits_a)} hits) ===')
    seen = set()
    for off, txt in hits_a:
        if txt in seen:
            continue
        seen.add(txt)
        print(f'  {off:#010x}: {txt[:140]}')
        if len(seen) >= 40:
            print(f'  ... ({len(hits_a)} total)')
            break

def search_u16(lit, label):
    needle = lit.encode('utf-16-le')
    pos = 0
    hits = []
    while True:
        idx = data.find(needle, pos)
        if idx < 0:
            break
        a = idx
        while a >= 2 and data[a-1] == 0 and 0x20 <= data[a-2] < 0x7f and idx - a < 160:
            a -= 2
        b = idx + len(needle)
        while b + 2 <= len(data) and data[b+1] == 0 and 0x20 <= data[b] < 0x7f and b - idx < 240:
            b += 2
        txt = data[a:b].decode('utf-16-le', errors='replace')
        hits.append((a, txt))
        pos = idx + len(needle)
    print(f'\n=== UTF-16LE [{label}] ({len(hits)} hits) ===')
    seen = set()
    for off, txt in hits:
        if txt in seen:
            continue
        seen.add(txt)
        print(f'  {off:#010x}: {txt[:140]}')
        if len(seen) >= 35:
            print(f'  ... ({len(hits)} total)')
            break

for term in ['bSwitchNetworkInterfaceEnabled', 'MileNetOnline', 'OfflineMode', 'PlayOffline', 'GoOffline', 'RetryLogin', 'FirstFlow', 'TitleScreen', 'PressAnyButton', 'NetworkRequest', 'ConnectionError', 'CommunicationError', 'OnlineLogin']:
    search_u16(term, term)

for pat in [r'bSwitchNetworkInterfaceEnabled', r'MileNetOnline', r'OnlineSubsystemNintendo', r'IgnitionLogin', r'OfflineMode', r'RetryLogin', r'FirstFlow', r'StartupFlow']:
    search_strings(pat, pat)
