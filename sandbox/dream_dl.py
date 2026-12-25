import json, os, subprocess
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
user = os.environ['KAGGLE_USERNAME']
c1 = """import os, shutil, json, subprocess, numpy as np
os.makedirs('/kaggle/temp', exist_ok=True)
st = os.statvfs('/kaggle/temp')
print('temp avail GiB', st.f_bavail * st.f_frsize / 1024**3)
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer
import pyarrow.parquet as pq
tok = Tokenizer.from_file(hf_hub_download('Hitelcy/DREAM', 'tokenizer.json', repo_type='model'))
out = '/kaggle/temp/fw10bt_tok'
os.makedirs(out, exist_ok=True)
total = 0
for i in range(14):
    p = hf_hub_download('HuggingFaceFW/fineweb-edu', f'sample/10BT/{i:03d}_00000.parquet', repo_type='dataset', local_dir='/kaggle/temp/raw')
    tbl = pq.read_table(p, columns=['text'])
    arr = np.empty(tbl.num_rows * 800, dtype=np.uint16)
    pos = 0
    texts = tbl.column('text').to_pylist()
    for s in range(0, len(texts), 1000):
        enc = tok.encode_batch(texts[s:s+1000], add_special_tokens=False)
        for e in enc:
            ids = e.ids
            n = len(ids)
            need = pos + n + 1
            if need > arr.size:
                arr = np.resize(arr, max(need, arr.size * 2))
            arr[pos:pos+n] = ids
            arr[pos+n] = 3
            pos = need
    arr = arr[:pos]
    arr.tofile(f'{out}/{i:02d}.bin')
    total += pos
    os.remove(p)
    print('shard', i, 'tokens', pos, 'total', total, flush=True)
json.dump({'title': 'fineweb-edu-10bt-tokenized', 'id': 'nnajilumenchristi/fineweb-edu-10bt-tokenized', 'licenses': [{'name': 'other'}], 'description': 'FineWeb-Edu sample-10BT tokenized with hybrid_tokenizer_v2 (vocab 32000), uint16 .bin shards, EOS=3 between docs. 14 shards, ~10B tokens.'}, open(out + '/dataset-metadata.json', 'w'))
print('TOTAL TOKENS', total)
r = subprocess.run(['kaggle', 'datasets', 'create', '-p', out, '-r', 'zip', '-u'], capture_output=True, text=True)
print('CREATE', r.returncode, r.stdout[-600:], r.stderr[-600:])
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
print('PUSH', r.returncode, r.stdout[-500:], r.stderr[-500:])
