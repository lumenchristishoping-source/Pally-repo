#!/usr/bin/env bash
export KAGGLE_API_TOKEN="$KAGGLE_KEY"
unset KAGGLE_KEY
mkdir -p /tmp/p
kaggle kernels pull nnajilumenchristi/dream -p /tmp/p --metadata || true
ls /tmp/p
python3 - <<'EOF'
import json,glob
for f in glob.glob('/tmp/p/*.ipynb'):
    nb=json.load(open(f))
    for i,c in enumerate(nb.get('cells',[])):
        for o in c.get('outputs',[]):
            t=o.get('text') or (o.get('data',{}).get('text/plain') if isinstance(o.get('data'),dict) else None)
            if t: print('--- cell',i, ''.join(t)[:600])
        if c.get('outputs'): print('OUT', i, c['outputs'][0].get('ename'), c['outputs'][0].get('evalue'))
EOF
