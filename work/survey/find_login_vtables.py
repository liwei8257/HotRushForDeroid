import pathlib
import re
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def find_vtables_by_rtti(names):
    for nm in names:
        pat = f'{len(nm)}{nm}\x00'.encode('ascii')
        pos = 0
        while True:
            ti_name = data.find(pat, pos)
            if ti_name < 0: break
            # find typeinfo pointing to ti_name at +8
            p_name = struct.pack('<Q', ti_name)
            p2 = 0
            tis = []
            while True:
                j = data.find(p_name, p2)
                if j < 0: break
                tis.append(j - 8)
                p2 = j + 8
            vts = []
            for ti in tis:
                p_ti = struct.pack('<Q', ti)
                p3 = 0
                while True:
                    k = data.find(p_ti, p3)
                    if k < 0: break
                    # vtable starts at k + 8 (offset_to_top at k-8, rtti at k, slot0 at k+8)
                    if k >= 8 and struct.unpack_from('<q', data, k - 8)[0] == 0:
                        vts.append(k + 8)
                    p3 = k + 8
            print(f'RTTI {nm}: name={ti_name:#x} ti={[hex(x) for x in tis]} vtables={[hex(x) for x in vts]}')
            for vt in vts[:2]:
                # print non-trivial slots (especially slots in 0x4500000..0x5600000 = game/ignition code!)
                slots = []
                for s in range(0, 120):
                    fn = struct.unpack_from('<Q', data, vt + s*8)[0]
                    if fn == 0 or fn > 0x7a30000: break
                    if 0x4500000 <= fn < 0x5700000:
                        slots.append((s, hex(fn)))
                print(f'  vtable {vt:#x} game-range slots: {slots[:25]}')
            pos = ti_name + 1

find_vtables_by_rtti([
    'URetryLoginFsmState',
    'UMpCheckLoginFsmState',
    'UCheckMileNetAllowedFsmState',
    'UMileNetLoginFlow',
    'UIgnitionMilenetConnectionCheckOperation',
    'UOnlineSyncMilenetDataOperation',
    'UIgnitionCoreSettings',
])

# Also search RTTI for *Login*FsmState* or *Popup* or *Error*FsmState* or *FirstFlow* or *SwitchNetwork*!
print('\n=== RTTI classes matching Login|Offline|Popup|Network.*Fsm|ConnectionError|FirstFlow ===')
for m in re.finditer(rb'[0-9]{2}U[A-Za-z0-9_]*(Login|Offline|ConnectionError|NetworkError|Milenet|MileNet|FirstFlow|TitleScreen|PressAny)[A-Za-z0-9_]*\x00', data[0x7a30000:0x9e00000]):
    s = m.group().decode('ascii', errors='replace').rstrip('\x00')
    print(f'  {0x7a30000 + m.start():#010x}: {s}')
