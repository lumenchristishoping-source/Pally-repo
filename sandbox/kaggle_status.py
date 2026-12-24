import os, requests
key=os.environ['KAGGLE_KEY']; user=os.environ['KAGGLE_USERNAME']
H={'Authorization':'Bearer '+key}
r=requests.get(f'https://www.kaggle.com/api/v1/kernels/list?user={user}&pageSize=50', headers=H, timeout=60)
print('list', r.status_code)
for k in sorted(r.json(), key=lambda x: x.get('lastRunTime') or '', reverse=True)[:6]:
    ref=k.get('ref'); slug=ref.split('/')[-1]
    st=requests.get(f'https://www.kaggle.com/api/v1/kernels/status?userName={user}&kernelSlug={slug}', headers=H, timeout=60)
    print(slug, '| lastRun', k.get('lastRunTime'), '| status', st.status_code, st.text[:160])
