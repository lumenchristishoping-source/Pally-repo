import os, sys, json, time, urllib.parse, urllib.request, urllib.error

MCP = 'https://colaboratory.googleapis.com/mcp'
PROJECT = '711667550673'

SECRET_KEYS = ('KAGGLE_USERNAME', 'KAGGLE_KEY', 'HF_TOKEN', 'GITHUB_TOKEN', 'CODESPACES_TOKEN')
SECRETS = {k: os.environ[k] for k in SECRET_KEYS if os.environ.get(k)}


import re

def redact(s):
    for k, v in SECRETS.items():
        if v and len(v) >= 4:
            s = s.replace(v, '***')
    s = re.sub(r'eyJ[A-Za-z0-9_.-]{8,}[.][A-Za-z0-9_.-]{8,}[.][A-Za-z0-9_.-]{8,}', '[jwt]', s)
    return s


def access_token():
    tok = json.loads(os.environ['COLAB_TOKEN'])
    cl = json.loads(os.environ['GOOGLE_OAUTH_JSON'])
    c = cl.get('installed') or cl.get('web') or cl
    body = urllib.parse.urlencode({'client_id': c['client_id'], 'client_secret': c['client_secret'], 'refresh_token': tok['refresh_token'], 'grant_type': 'refresh_token'}).encode()
    r = urllib.request.Request('https://oauth2.googleapis.com/token', data=body)
    return json.loads(urllib.request.urlopen(r, timeout=30).read().decode())['access_token']

TOKEN = access_token()
STATE = {'sid': None, 'n': 0}

def rpc(method, params=None, notify=False):
    STATE['n'] += 1
    body = {'jsonrpc': '2.0', 'method': method}
    if not notify:
        body['id'] = STATE['n']
    if params is not None:
        body['params'] = params
    h = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', 'Authorization': 'Bearer ' + TOKEN, 'x-goog-user-project': PROJECT}
    if STATE['sid']:
        h['Mcp-Session-Id'] = STATE['sid']
    req = urllib.request.Request(MCP, data=json.dumps(body).encode(), headers=h)
    try:
        r = urllib.request.urlopen(req, timeout=900)
    except urllib.error.HTTPError as e:
        return {'http_error': e.code, 'body': e.read().decode()[:800]}
    sid = r.headers.get('Mcp-Session-Id')
    if sid:
        STATE['sid'] = sid
    raw = r.read().decode()
    if not raw.strip():
        return None
    lines = [l[5:].strip() for l in raw.splitlines() if l.startswith('data:')]
    return json.loads(lines[-1]) if lines else json.loads(raw)

def call_tool(name, args):
    res = rpc('tools/call', {'name': name, 'arguments': args})
    if res and 'error' in res:
        return 'TOOL ERROR ' + json.dumps(res['error'])[:800]
    c = (res or {}).get('result', {}).get('content', [])
    return '\n'.join(x.get('text', '') for x in c if isinstance(x, dict))

rpc('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {}, 'clientInfo': {'name': 'pally-colab', 'version': '0.1'}})
rpc('notifications/initialized', None, notify=True)


def sync_repo():
    import base64, urllib.request, urllib.error
    from huggingface_hub import HfApi, hf_hub_download
    hf = os.environ['HF_TOKEN']
    api = HfApi(token=hf)
    src = 'Hitelcy/petfinder-furgood'
    files = [f for f in api.list_repo_files(repo_id=src, repo_type='model') if f.startswith('pass3/')]
    keep = [f for f in sorted(files) if f.split('/')[-1].endswith(('.py', '.json', '.txt', '.md')) and f.split('/')[-1] != 'pass3_log.txt']
    gh = os.environ['GITHUB_TOKEN']
    base = 'https://api.github.com/repos/lumenchristishoping-source/Pally-repo'
    H = {'Authorization': 'Bearer ' + gh, 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'pally-sync'}

    def ghreq(method, url, data=None):
        req = urllib.request.Request(url, data=(json.dumps(data).encode() if data is not None else None), headers=H, method=method)
        r = urllib.request.urlopen(req, timeout=300)
        raw = r.read().decode()
        return json.loads(raw) if raw.strip() else {}

    last = ''
    for attempt in range(4):
        ref = ghreq('GET', base + '/git/ref/heads/main')
        base_commit = ref['object']['sha']
        base_tree = ghreq('GET', base + '/git/commits/' + base_commit)['tree']['sha']
        entries = []
        total = 0
        for f in keep:
            p = hf_hub_download(repo_id=src, filename=f, repo_type='model', token=hf, cache_dir='/tmp/hfsync')
            raw = open(p, 'rb').read()
            total += len(raw)
            blob = ghreq('POST', base + '/git/blobs', {'content': base64.b64encode(raw).decode(), 'encoding': 'base64'})
            entries.append({'path': 'petfinder/' + f, 'mode': '100644', 'type': 'blob', 'sha': blob['sha']})
        entries.append({'path': 'petfinder/pass3/pass3_official.py.gz.b64', 'mode': '100644', 'type': 'blob', 'sha': None})
        tree = ghreq('POST', base + '/git/trees', {'base_tree': base_tree, 'tree': entries})
        commit = ghreq('POST', base + '/git/commits', {'message': 'petfinder pass3: scripts, metrics and boosters (%d files)' % len(keep), 'tree': tree['sha'], 'parents': [base_commit]})
        try:
            ghreq('PATCH', base + '/git/refs/heads/main', {'sha': commit['sha']})
        except urllib.error.HTTPError as e:
            last = repr(e)[:200]
            continue
        return json.dumps({'files': len(keep), 'bytes': total, 'commit': commit['sha'], 'paths': [e['path'] for e in entries]})
    return 'sync failed ' + str(last)


cmd = open('sandbox/colab_cmd.txt').read().strip()
for k, v in SECRETS.items():
    cmd = cmd.replace('__%s__' % k, v)
action, _, rest = cmd.partition(' ')
out = 'unknown ' + redact(cmd)[:200]
if action == 'call':
    name, _, j = rest.partition(' ')
    try:
        args = json.loads(j or '{}')
    except Exception as e:
        args = None
        out = 'BAD JSON ARGS ' + str(e)[:200]
    if args is not None:
        out = call_tool(name, args)
elif action == 'tools':
    res = rpc('tools/list', {})
    tools = (res or {}).get('result', {}).get('tools', [])
    rows = []
    for t in tools:
        rows.append({'name': t.get('name'), 'desc': (t.get('description') or '')[:300], 'input': json.dumps(t.get('inputSchema', {}))[:700]})
    out = json.dumps({'count': len(rows), 'tools': rows})
elif action == 'sync':
    out = sync_repo()
elif action == 'info':
    res = rpc('tools/list', {})
    tools = (res or {}).get('result', {}).get('tools', [])
    for t in tools:
        if t.get('name') == rest.strip():
            out = json.dumps({'name': t.get('name'), 'desc': t.get('description'), 'input': t.get('inputSchema')})
            break

out = redact(str(out))
if len(out) > 24000:
    out = out[:16000] + '\n...[%d chars skipped]...\n' % (len(out) - 24000) + out[-8000:]
out = str(out)
for i in range(0, len(out), 700):
    print('R%04d|%s' % (i // 700, out[i:i+700].replace('\n', '\\n')))
print('REND|%d' % len(out))
header = '[%s] %s %s\n' % (time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), action, (rest.split(' ', 1)[0] if action == 'call' else ''))
text = header + out
open('sandbox/last_result.txt', 'w').write(text)
# results go to the private HF repo, never committed to this public repo
try:
    from huggingface_hub import HfApi
    HfApi(token=os.environ['HF_TOKEN']).upload_file(
        path_or_fileobj='sandbox/last_result.txt', path_in_repo='sandbox/last_result.txt',
        repo_id='Hitelcy/petfinder-furgood', repo_type='model', commit_message='colab sandbox result')
except Exception as e:
    print('publish failed', repr(e)[:200])
