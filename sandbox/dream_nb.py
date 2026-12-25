import json, os, subprocess, time
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
user = os.environ['KAGGLE_USERNAME']

c1 = """!pip install -q datasets tokenizers huggingface_hub
from huggingface_hub import hf_hub_download
import os, sys, json
base = '/kaggle/working/dream'
os.makedirs(base, exist_ok=True)
for f in ['dream_config.json', 'tokenizer.json', 'model files/model.py', 'model files/config.py', 'model files/data.py', 'model files/optim.py']:
    hf_hub_download('Hitelcy/DREAM', f, repo_type='model', local_dir=base)
    print('got', f)"""
c2 = """import sys, json, torch
base = '/kaggle/working/dream'
sys.path.insert(0, base)
sys.path.insert(0, base + '/model files')
from config import load_config
from model import DREAM
cfg = load_config(base + '/dream_config.json')
m = DREAM(cfg).cuda()
n = sum(p.numel() for p in m.parameters())
print('params', f'{n:,}')
x = torch.randint(0, 32000, (1, 64), device='cuda')
y = m(x)
print('logits', tuple(y.shape))
print('status OK')"""
def cell(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": src.splitlines(keepends=True)}
nb = {"cells": [cell(c1), cell(c2)], "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}

d = '/tmp/dream_nb'
os.makedirs(d, exist_ok=True)
json.dump(nb, open(d + '/dream.ipynb', 'w'))
meta = {"id": user + '/dream', "title": "DREAM", "code_file": "dream.ipynb", "language": "python", "kernel_type": "notebook", "is_private": True, "enable_gpu": True, "enable_internet": True, "machine_shape": "NvidiaTeslaT4High", "dataset_sources": [], "competition_sources": [], "kernel_sources": [], "model_sources": []}
json.dump(meta, open(d + '/kernel-metadata.json', 'w'))
r = subprocess.run(['kaggle', 'kernels', 'push', '-p', d], capture_output=True, text=True)
print('PUSH', r.returncode, r.stdout[-800:], r.stderr[-800:])
time.sleep(45)
s = subprocess.run(['kaggle', 'kernels', 'status', user + '/dream'], capture_output=True, text=True)
print('STATUS', s.stdout, s.stderr[-300:])
