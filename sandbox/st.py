import os, subprocess
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
u = os.environ['KAGGLE_USERNAME']
for slug in ['dream-train', 'dream']:
    s = subprocess.run(['kaggle', 'kernels', 'status', u + '/' + slug], capture_output=True, text=True)
    print(slug, '::', s.stdout.strip(), s.stderr.strip()[-200:])
