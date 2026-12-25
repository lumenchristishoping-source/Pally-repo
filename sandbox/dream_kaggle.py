import os, json, requests
key=os.environ['KAGGLE_KEY']; user=os.environ['KAGGLE_USERNAME']
H={'Authorization':'Bearer '+key,'Content-Type':'application/json'}
slug=user+'/dream'
code='# DREAM (initial notebook)\n# repo: https://huggingface.co/Hitelcy/DREAM\n!pip -q install transformers datasets tokenizers huggingface_hub\nprint("ready")\n'
meta={'slug':slug,'newTitle':'DREAM','text':code,'language':'python','kernelType':'notebook','isPrivate':True,'enableGpu':True,'enableInternet':True,'machineShape':'NvidiaTeslaT4High','datasetDataSources':[],'competitionDataSources':[],'kernelDataSources':[],'modelDataSources':[]}
r=requests.post('https://www.kaggle.com/api/v1/kernels/push', headers=H, json=meta, timeout=120)
print('push', r.status_code, r.text[:800])
