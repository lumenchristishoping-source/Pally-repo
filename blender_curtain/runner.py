#!/usr/bin/env python3
import sys, os, time, json
sys.path.insert(0, '/workspaces/Pally-repo/petfinder_weights')
import colab_mcp as cm

SESSION = 'runtimes/pally-blender/sessions/pally'

def txt(r):
    if not isinstance(r, dict):
        return str(r)
    if 'http_error' in r:
        return 'HTTP_ERROR %s %s' % (r.get('http_error'), str(r.get('body'))[:800])
    if 'error' in r:
        return 'RPC_ERROR ' + json.dumps(r.get('error'))[:800]
    res = r.get('result', r)
    out = []
    if isinstance(res, dict):
        for c in res.get('content', []) or []:
            if isinstance(c, dict) and c.get('type') == 'text':
                out.append(c.get('text', ''))
        if res.get('isError'):
            out.append('[isError]')
    return '\n'.join(out)

def xcode(code, timeout=420, tries=5):
    last = None
    for i in range(tries):
        try:
            r = cm.tool('execute_code', {'session': SESSION, 'code': code}, timeout=timeout)
        except Exception as e:
            last = 'exc %s' % e
            print('EXC', last)
            time.sleep(25)
            continue
        if isinstance(r, dict) and r.get('http_error') == 429:
            print('429 sleep 75')
            time.sleep(75)
            continue
        if isinstance(r, dict) and r.get('http_error'):
            last = str(r)
            print('HTTPERR', last[:300])
            time.sleep(20)
            continue
        if isinstance(r, dict) and r.get('error'):
            last = str(r)
            print('RPCERR', last[:300])
            time.sleep(15)
            continue
        return txt(r)
    return 'FAILED ' + str(last)

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'script':
        path = sys.argv[2]
        cmode = sys.argv[3] if len(sys.argv) > 3 else 'preview'
        to = int(sys.argv[4]) if len(sys.argv) > 4 else 520
        src = open(path).read()
        code = (
            "import subprocess, os, time\n"
            "open('/content/curtain_script.py','w').write(" + repr(src) + ")\n"
            "env = dict(os.environ); env['CURTAIN_MODE']=" + repr(cmode) + "\n"
            "t0=time.time()\n"
            "r=subprocess.run(['/content/blender-4.2.23-linux-x64/blender','-b','-P','/content/curtain_script.py'],capture_output=True,text=True,timeout=" + str(to) + ",env=env)\n"
            "print('RC', r.returncode, 'SECS', round(time.time()-t0,1))\n"
            "out=(r.stdout or '')+(r.stderr or '')\n"
            "for line in out.splitlines():\n"
            "    if line.startswith(('LOG','Error','Traceback')) or 'Error' in line[:40]: print(line[:400])\n"
            "print('TAIL', out[-1500:])\n"
        )
        print(xcode(code, timeout=to + 80))
    elif mode == 'code':
        print(xcode(sys.argv[2], timeout=int(sys.argv[3]) if len(sys.argv) > 3 else 420))
    elif mode == 'bg':
        # start build.py in background on the runtime with CURTAIN_MODE render
        src = open(sys.argv[2]).read()
        cmode = sys.argv[3] if len(sys.argv) > 3 else 'render'
        code = (
            "import subprocess, os\n"
            "os.makedirs('/content/curtain', exist_ok=True)\n"
            "open('/content/curtain_script.py','w').write(" + repr(src) + ")\n"
            "env = dict(os.environ); env['CURTAIN_MODE']=" + repr(cmode) + "\n"
            "logf = open('/content/curtain/render.log','w')\n"
            "p = subprocess.Popen(['/content/blender-4.2.23-linux-x64/blender','-b','-P','/content/curtain_script.py'], stdout=logf, stderr=subprocess.STDOUT, env=env, start_new_session=True)\n"
            "print('PID', p.pid)\n"
        )
        print(xcode(code, timeout=120))
    elif mode == 'poll':
        code = (
            "import os, subprocess\n"
            "p='/content/curtain/render.log'\n"
            "print('RUNNING', subprocess.run('pgrep -f curtain_script.py', shell=True, capture_output=True, text=True).stdout.strip()!='')\n"
            "if os.path.exists(p):\n"
            "    lines=open(p, errors='replace').read().splitlines()\n"
            "    for l in [x for x in lines if x.startswith('LOG')][-8:]: print(l[:300])\n"
            "    for l in [x for x in lines if 'Error' in x or x.startswith('Traceback')][-5:]: print('ERR', l[:300])\n"
            "    print('TAIL', lines[-1][:200] if lines else '')\n"
            "print('FRAMES', len(os.listdir('/content/curtain/frames')) if os.path.isdir('/content/curtain/frames') else 0, 'PHONE', len(os.listdir('/content/curtain/phone')) if os.path.isdir('/content/curtain/phone') else 0)\n"
        )
        print(xcode(code, timeout=120))
    elif mode == 'upload':
        path = sys.argv[2]
        code = (
            "import subprocess\n"
            "p=" + repr(path) + "\n"
            "r=subprocess.run(['curl','-sS','-m','180','-F','reqtype=fileupload','-F','fileToUpload=@'+p,'https://catbox.moe/user/api.php'],capture_output=True,text=True)\n"
            "u=(r.stdout or '').strip()\n"
            "print('URL catbox', u[:300])\n"
            "if not u.startswith('http'):\n"
            "    r=subprocess.run(['curl','-sS','-m','180','-F','file=@'+p,'-F','expires=24','https://0x0.st'],capture_output=True,text=True)\n"
            "    print('URL 0x0', (r.stdout or '').strip()[:300])\n"
        )
        print(xcode(code, timeout=260))
