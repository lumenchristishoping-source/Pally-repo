import os, subprocess
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
user = os.environ['KAGGLE_USERNAME']
os.makedirs('/tmp/out', exist_ok=True)
o = subprocess.run(['kaggle', 'kernels', 'output', user + '/dream', '-p', '/tmp/out'], capture_output=True, text=True)
print('OUT', o.returncode, o.stdout[-200:], o.stderr[-200:])
print(open('/tmp/out/dream.log').read()[:3500])
