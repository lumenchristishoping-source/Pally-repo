import os, sys, json, urllib.parse, urllib.request, urllib.error

MCP = 'https://colaboratory.googleapis.com/mcp'
PROJECT = '711667550673'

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
        r = urllib.request.urlopen(req, timeout=600)
    except urllib.error.HTTPError as e:
        print('HTTP', e.code, e.read().decode()[:800])
        sys.exit(1)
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
        print('TOOL ERROR', json.dumps(res['error'])[:500])
        return ''
    c = (res or {}).get('result', {}).get('content', [])
    return '\n'.join(x.get('text', '') for x in c if isinstance(x, dict))

rpc('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {}, 'clientInfo': {'name': 'pally-colab', 'version': '0.1'}})
rpc('notifications/initialized', None, notify=True)

cmd = open('sandbox/colab_cmd.txt').read().strip()
tools = rpc('tools/list', {})
tl = tools.get('result', {}).get('tools', [])
schemas = {t['name']: t.get('inputSchema') for t in tl}

if cmd == 'specs':
    for n in ['create_runtime', 'create_session', 'execute_code', 'list_runtime_specs']:
        print('SCHEMA', n, json.dumps(schemas.get(n))[:1600])
    print('RUNTIMES', call_tool('list_runtimes', {})[:1500])
    print('SPECS', call_tool('list_runtime_specs', {})[:3000])
elif cmd == 'probe':
    print('TOOLS', [t['name'] for t in tl])
else:
    action, _, rest = cmd.partition(' ')
    if action == 'call':
        name, _, j = rest.partition(' ')
        print(call_tool(name, json.loads(j or '{}')))
