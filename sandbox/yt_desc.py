import os, json, urllib.parse, urllib.request, urllib.error

DESC = "Zuri explains things. your honest friend on health, money and everyday life, minus the fluff. New videos regularly. AI-powered."
CID = 'UC_mMPmcVnMs6G5dGyybZ65g'

tok = json.loads(os.environ['COLAB_TOKEN'])
g = json.loads(os.environ['GOOGLE_OAUTH_JSON'])
cl = g.get('installed') or g.get('web') or g
body = urllib.parse.urlencode({'client_id': cl['client_id'], 'client_secret': cl['client_secret'], 'refresh_token': tok['refresh_token'], 'grant_type': 'refresh_token'}).encode()
tr = json.loads(urllib.request.urlopen(urllib.request.Request('https://oauth2.googleapis.com/token', data=body), timeout=30).read().decode())
access = tr['access_token']

payload = json.dumps({'id': CID, 'brandingSettings': {'channel': {'description': DESC}}}).encode()
req = urllib.request.Request('https://www.googleapis.com/youtube/v3/channels?part=brandingSettings', data=payload, method='PUT', headers={'Authorization': 'Bearer ' + access, 'Content-Type': 'application/json'})
try:
    r = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
    out = {'ok': True, 'description': (r.get('brandingSettings', {}).get('channel', {}) or {}).get('description')}
except urllib.error.HTTPError as e:
    out = {'ok': False, 'code': e.code, 'body': e.read().decode()[:800]}
json.dump(out, open('sandbox/yt_desc_result.txt', 'w'), indent=1)
print(json.dumps(out)[:300])
