import os, subprocess, json
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
u = os.environ['KAGGLE_USERNAME']
s = subprocess.run(['kaggle', 'kernels', 'status', u + '/dream'], capture_output=True, text=True); print(s.stdout)
d = subprocess.run(['kaggle', 'datasets', 'list', '-s', 'fineweb', '--user', u, '--page-size', '20'], capture_output=True, text=True)
print(d.stdout, d.stderr[-200:])
os.makedirs('/tmp/o', exist_ok=True)
o = subprocess.run(['kaggle', 'kernels', 'output', u + '/dream', '-p', '/tmp/o'], capture_output=True, text=True)
print('OUT', o.returncode, o.stderr[-150:])
txt = open('/tmp/o/dream.log').read()
for ln in txt.splitlines():
    try:
        j = json.loads(ln.lstrip(','))
        s2 = j.get('data', '')
    except Exception:
        s2 = ln
    if any(k in s2 for k in ['shard', 'TOTAL', 'CREATE', 'avail', 'temp', 'Successfully', 'dataset', 'Error', 'Traceback', 'upload', 'warning', 'Warning']):
        print('>>', s2.strip()[:250])
