import datetime
import pathlib
import re

dev = pathlib.Path(r'd:\playground\swap2-hotwheels\work\device')
print('=== SCREENSHOT & LOG MTIMES ===')
for name in [
    'boot13_ow_30.png', 'boot13_ow_60.png', 'boot13_ow_90.png',
    'boot13_ow_120.png', 'boot13_ow_pre_pscan.png',
    'boot13.log', 'boot13_ow_pscan.log', 'boot13_full_after_pscan.log',
]:
    p = dev / name
    if p.exists():
        dt = datetime.datetime.fromtimestamp(p.stat().st_mtime)
        print(f'  {name:30s} {dt.strftime("%Y-%m-%d %H:%M:%S")}')

log = (dev / 'boot13_full_after_pscan.log').read_text(encoding='utf-8', errors='replace').splitlines()
print('\n=== FULL TIMELINE (audio #3 seconds vs RVT/superseded/timing/fps) ===')
last_t = 0.0
for i, l in enumerate(log, 1):
    m = re.search(r'audio #3 OutputStream at ([0-9.]+) s', l)
    if m:
        last_t = float(m.group(1))
    if i >= 1360:
        if any(k in l for k in ['bc alias sync:', 'image cache churn:', 'timing up to frame', 'ctl: env DM_VK_PASSSCAN']):
            print(f'L{i:4d} [t={last_t:5.1f}s]: {l[:155]}')
        elif 'image cache pruned:' in l:
            m2 = re.search(r'(\d+) MiB reclaimed.*superseded (\d+) of (\d+)', l)
            if m2 and (int(m2.group(1)) >= 20 or i in (1589, 2413, 2419, 2924, 2926, 3887)):
                print(f'L{i:4d} [t={last_t:5.1f}s]: {l[:155]}')
        elif 'fps:' in l and i in range(2850, 3150):
            print(f'L{i:4d} [t={last_t:5.1f}s]: {l[:155]}')

print('\n=== CHECK LAST AUDIO #3 TIME ===')
for i in range(len(log)-1, 0, -1):
    m = re.search(r'audio #3 OutputStream at ([0-9.]+) s', log[i])
    if m:
        print(f'Last audio #3 at L{i+1}: t={m.group(1)}s')
        break
