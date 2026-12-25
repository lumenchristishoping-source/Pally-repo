import os, json, requests
key=os.environ['KAGGLE_KEY']; user=os.environ['KAGGLE_USERNAME']
H={'Authorization':'Bearer '+key,'Content-Type':'application/json'}
slug=user+'/dream'
code='''# DREAM (initial notebook)
# repo: https://huggingface.co/Hitelcy/DREAM
!pip -q install transformers datasets tokenizers huggingface_hub
from huggingface_hub import snapshot_download
print('ready')
'''
meta={'id':slug,'title':'DREAM','code':code,'language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'machine_shape':'NvidiaTeslaT4High','dataset_sources':[],'competition_sources':[],'kernel_sources':[],'model_sources':[]}
r=requests.post('https://www.kaggle.com/api/v1/kernels/push', headers=H, data={'json': json.dumps(meta)}, timeout=120)
print('push', r.status_code, r.text[:500])
r2=requests.get(f'https://www.kaggle.com/api/v1/kernels/pull?userName={user}&kernelSlug=dream', headers=H, timeout=60)
print('pull', r2.status_code)
if r2.status_code==200:
    m=r2.json().get('metadata',{})
    for k in ('ref','title','enableGpu','enableInternet','machineShape','isPrivate','kernelType'):
        print(k, m.get(k))
else: print(r2.text[:300])
