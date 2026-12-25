import json, os, subprocess
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
user = os.environ['KAGGLE_USERNAME']
c1 = """import os, shutil
os.makedirs('/kaggle/temp', exist_ok=True)
st = os.statvfs('/kaggle/temp')
print('temp exists; avail GiB', st.f_bavail * st.f_frsize / 1024**3)
import subprocess
print(subprocess.run(['bash','-lc','df -h /kaggle/temp /kaggle/working; ls -ld /kaggle/temp'], capture_output=True, text=True).stdout)
"""
c2 = """import os, shutil, json, subprocess
need = 29 * 1024**3
st = os.statvfs('/kaggle/temp')
if st.f_bavail * st.f_frsize < need:
    print('NOT ENOUGH SPACE', st.f_bavail * st.f_frsize / 1024**3)
else:
    from huggingface_hub import hf_hub_download
    d = '/kaggle/temp/fw10bt'
    os.makedirs(d, exist_ok=True)
    for i in range(14):
        p = hf_hub_download('HuggingFaceFW/fineweb-edu', f'sample/10BT/{i:03d}_00000.parquet', repo_type='dataset', local_dir=d)
        print('got', i, os.path.getsize(p), flush=True)
    json.dump({'title': 'fineweb-edu-10bt', 'id': 'nnajilumenchristi/fineweb-edu-10bt', 'licenses': [{'name': 'other'}]}, open(d + '/dataset-metadata.json', 'w'))
    r = subprocess.run(['kaggle', 'datasets', 'create', '-p', d, '-r', 'zip', '-u'], capture_output=True, text=True)
    print('CREATE', r.returncode, r.stdout[-600:], r.stderr[-600:])
"""
def cell(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": src.splitlines(keepends=True)}
nb = {"cells": [cell(c1), cell(c2)], "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
d = '/tmp/dream_nb'
os.makedirs(d, exist_ok=True)
json.dump(nb, open(d + '/dream.ipynb', 'w'))
meta = {"id": user + '/dream', "title": "DREAM", "code_file": "dream.ipynb", "language": "python", "kernel_type": "notebook", "is_private": True, "enable_gpu": True, "enable_internet": True, "machine_shape": "NvidiaTeslaT4High", "dataset_sources": [], "competition_sources": [], "kernel_sources": [], "model_sources": []}
json.dump(meta, open(d + '/kernel-metadata.json', 'w'))
r = subprocess.run(['kaggle', 'kernels', 'push', '-p', d], capture_output=True, text=True)
print('PUSH', r.returncode, r.stdout[-500:], r.stderr[-500:])
