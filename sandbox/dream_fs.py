import json, os, subprocess, time
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
user = os.environ['KAGGLE_USERNAME']

c1 = """!ls -la /kaggle > /kaggle/working/perm_report.txt
!df -h >> /kaggle/working/perm_report.txt
for p in ['/kaggle/input', '/kaggle/working', '/kaggle/temp', '/kaggle/lib']:
    try:
        os.makedirs(p, exist_ok=True)
        with open(p + '/_probe.txt', 'w') as f: f.write('x')
        os.remove(p + '/_probe.txt')
        print(p, 'WRITABLE')
    except Exception as e:
        print(p, 'NOT WRITABLE', type(e).__name__, str(e)[:120])
"""
c2 = """!cat /kaggle/working/perm_report.txt"""
def cell(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": src.splitlines(keepends=True)}
nb = {"cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": c1.splitlines(keepends=True)}, cell(c2)], "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
d = '/tmp/dream_nb'
os.makedirs(d, exist_ok=True)
json.dump(nb, open(d + '/dream.ipynb', 'w'))
meta = {"id": user + '/dream', "title": "DREAM", "code_file": "dream.ipynb", "language": "python", "kernel_type": "notebook", "is_private": True, "enable_gpu": True, "enable_internet": True, "machine_shape": "NvidiaTeslaT4High", "dataset_sources": [], "competition_sources": [], "kernel_sources": [], "model_sources": []}
json.dump(meta, open(d + '/kernel-metadata.json', 'w'))
r = subprocess.run(['kaggle', 'kernels', 'push', '-p', d], capture_output=True, text=True)
print('PUSH', r.returncode, r.stdout[-500:], r.stderr[-500:])
