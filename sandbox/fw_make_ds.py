import os, subprocess, sys
part = int(os.environ.get('PART', '1'))
shards = {1: [0,1,2,3], 2: [4,5,6,7], 3: [8,9,10,11], 4: [12,13]}[part]
os.environ['KAGGLE_API_TOKEN'] = os.environ['KAGGLE_KEY']
os.environ.pop('KAGGLE_KEY', None)
user = os.environ['KAGGLE_USERNAME']
from huggingface_hub import hf_hub_download
d = '/tmp/fw_part' + str(part)
os.makedirs(d, exist_ok=True)
for i in shards:
    fn = f'sample/10BT/{i:03d}_00000.parquet'
    p = hf_hub_download('HuggingFaceFW/fineweb-edu', fn, repo_type='dataset', local_dir=d)
    print('got', p, os.path.getsize(p), flush=True)
slug = f'fineweb-edu-10bt-part{part}'
meta = {'title': slug, 'id': user + '/' + slug, 'licenses': [{'name': 'other'}]}
import json
json.dump(meta, open(d + '/dataset-metadata.json', 'w'))
r = subprocess.run(['kaggle', 'datasets', 'create', '-p', d, '-r', 'zip', '-u'], capture_output=True, text=True)
print('CREATE', r.returncode, r.stdout[-800:], r.stderr[-800:])
