import base64, io, json, os, requests
from PIL import Image, ImageDraw
key = os.environ['HMS_API_KEY']
URL = 'https://100milionseek.top/v1/chat/completions'
H = {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'}
# make a small test image: white card, a red circle, and the word CAT in black
im = Image.new('RGB', (96, 96), (255, 255, 255))
d = ImageDraw.Draw(im)
d.ellipse((8, 8, 48, 48), fill=(220, 20, 20))
d.rectangle((56, 20, 88, 76), fill=(0, 0, 0))
d.text((30, 70), 'CAT', fill=(0, 0, 0))
buf = io.BytesIO(); im.save(buf, format='PNG')
b64 = base64.b64encode(buf.getvalue()).decode()
print('image bytes', len(buf.getvalue()))
# 1) plain text
r = requests.post(URL, headers=H, json={'model':'deepseek-v4.1-flash-free','messages':[{'role':'user','content':'Say OK'}],'max_tokens':20}, timeout=120)
print('TEXT status', r.status_code); print(r.text[:400])
# 2) image via OpenAI-style content array
payload = {'model':'deepseek-v4.1-flash-free','max_tokens':80,'messages':[{'role':'user','content':[{'type':'text','text':'What shapes and colours do you see, and what word is written?'},{'type':'image_url','image_url':{'url':'data:image/png;base64,'+b64}}]}]}
r = requests.post(URL, headers=H, json=payload, timeout=120)
print('IMAGE status', r.status_code); print(r.text[:1200])
# 3) image via a flat list of message content (some proxies expect a string field)
try:
    j = r.json(); msg = j.get('choices',[{}])[0].get('message',{}).get('content','')
    print('IMAGE reply:', str(msg)[:400])
except Exception as e:
    print('parse error', e)
