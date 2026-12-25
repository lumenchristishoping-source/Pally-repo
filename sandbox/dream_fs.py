import json, os, subprocess, time
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
user = os.environ['KAGGLE_USERNAME']

c1 = """import os
for p in ['/kaggle/input', '/kaggle/working', '/kaggle/temp', '/kaggle/lib']:
    try:
        os.makedirs(p, exist_ok=True)
        with open(p + '/_probe.txt', 'w') as f: f.write('x')
        os.remove(p + '/_probe.txt')
        print(p, 'WRITABLE')
    except Exception as e:
        print(p, 'NOT WRITABLE', type(e).__name__, str(e)[:120])
import subprocess
print(subprocess.run(['ls','-ld','/kaggle/input','/kaggle/working'],capture_output=True,text=True).stdout)
"""
def cell(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": src.splitlines(keepends=True)}
nb = {"cells": [cell(c1)], "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
d = '/tmp/dream_nb'
os.makedirs(d, exist_ok=True)
json.dump(nb, open(d + '/dream.ipynb', 'w'))
meta = {"id": user + '/dream', "title": "DREAM", "code_file": "dream.ipynb", "language": "python", "kernel_type": "notebook", "is_private": True, "enable_gpu": True, "enable_internet": True, "machine_shape": "NvidiaTeslaT4High", "dataset_sources": [], "competition_sources": [], "kernel_sources": [], "model_sources": []}
json.dump(meta, open(d + '/kernel-metadata.json', 'w'))
r = subprocess.run(['kaggle', 'kernels', 'push', '-p', d], capture_output=True, text=True)
print('PUSH', r.returncode, r.stdout[-400:], r.stderr[-400:])
time.sleep(120)
s = subprocess.run(['kaggle', 'kernels', 'status', user + '/dream'], capture_output=True, text=True)
print('STATUS', s.stdout, s.stderr[-200:])
os.makedirs('/tmp/out', exist_ok=True)
o = subprocess.run(['kaggle', 'kernels', 'output', user + '/dream', '-p', '/tmp/out'], capture_output=True, text=True)
print('OUT', o.returncode, o.stdout[-300:], o.stderr[-300:])
for root, dirs, files in os.walk('/tmp/out'):
    for f in files:
        print('FILE', os.path.join(root, f), os.path.getsize(os.path.join(root, f)))
        if f.endswith('.ipynb'):
            nb2 = json.load(open(os.path.join(root, f)))
            for c in nb2.get('cells', []):
                for out in c.get('outputs', []):
                    t = out.get('text') or (out.get('data', {}).get('text/plain') if isinstance(out.get('data'), dict) else None)
                    if t: print('----'); print(''.join(t)[:1200])
