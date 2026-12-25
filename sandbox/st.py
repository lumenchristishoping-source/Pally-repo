import os, subprocess, json
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
u = os.environ['KAGGLE_USERNAME']
s = subprocess.run(['kaggle', 'kernels', 'status', u + '/dream'], capture_output=True, text=True); print(s.stdout)
d = subprocess.run(['kaggle', 'datasets', 'list', '-s', 'fineweb', '--user', u, '--page-size', '20'], capture_output=True, text=True)
print(d.stdout)
os.makedirs('/tmp/o', exist_ok=True)
o = subprocess.run(['kaggle', 'kernels', 'output', u + '/dream', '-p', '/tmp/o'], capture_output=True, text=True)
print('OUT', o.returncode, o.stderr[-120:])
p = '/tmp/o/dream.log'
if os.path.exists(p):
    for ln in open(p).read().splitlines():
        try:
            s2 = json.loads(ln.lstrip(',')).get('data', '')
        except Exception:
            s2 = ln
        if any(k in s2 for k in ['shard', 'TOTAL', 'CREATE', 'avail', 'Error', 'Traceback', 'Successfully']):
            print('>>', s2.strip()[:220])
else:
    print('no log file yet')
