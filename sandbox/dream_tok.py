import os, requests, hashlib
url='https://github.com/lumenchristishoping-source/Pally-repo/releases/download/dream-tokenizer-v2/hybrid_tokenizer_v2.json'
r=requests.get(url, timeout=180)
print('status', r.status_code, 'bytes', len(r.content))
print('sha256', hashlib.sha256(r.content).hexdigest())
if r.status_code==200 and len(r.content)==2249375:
    from huggingface_hub import HfApi
    api=HfApi(token=os.environ['HF_TOKEN'])
    api.upload_file(path_or_fileobj=r.content, path_in_repo='tokenizer.json', repo_id='Hitelcy/DREAM', repo_type='model', commit_message='Add tokenizer.json (32k byte-level BPE)')
    print('uploaded tokenizer.json')
else:
    print('not usable')
