import os, subprocess, json
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
u = os.environ['KAGGLE_USERNAME']
os.makedirs('/tmp/dtr', exist_ok=True)
o = subprocess.run(['kaggle', 'kernels', 'output', u + '/dream-train', '-p', '/tmp/dtr'], capture_output=True, text=True)
print('OUT', o.returncode, o.stdout[-150:], o.stderr[-150:])
for fn in os.listdir('/tmp/dtr'):
    p = os.path.join('/tmp/dtr', fn)
    print('FILE', fn, os.path.getsize(p))
    if fn.endswith('.log'):
        for ln in open(p).read().splitlines():
            try:
                d = json.loads(ln.lstrip(',')).get('data', '')
            except Exception:
                d = ln
            if any(k in d for k in ['params', 'logits', 'status OK', 'gpus', 'parquets', 'Error', 'Traceback']):
                print('>>', d.strip()[:300])
