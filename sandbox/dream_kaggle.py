import os, json, requests
key=os.environ['KAGGLE_KEY']; user=os.environ['KAGGLE_USERNAME']
H={'Authorization':'Bearer '+key,'Content-Type':'application/json'}
slug=user+'/dream'
code='''# DREAM (initial notebook)\n# repo: https://huggingface.co/Hitelcy/DREAM\n!pip -q install transformers datasets tokenizers huggingface_hub\nprint('ready')\n'''
meta={'id':slug,'title':'DREAM','code':code,'language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':True,'enable_internet':True,'machine_shape':'NvidiaTeslaT4High','dataset_sources':[],'competition_sources':[],'kernel_sources':[],'model_sources':[]}
r=requests.post('https://www.kaggle.com/api/v1/kernels/push', headers=H, json=meta, timeout=120)
print('push', r.status_code, r.text[:600])
