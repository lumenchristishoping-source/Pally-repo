import os, requests
url='https://drive.google.com/uc?export=download&id=1g-6pW84eA2fqJ6iL39SYWBYtqnm2Po6Y'
r=requests.get(url, timeout=120, allow_redirects=True)
print('status', r.status_code, 'bytes', len(r.content), 'ctype', r.headers.get('content-type'))
print(r.content[:80])
if r.status_code==200 and r.content[:1]==b'{' and len(r.content)>1000000:
    from huggingface_hub import HfApi
    api=HfApi(token=os.environ['HF_TOKEN'])
    api.upload_file(path_or_fileobj=r.content, path_in_repo='tokenizer.json', repo_id='Hitelcy/DREAM', repo_type='model', commit_message='Add tokenizer.json (32k byte-level BPE)')
    print('uploaded tokenizer.json', len(r.content))
else:
    print('not usable')
