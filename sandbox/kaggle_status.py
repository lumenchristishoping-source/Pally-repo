import os, json, requests
key = os.environ['KAGGLE_KEY']; user = os.environ['KAGGLE_USERNAME']
H={'Authorization':'Bearer '+key}
slugs=['deepseek-v4-gpu-session','blender','petfinder-pass2-official-data','notebooke096c964f9']
for s in slugs:
    for base in ['https://www.kaggle.com/api/v1/kernels/status']:
        u=f'{base}?userName={user}&kernelSlug={s}'
        r=requests.get(u, headers=H, timeout=60)
        print(s, r.status_code, r.text[:200])
    u=f'https://www.kaggle.com/api/v1/kernels/pull?userName={user}&kernelSlug={s}'
    r=requests.get(u, headers=H, timeout=60)
    if r.status_code==200:
        j=r.json()
        print('  pull keys', [k for k in j.keys() if 'status' in k.lower() or 'run' in k.lower() or 'meta' in k.lower()])
        meta=j.get('metadata',{})
        print('  meta status', meta.get('status'), 'lastRun', meta.get('lastRunTime'), 'totalRun', meta.get('totalRunningTime'))
    else:
        print('  pull', r.status_code, r.text[:150])
