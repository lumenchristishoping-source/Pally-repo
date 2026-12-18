#!/usr/bin/env python3
import sys, json
sys.path.insert(0, '/workspaces/Pally-repo/petfinder_weights')
import colab_mcp as cm

SESSION = 'runtimes/pally-blender/sessions/pally'

def xcode(code, timeout=180, tries=4):
    import time
    for i in range(tries):
        r = cm.tool('execute_code', {'session': SESSION, 'code': code}, timeout=timeout)
        if isinstance(r, dict) and r.get('http_error') == 429:
            time.sleep(75); continue
        if isinstance(r, dict) and r.get('http_error'):
            time.sleep(15); continue
        res = r.get('result') or {}
        out = []
        for c in (res.get('content') or []):
            if isinstance(c, dict) and c.get('type') == 'text':
                out.append(c.get('text', ''))
        return '\n'.join(out)
    return 'FAILED'

maxw = int(sys.argv[1])
paths = sys.argv[2:]
code = r'''
import subprocess, base64, io, json
from PIL import Image
paths = %s
maxw = %d
ims = []
for p in paths:
    im = Image.open(p).convert('RGB')
    h = int(im.height * maxw / im.width)
    ims.append(im.resize((maxw, h), Image.LANCZOS))
h = max(i.height for i in ims)
sheet = Image.new('RGB', (maxw * len(ims), h), (10, 10, 12))
x = 0
for im in ims:
    sheet.paste(im, (x, 0)); x += maxw
buf = io.BytesIO(); sheet.save(buf, 'JPEG', quality=72)
b = base64.b64encode(buf.getvalue()).decode()
r = subprocess.run(['curl', '-sS', '-m', '40', '--data-binary', b, 'https://paste.rs'], capture_output=True, text=True)
u = (r.stdout or '').strip()
print('SHEET', sheet.size, 'b64', len(b))
print('PASTEID', u.rsplit('/', 1)[-1])
''' % (json.dumps(paths), maxw)
print(xcode(code))
