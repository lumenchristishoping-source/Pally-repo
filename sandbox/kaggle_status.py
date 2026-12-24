import os, json, requests
key = os.environ['KAGGLE_KEY']
user = os.environ['KAGGLE_USERNAME']
H={'Authorization':'Bearer '+key}
for url in [f'https://www.kaggle.com/api/v1/kernels/list?user={user}&pageSize=50', f'https://www.kaggle.com/api/v1/kernels/list?user={user}']:
    r=requests.get(url, headers=H, timeout=60)
    print('GET', url.split('?')[1][:60], r.status_code)
    if r.status_code==200:
        j=r.json()
        print('count', len(j))
        for k in j:
            print(k.get('ref'), '|', k.get('lastRunTime'), '|', k.get('status') or k.get('lastRunTime'), '|', k.get('slug'))
        # show full keys of first for status field discovery
        if j: print('keys', sorted(j[0].keys())[:40])
        break
    else:
        print(r.text[:300])
