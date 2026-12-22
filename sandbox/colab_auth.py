import os, sys, json, base64, urllib.parse, urllib.request

PUBKEY = '6HSFqDbi5oQRA/3Tci2MsI39v6/ECgbCZD8mTggiokk='
REDIR = 'http://localhost'
SCOPE = ' '.join([
    'https://www.googleapis.com/auth/colaboratory',
    'https://www.googleapis.com/auth/youtube',
    'https://www.googleapis.com/auth/youtube.upload',
    'https://www.googleapis.com/auth/youtube.readonly',
    'https://www.googleapis.com/auth/youtube.force-ssl',
    'https://www.googleapis.com/auth/youtubepartner',
    'https://www.googleapis.com/auth/youtubepartner-channel-audit',
    'https://www.googleapis.com/auth/yt-analytics.readonly',
    'https://www.googleapis.com/auth/yt-analytics-monetary.readonly',
    'https://www.googleapis.com/auth/youtube.channel-memberships.creator',
    'https://www.googleapis.com/auth/youtube.third-party-link.creator',
    'openid email',
])

d = json.loads(os.environ['GOOGLE_OAUTH_JSON'])
c = d.get('installed') or d.get('web') or d
cid = c['client_id']
sec = c.get('client_secret', '')

def exchange(code):
    body = urllib.parse.urlencode({'code': code, 'client_id': cid, 'client_secret': sec, 'redirect_uri': REDIR, 'grant_type': 'authorization_code'}).encode()
    req = urllib.request.Request('https://oauth2.googleapis.com/token', data=body)
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
    except urllib.error.HTTPError as e:
        print('TOKEN ERROR', e.code, e.read().decode()[:500])
        sys.exit(1)
    print('keys:', sorted(r.keys()))
    print('has_refresh:', 'refresh_token' in r, 'expires_in:', r.get('expires_in'), 'scope:', r.get('scope'))
    if 'refresh_token' not in r:
        print('NO REFRESH TOKEN')
        sys.exit(1)
    from nacl.public import SealedBox, PublicKey
    sealed = SealedBox(PublicKey(base64.b64decode(PUBKEY))).encrypt(json.dumps(r).encode())
    with open('sandbox/colab-token.enc', 'w') as f:
        f.write(base64.b64encode(sealed).decode())
    print('SEALED OK')

codefile = 'sandbox/colab_code.txt'
code = open(codefile).read().strip() if os.path.exists(codefile) else ''
if code:
    exchange(code)
else:
    q = urllib.parse.urlencode({'access_type': 'offline', 'prompt': 'consent', 'response_type': 'code', 'client_id': cid, 'redirect_uri': REDIR, 'scope': SCOPE})
    print('AUTH_URL', 'https://accounts.google.com/o/oauth2/v2/auth?' + q)
    print('client_type:', 'web' if 'web' in d else ('installed' if 'installed' in d else 'other'))
    print('redirect_uris:', c.get('redirect_uris'))
