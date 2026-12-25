import os, subprocess, re
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
u = os.environ['KAGGLE_USERNAME']
s = subprocess.run(['kaggle', 'kernels', 'status', u + '/dream'], capture_output=True, text=True)
print(s.stdout, s.stderr)
os.makedirs('/tmp/o', exist_ok=True)
o = subprocess.run(['kaggle', 'kernels', 'output', u + '/dream', '-p', '/tmp/o'], capture_output=True, text=True)
print('OUT', o.returncode, o.stdout[-120:], o.stderr[-120:])
if os.path.exists('/tmp/o/dream.log'):
    txt = open('/tmp/o/dream.log').read()
    for line in re.findall(r'"data":"(.*?)"', txt):
        if any(k in line for k in ['shard', 'TOTAL', 'CREATE', 'temp', 'Error', 'Traceback', 'token', 'avail']):
            print(line[:200])
