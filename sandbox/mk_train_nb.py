import json, os, subprocess, time
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
u = os.environ['KAGGLE_USERNAME']
c1 = """import os, glob, sys, torch
print('gpus', torch.cuda.device_count(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'none')
print('parquets', sorted(glob.glob('/kaggle/input/fineweb-edu-10bt-raw/*.parquet'))[:3], len(glob.glob('/kaggle/input/fineweb-edu-10bt-raw/*.parquet')))
from huggingface_hub import hf_hub_download
base = '/kaggle/working/dream'
os.makedirs(base, exist_ok=True)
for f in ['dream_config.json', 'tokenizer.json', 'model files/model.py', 'model files/config.py', 'model files/data.py', 'model files/optim.py', 'model files/dream_format.py']:
    hf_hub_download('Hitelcy/DREAM', f, repo_type='model', local_dir=base)
sys.path.insert(0, base)
sys.path.insert(0, base + '/model files')
from config import load_config
from model import DREAM
m = DREAM(load_config(base + '/dream_config.json')).cuda()
print('params', f'{sum(p.numel() for p in m.parameters()):,}')
x = torch.randint(0, 32000, (1, 64), device='cuda')
with torch.no_grad():
    y = m(x, loops=0)
print('logits', tuple(y.shape))
print('status OK')
"""
nb = {"cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": c1.splitlines(keepends=True)}], "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
d = '/tmp/train_nb'
os.makedirs(d, exist_ok=True)
json.dump(nb, open(d + '/dream-train.ipynb', 'w'))
meta = {"id": u + '/dream-train', "title": "DREAM Train", "code_file": "dream-train.ipynb", "language": "python", "kernel_type": "notebook", "is_private": True, "enable_gpu": True, "enable_internet": True, "machine_shape": "NvidiaTeslaT4High", "dataset_sources": [u + '/fineweb-edu-10bt-raw'], "competition_sources": [], "kernel_sources": [], "model_sources": []}
json.dump(meta, open(d + '/kernel-metadata.json', 'w'))
r = subprocess.run(['kaggle', 'kernels', 'push', '-p', d], capture_output=True, text=True)
print('PUSH', r.returncode, r.stdout[-500:], r.stderr[-500:], flush=True)
time.sleep(40)
s = subprocess.run(['kaggle', 'kernels', 'status', u + '/dream-train'], capture_output=True, text=True)
print('STATUS', s.stdout, s.stderr[-200:])
