"""PetFinder pass 3 on the official Kaggle data (pawpularity + adoption) on a Colab T4.

Usage: python3 pass3_official.py [setup|paw|adopt|text|ftpaw|ftadopt|upload|all]
Env:   KAGGLE_USERNAME, KAGGLE_KEY, HF_TOKEN
Out:   /content/pass3/out/{metrics_*.json, boosters/*.txt, weights/*.pt, oof/*.npy}
       uploaded to HF repo Hitelcy/petfinder-furgood under pass3/
"""
import os, sys, json, time, glob, shutil, subprocess, traceback
import numpy as np
import pandas as pd

ROOT = '/content/pass3'
DATA = f'{ROOT}/data'
PAW = f'{DATA}/paw'
ADOPT = f'{DATA}/adopt'
OUT = f'{ROOT}/out'
LOG = f'{ROOT}/log.txt'
for d in (OUT, f'{OUT}/boosters', f'{OUT}/weights', f'{OUT}/oof', f'{OUT}/metrics'):
    os.makedirs(d, exist_ok=True)

T0 = time.time()


def log(*a):
    line = '[%8.1fs] %s' % (time.time() - T0, ' '.join(str(x) for x in a))
    print(line, flush=True)
    with open(LOG, 'a') as f:
        f.write(line + '\n')


def save_json(name, obj):
    p = f'{OUT}/metrics/{name}'
    json.dump(obj, open(p, 'w'), indent=2, default=float)
    log('wrote', p)
    return p


def has_metric(name, key):
    p = f'{OUT}/metrics/{name}'
    if not os.path.exists(p):
        return False
    try:
        return key in json.load(open(p))
    except Exception:
        return False


# ------------------------------------------------------------------ setup
def hf_check():
    import urllib.request
    tok = os.environ.get('HF_TOKEN', '')
    req = urllib.request.Request('https://huggingface.co/api/whoami-v2',
                                 headers={'Authorization': 'Bearer ' + tok})
    j = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
    log('HF whoami', j.get('name'), j.get('type'))
    req = urllib.request.Request('https://huggingface.co/api/models/Hitelcy/petfinder-furgood',
                                 headers={'Authorization': 'Bearer ' + tok})
    j2 = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
    log('HF repo', j2.get('id'), 'private', j2.get('private'))
    return j.get('name')


def kaggle_download(slug, dest):
    import zipfile
    os.makedirs(dest, exist_ok=True)
    if os.path.exists(f'{dest}/.done'):
        log('kaggle', slug, 'already downloaded')
        return
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()
    t = time.time()
    api.competition_download_files(slug, path=dest, quiet=False)
    for z in glob.glob(f'{dest}/*.zip'):
        log('unzip', z, os.path.getsize(z))
        zipfile.ZipFile(z).extractall(dest)
        os.remove(z)
    open(f'{dest}/.done', 'w').write('ok')
    log('kaggle', slug, 'downloaded in %.0fs' % (time.time() - t))


def setup():
    os.makedirs('/root/.kaggle', exist_ok=True)
    cred = {'username': os.environ['KAGGLE_USERNAME'], 'key': os.environ['KAGGLE_KEY']}
    json.dump(cred, open('/root/.kaggle/kaggle.json', 'w'))
    os.chmod('/root/.kaggle/kaggle.json', 0o600)
    log('kaggle.json written for', cred['username'])
    r = subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'kaggle', 'vaderSentiment'],
                       capture_output=True, text=True)
    log('pip rc', r.returncode, (r.stderr or '')[-200:].replace('\n', ' '))
    try:
        hf_check()
    except Exception as e:
        log('HF CHECK FAILED', repr(e)[:300])
    try:
        kaggle_download('petfinder-pawpularity-score', PAW)
    except Exception as e:
        log('KAGGLE PAW FAILED', repr(e)[:600])
    try:
        kaggle_download('petfinder-adoption-prediction', ADOPT)
    except Exception as e:
        log('KAGGLE ADOPT FAILED', repr(e)[:600])

    # counts
    for name, base in (('paw', PAW), ('adopt', ADOPT)):
        csvs = sorted(glob.glob(f'{base}/**/train.csv', recursive=True), key=lambda p: p.count('/'))
        nrow = None
        if csvs:
            nrow = len(pd.read_csv(csvs[0], usecols=[0]))
        jpgs = len(glob.glob(f'{base}/**/*.jpg', recursive=True))
        log('CHECK', name, 'train_csv', (csvs[0].replace(base, '') if csvs else None),
            'rows', nrow, 'jpg_files', jpgs)
    du = subprocess.run('du -sh /content/pass3/data/* 2>/dev/null; df -h /content | tail -1',
                        shell=True, capture_output=True, text=True)
    log('DISK', du.stdout.replace('\n', ' | '))
    save_json('setup.json', {'done': True, 'paw_rows': None})
    upload_all()


# ------------------------------------------------------------------ data
def find_train_csv(base):
    cands = sorted(glob.glob(f'{base}/**/train.csv', recursive=True), key=lambda p: p.count('/'))
    return cands[0] if cands else None


def load_paw():
    csv = find_train_csv(PAW)
    base = os.path.dirname(csv)
    df = pd.read_csv(csv)
    first = str(df['Id'].iloc[0]) + '.jpg'
    imgdir = None
    for c in (os.path.join(base, 'train'), os.path.join(base, 'train_images'),
              os.path.join(PAW, 'train'), os.path.join(PAW, 'train_images')):
        if os.path.isdir(c) and os.path.exists(os.path.join(c, first)):
            imgdir = c
            break
    if imgdir is None:
        hit = glob.glob(f'{PAW}/**/{first}', recursive=True)
        imgdir = os.path.dirname(hit[0]) if hit else None
    assert imgdir, 'paw image dir not found; base=' + base
    df['img'] = [os.path.join(imgdir, str(i) + '.jpg') for i in df['Id']]
    ok = np.array([os.path.exists(p) for p in df['img']])
    log('paw csv', csv, 'rows', len(df), 'images found', int(ok.sum()), 'imgdir', imgdir)
    return df[ok].reset_index(drop=True)


def load_adopt():
    csv = find_train_csv(ADOPT)
    base = os.path.dirname(csv)
    df = pd.read_csv(csv)
    imgdir = None
    for c in (os.path.join(base, 'train_images'), os.path.join(ADOPT, 'train_images'),
              os.path.join(ADOPT, 'train', 'train_images')):
        if os.path.isdir(c):
            imgdir = c
            break
    assert imgdir, 'adopt train_images dir not found; base=' + base
    first = {}
    for e in os.scandir(imgdir):
        if not e.is_file():
            continue
        stem = os.path.splitext(e.name)[0]
        pet, _, num = stem.rpartition('-')
        if not pet or not num.isdigit():
            continue
        k = int(num)
        if pet not in first or k < first[pet][0]:
            first[pet] = (k, e.name)
    df['PetID'] = df['PetID'].astype(str)
    df['img'] = df['PetID'].map(lambda p: os.path.join(imgdir, first[p][1]) if p in first else None)
    ok = df['img'].notna().values
    log('adopt csv', csv, 'rows', len(df), 'with image', int(ok.sum()),
        'image files', len(first), 'imgdir', imgdir)
    log('adopt class counts', df.loc[ok, 'AdoptionSpeed'].value_counts().sort_index().to_dict())
    return df[ok].reset_index(drop=True)


def paw_meta(df):
    cols = [c for c in df.columns if c not in ('Id', 'Pawpularity', 'img')]
    M = df[cols].apply(pd.to_numeric, errors='coerce').fillna(-1).astype(np.float32)
    return M.values, list(M.columns)


def adopt_meta(df):
    drop = {'AdoptionSpeed', 'PetID', 'Name', 'RescuerID', 'Description', 'img', 'Images'}
    cols = [c for c in df.columns if c not in drop and not c.startswith('Unnamed')]
    M = df[cols].copy()
    M['Description_len'] = df['Description'].fillna('').astype(str).str.len()
    M['PhotoAmt'] = pd.to_numeric(M.get('PhotoAmt'), errors='coerce')
    M['VideoAmt'] = pd.to_numeric(M.get('VideoAmt'), errors='coerce')
    M = M.apply(pd.to_numeric, errors='coerce').fillna(-1).astype(np.float32)
    return M.values, list(M.columns)


# ------------------------------------------------------------------ embeddings
def _open(path):
    from PIL import Image
    try:
        return Image.open(path).convert('RGB')
    except Exception:
        return Image.new('RGB', (224, 224))


def embed_from_model(model, paths, tag, batch=128, workers=4):
    """960-d pooled features from a MobileNetV3 model (frozen or fine-tuned)."""
    cache = f'{OUT}/oof/emb_{tag}.npy'
    if os.path.exists(cache):
        a = np.load(cache)
        if len(a) == len(paths):
            log('emb cache', tag, a.shape)
            return a
    import torch
    from torch.utils.data import DataLoader, Dataset
    from torchvision import transforms
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    tf = transforms.Compose([
        transforms.Resize(256), transforms.CenterCrop(224), transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])])

    class DS(Dataset):
        def __len__(self):
            return len(paths)

        def __getitem__(self, i):
            return tf(_open(paths[i]))

    model.eval().to(dev)
    out = np.zeros((len(paths), 960), dtype=np.float32)
    dl = DataLoader(DS(), batch_size=batch, shuffle=False, num_workers=workers, pin_memory=True)
    p, t = 0, time.time()
    with torch.no_grad():
        for xb in dl:
            xb = xb.to(dev, non_blocking=True)
            with torch.autocast('cuda' if dev == 'cuda' else 'cpu', dtype=torch.float16 if dev == 'cuda' else torch.bfloat16):
                x = model.features(xb)
                x = model.avgpool(x)
                y = torch.flatten(x, 1)
            y = y.float().cpu().numpy()
            out[p:p + len(y)] = y
            p += len(y)
            if p % 2560 < batch:
                log('  embed %s %d/%d %.1f img/s' % (tag, p, len(paths), p / max(time.time() - t, 1e-9)))
    np.save(cache, out)
    log('embedded', tag, out.shape, '%.1fs' % (time.time() - t))
    return out


def frozen_model():
    import torch
    from torchvision.models import MobileNet_V3_Large_Weights, mobilenet_v3_large
    model = mobilenet_v3_large(weights=MobileNet_V3_Large_Weights.IMAGENET1K_V2)
    model.classifier = torch.nn.Identity()
    return model


def embed_frozen(paths, tag):
    import torch
    cache = f'{OUT}/oof/emb_{tag}.npy'
    if os.path.exists(cache) and len(np.load(cache, mmap_mode='r')) == len(paths):
        log('emb cache', tag)
        return np.load(cache)
    model = frozen_model()
    if torch.cuda.is_available():
        model = model.half()
    nparams = sum(p.numel() for p in model.parameters())
    log('frozen model', tag, 'params', nparams)
    return embed_from_model(model, paths, tag)


# ------------------------------------------------------------------ metrics
def reg_metrics(y, p):
    from scipy.stats import spearmanr, pearsonr
    p = np.asarray(p, dtype=float)
    d = {'rmse': float(np.sqrt(np.mean((y - p) ** 2))), 'mae': float(np.mean(np.abs(y - p)))}
    try:
        d['spearman'] = float(spearmanr(y, p).statistic)
    except Exception:
        d['spearman'] = None
    try:
        d['pearson'] = float(pearsonr(y, p).statistic)
    except Exception:
        d['pearson'] = None
    return d


def clf_metrics(y, prob):
    from sklearn.metrics import cohen_kappa_score, log_loss
    pred = prob.argmax(1)
    d = {'qwk': float(cohen_kappa_score(y, pred, weights='quadratic')),
         'accuracy': float((pred == y).mean())}
    try:
        d['log_loss'] = float(log_loss(y, np.clip(prob, 1e-6, 1), labels=[0, 1, 2, 3, 4]))
    except Exception:
        d['log_loss'] = None
    return d


# ------------------------------------------------------------------ params
def paw_params(**kw):
    p = dict(objective='regression', metric='rmse', learning_rate=0.05, num_leaves=31,
             feature_fraction=0.2, bagging_fraction=0.8, bagging_freq=1,
             min_child_samples=20, n_jobs=2, verbosity=-1, seed=42, deterministic=True)
    p.update(kw)
    return p


def clf_params(**kw):
    p = dict(objective='multiclass', num_class=5, metric='multi_logloss', learning_rate=0.05,
             num_leaves=31, feature_fraction=0.2, bagging_fraction=0.8, bagging_freq=1,
             min_child_samples=20, n_jobs=2, verbosity=-1, seed=42, deterministic=True)
    p.update(kw)
    return p


def cv_reg(X, y, splits, name, rounds=2000, params=None, save_prefix=None, oof_tag=None):
    import lightgbm as lgb
    params = params or paw_params()
    oof = np.zeros(len(y)); base = np.zeros(len(y)); folds = []
    t = time.time()
    for fi, (tri, vai) in enumerate(splits):
        tf = time.time()
        dtr = lgb.Dataset(X[tri], label=y[tri]); dva = lgb.Dataset(X[vai], label=y[vai], reference=dtr)
        b = lgb.train(params, dtr, num_boost_round=rounds, valid_sets=[dva],
                      callbacks=[lgb.early_stopping(100, verbose=False)])
        pred = b.predict(X[vai], num_iteration=b.best_iteration)
        oof[vai] = pred; base[vai] = float(y[tri].mean())
        folds.append({'fold': fi, 'rmse': float(np.sqrt(np.mean((y[vai] - pred) ** 2))),
                      'best_iter': int(b.best_iteration), 'mix_secs': round(time.time() - tf, 1)})
        log('  %s fold %d rmse %.4f iters %d %.0fs' % (name, fi, folds[-1]['rmse'], folds[-1]['best_iter'], time.time() - tf))
        if save_prefix:
            b.save_model(f'{OUT}/boosters/{save_prefix}_fold{fi}.txt')
    res = reg_metrics(y, oof)
    res['baseline_mean'] = reg_metrics(y, base)
    res['fold_rmse'] = [f['rmse'] for f in folds]
    res['best_iters'] = [f['best_iter'] for f in folds]
    res['secs'] = round(time.time() - t, 1)
    res['dim'] = int(getattr(X, 'shape', (0, 0))[1])
    log('  %s OOF rmse %.4f mae %.4f spearman %.4f pearson %.4f (base %.4f)' %
        (name, res['rmse'], res['mae'], res['spearman'] or 0, res['pearson'] or 0, res['baseline_mean']['rmse']))
    if oof_tag:
        np.save(f'{OUT}/oof/oof_{oof_tag}.npy', oof)
    return res, oof


def cv_clf(X, y, splits, name, rounds=1500, params=None, save_prefix=None, oof_tag=None):
    import lightgbm as lgb
    from sklearn.metrics import cohen_kappa_score
    params = params or clf_params()
    oof = np.zeros((len(y), 5)); base = np.zeros(len(y), dtype=int); folds = []
    t = time.time()
    for fi, (tri, vai) in enumerate(splits):
        tf = time.time()
        dtr = lgb.Dataset(X[tri], label=y[tri]); dva = lgb.Dataset(X[vai], label=y[vai], reference=dtr)
        b = lgb.train(params, dtr, num_boost_round=rounds, valid_sets=[dva],
                      callbacks=[lgb.early_stopping(100, verbose=False)])
        prob = b.predict(X[vai], num_iteration=b.best_iteration)
        if prob.ndim == 1:
            prob = np.stack([1 - prob, prob], 1)
        oof[vai] = prob
        base[vai] = int(np.bincount(y[tri], minlength=5).argmax())
        pred = prob.argmax(1)
        folds.append({'fold': fi, 'qwk': float(cohen_kappa_score(y[vai], pred, weights='quadratic')),
                      'acc': float((pred == y[vai]).mean()), 'best_iter': int(b.best_iteration),
                      'mix_secs': round(time.time() - tf, 1)})
        log('  %s fold %d qwk %.4f iters %d %.0fs' % (name, fi, folds[-1]['qwk'], folds[-1]['best_iter'], time.time() - tf))
        if save_prefix:
            b.save_model(f'{OUT}/boosters/{save_prefix}_fold{fi}.txt')
    res = clf_metrics(y, oof)
    res['fold_qwk'] = [f['qwk'] for f in folds]
    res['fold_qwk_mean'] = float(np.mean(res['fold_qwk']))
    res['fold_qwk_std'] = float(np.std(res['fold_qwk']))
    res['best_iters'] = [f['best_iter'] for f in folds]
    res['secs'] = round(time.time() - t, 1)
    res['dim'] = int(getattr(X, 'shape', (0, 0))[1])
    bm = clf_metrics(y, np.eye(5)[base])
    res['baseline_majority'] = bm
    log('  %s OOF qwk %.4f acc %.4f logloss %.4f (base qwk %.4f acc %.4f)' %
        (name, res['qwk'], res['accuracy'], res['log_loss'] or 0, bm['qwk'], bm['accuracy']))
    if oof_tag:
        np.save(f'{OUT}/oof/oof_{oof_tag}.npy', oof)
    return res, oof


# ------------------------------------------------------------------ paw ladder
def stage_paw():
    from sklearn.model_selection import KFold
    name = 'paw_ladder.json'
    if has_metric(name, 'emb_meta'):
        log('paw ladder cached')
        return
    df = load_paw()
    y = df['Pawpularity'].values.astype(np.float32)
    mets = {'n': int(len(y)), 'n_total': None,
            'target_stats': {'mean': float(y.mean()), 'std': float(y.std())}}
    splits = list(KFold(n_splits=5, shuffle=True, random_state=42).split(np.zeros(len(y))))
    E = embed_frozen(df['img'].tolist(), 'paw_frozen')
    M, mcols = paw_meta(df)
    log('paw metadata cols', mcols)
    mets['dim_meta'] = int(M.shape[1]); mets['dim_emb'] = int(E.shape[1])

    res, _ = cv_reg(M, y, splits, 'paw_meta_only', save_prefix='paw_meta_only', oof_tag='paw_meta_only')
    mets['meta_only'] = res
    save_json(name, mets)
    res, _ = cv_reg(E, y, splits, 'paw_emb_only', save_prefix='paw_emb_only', oof_tag='paw_emb_only')
    mets['emb_only'] = res
    save_json(name, mets)
    res, _ = cv_reg(np.hstack([E, M]), y, splits, 'paw_emb_meta',
                    params=paw_params(feature_fraction=0.8), save_prefix='paw_emb_meta', oof_tag='paw_emb_meta')
    mets['emb_meta'] = res
    save_json(name, mets)
    upload_all()


# ------------------------------------------------------------------ adopt ladder
def stage_adopt():
    from sklearn.model_selection import StratifiedKFold
    name = 'adopt_ladder.json'
    if has_metric(name, 'emb_meta'):
        log('adopt ladder cached')
        return
    df = load_adopt()
    y = df['AdoptionSpeed'].values.astype(int)
    mets = {'n': int(len(y)), 'class_counts': pd.Series(y).value_counts().sort_index().to_dict()}
    splits = list(StratifiedKFold(5, shuffle=True, random_state=42).split(np.zeros(len(y)), y))
    E = embed_frozen(df['img'].tolist(), 'adopt_frozen')
    M, mcols = adopt_meta(df)
    log('adopt metadata cols', mcols)
    mets['dim_meta'] = int(M.shape[1]); mets['dim_emb'] = int(E.shape[1])

    res, _ = cv_clf(M, y, splits, 'adopt_meta_only', params=clf_params(feature_fraction=0.8),
                    save_prefix='adopt_meta_only', oof_tag='adopt_meta_only')
    mets['meta_only'] = res
    save_json(name, mets)
    res, _ = cv_clf(E, y, splits, 'adopt_emb_only', save_prefix='adopt_emb_only', oof_tag='adopt_emb_only')
    mets['emb_only'] = res
    save_json(name, mets)
    res, _ = cv_clf(np.hstack([E, M]), y, splits, 'adopt_emb_meta',
                    params=clf_params(feature_fraction=0.2), save_prefix='adopt_emb_meta', oof_tag='adopt_emb_meta')
    mets['emb_meta'] = res
    save_json(name, mets)
    upload_all()


# ------------------------------------------------------------------ text features (adoption)
def text_matrix(df):
    from sklearn.feature_extraction.text import TfidfVectorizer
    import scipy.sparse as sp
    name = df['Name'].fillna('').astype(str).str.strip()
    desc = df['Description'].fillna('').astype(str).str.strip()
    joined = (name + ' . ' + desc).values
    comp, pos, neg, kind = sentiment_scores(list(desc))
    log('sentiment source', kind)
    tf = TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=20000,
                         sublinear_tf=True, strip_accents='unicode')
    T = tf.fit_transform(joined)
    log('tfidf', T.shape)
    dense = np.column_stack([
        desc.str.len().values, desc.str.split().str.len().fillna(0).values,
        (name.str.len() > 0).values.astype(float), name.str.len().values,
        desc.str.count('!').values, desc.str.count(r'\d').values,
        comp, pos, neg]).astype(np.float32)
    return sp.hstack([T, sp.csr_matrix(dense)], format='csr')


def sentiment_scores(texts):
    try:
        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
        an = SentimentIntensityAnalyzer()
        comp = np.array([an.polarity_scores(t)['compound'] for t in texts], dtype=np.float32)
        pos = np.array([an.polarity_scores(t)['pos'] for t in texts], dtype=np.float32)
        neg = np.array([an.polarity_scores(t)['neg'] for t in texts], dtype=np.float32)
        return comp, pos, neg, 'vader'
    except Exception as e:
        log('vader unavailable', repr(e)[:120])
        words = ('love lovely cute adorable sweet happy healthy playful friendly gentle kind '
                 'beautiful pretty nice good great wonderful amazing joy calm shy affectionate '
                 'loyal smart trained house gentle').split()
        negw = 'sick injured hurt aggressive bite scar skinny thin weak medical blind'.split()
        low = [t.lower() for t in texts]
        pos = np.array([sum(w in t for w in words) for t in low], dtype=np.float32)
        neg = np.array([sum(w in t for w in negw) for t in low], dtype=np.float32)
        return pos - neg, pos, neg, 'lexicon'


def stage_text():
    import scipy.sparse as sp
    from sklearn.model_selection import StratifiedKFold
    name = 'adopt_text.json'
    if has_metric(name, 'emb_meta_text'):
        log('text stage cached')
        return
    df = load_adopt()
    y = df['AdoptionSpeed'].values.astype(int)
    splits = list(StratifiedKFold(5, shuffle=True, random_state=42).split(np.zeros(len(y)), y))
    E = embed_frozen(df['img'].tolist(), 'adopt_frozen')
    M, _ = adopt_meta(df)
    T = text_matrix(df)
    mets = {'n': int(len(y)), 'dim_text': int(T.shape[1])}
    tp = clf_params(feature_fraction=0.1)
    res, _ = cv_clf(T, y, splits, 'text_only', rounds=600, params=tp, oof_tag='text_only')
    mets['text_only'] = res
    save_json(name, mets)
    res, _ = cv_clf(sp.hstack([sp.csr_matrix(M), T], format='csr'), y, splits, 'meta_text',
                    rounds=600, params=tp, save_prefix='adopt_meta_text', oof_tag='meta_text')
    mets['meta_text'] = res
    save_json(name, mets)
    res, _ = cv_clf(sp.hstack([sp.csr_matrix(np.hstack([E, M])), T], format='csr'), y, splits,
                    'emb_meta_text', rounds=600, params=clf_params(feature_fraction=0.2),
                    save_prefix='adopt_emb_meta_text', oof_tag='emb_meta_text')
    mets['emb_meta_text'] = res
    save_json(name, mets)
    upload_all()


# ------------------------------------------------------------------ fine-tune helpers
def build_ft_model(n_out, dev):
    import torch.nn as nn
    from torchvision.models import MobileNet_V3_Large_Weights, mobilenet_v3_large
    model = mobilenet_v3_large(weights=MobileNet_V3_Large_Weights.IMAGENET1K_V2)
    inf = model.classifier[-1].in_features
    model.classifier[-1] = nn.Linear(inf, n_out)
    for p in model.parameters():
        p.requires_grad = False
    for p in model.features[-1].parameters():
        p.requires_grad = True
    for p in model.classifier.parameters():
        p.requires_grad = True
    return model.to(dev)


def _load_ft(path, model):
    import torch
    sd = torch.load(path, map_location='cpu')
    model.load_state_dict(sd)
    return model


def ft_dataloaders(paths, labels, tri, vai, train_tf, eval_tf, dev, bs=64, workers=4):
    from torch.utils.data import DataLoader, Dataset

    class DS(Dataset):
        def __init__(self, paths, labels, tf):
            self.paths, self.labels, self.tf = paths, labels, tf

        def __len__(self):
            return len(self.paths)

        def __getitem__(self, i):
            return self.tf(_open(self.paths[i])), self.labels[i]

    tr = DataLoader(DS([paths[i] for i in tri], [labels[i] for i in tri], train_tf),
                    batch_size=bs, shuffle=True, num_workers=workers, pin_memory=True, drop_last=True)
    va = DataLoader(DS([paths[i] for i in vai], [labels[i] for i in vai], eval_tf),
                    batch_size=128, shuffle=False, num_workers=workers, pin_memory=True)
    return tr, va


def transforms_pair():
    from torchvision import transforms
    mean = [0.485, 0.456, 0.406]; std = [0.229, 0.224, 0.225]
    ttrain = transforms.Compose([
        transforms.RandomResizedCrop(224, scale=(0.7, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(), transforms.Normalize(mean, std)])
    teval = transforms.Compose([
        transforms.Resize(256), transforms.CenterCrop(224), transforms.ToTensor(),
        transforms.Normalize(mean, std)])
    return ttrain, teval


# ------------------------------------------------------------------ paw fine-tune
def stage_ftpaw():
    import torch
    from sklearn.model_selection import KFold
    from scipy.stats import spearmanr
    name = 'ft_paw.json'
    if has_metric(name, 'emb_meta'):
        log('ftpaw cached')
        return
    df = load_paw()
    y = df['Pawpularity'].values.astype(np.float32)
    paths = df['img'].tolist()
    M, _ = paw_meta(df)
    splits = list(KFold(n_splits=5, shuffle=True, random_state=42).split(np.zeros(len(y))))
    dev = 'cuda'
    ttrain, teval = transforms_pair()
    EPOCHS, BS, LR = 2, 64, 3e-4
    oof_head = np.zeros(len(y), dtype=np.float32)
    oof_ft_emb = np.zeros(len(y), dtype=np.float32)
    oof_ft_embmeta = np.zeros(len(y), dtype=np.float32)
    folds = []
    for fi, (tri, vai) in enumerate(splits):
        wp = f'{OUT}/weights/ft_paw_fold{fi}.pt'
        mu, sd = float(y[tri].mean()), float(y[tri].std())
        model = build_ft_model(1, dev)
        if os.path.exists(wp):
            _load_ft(wp, model)
            log('ftpaw fold', fi, 'weights loaded')
        else:
            torch.manual_seed(42 + fi)
            opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=LR, weight_decay=1e-4)
            steps = max(1, len(tri) // BS) * EPOCHS
            sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps)
            scaler = torch.cuda.amp.GradScaler()
            tr, _ = ft_dataloaders(paths, (y - mu) / sd, tri, vai, ttrain, teval, dev, BS, 4)
            crit = torch.nn.MSELoss()
            for ep in range(EPOCHS):
                model.train(); run = 0.0; nb = 0; t = time.time()
                for xb, yb in tr:
                    xb = xb.to(dev, non_blocking=True); yb = yb.to(dev, non_blocking=True)
                    opt.zero_grad(set_to_none=True)
                    with torch.autocast('cuda', dtype=torch.float16):
                        loss = crit(model(xb).squeeze(1), yb)
                    scaler.scale(loss).backward(); scaler.step(opt); scaler.update(); sched.step()
                    run += float(loss); nb += 1
                log('  ftpaw fold %d epoch %d loss %.4f (%.0fs)' % (fi, ep, run / max(nb, 1), time.time() - t))
            torch.save(model.state_dict(), wp)
        model.eval()
        with torch.no_grad():
            _, va = ft_dataloaders(paths, y, tri, vai, ttrain, teval, dev, BS, 4)
            ps = []
            for xb, _ in va:
                xb = xb.to(dev, non_blocking=True)
                with torch.autocast('cuda', dtype=torch.float16):
                    pr = model(xb).squeeze(1).float()
                ps.append(pr.cpu().numpy())
            pred = np.concatenate(ps) * sd + mu
        oof_head[vai] = pred
        folds.append({'fold': fi, 'rmse': float(np.sqrt(np.mean((y[vai] - pred) ** 2))),
                      'spearman': float(spearmanr(y[vai], pred).statistic)})
        log('  ftpaw fold %d rmse %.4f spearman %.4f' % (fi, folds[-1]['rmse'], folds[-1]['spearman']))
        # re-extract embeddings with this fold's fine-tuned backbone, then LightGBM
        Eft = embed_from_model(model, paths, f'paw_ft_fold{fi}')
        del model
        torch.cuda.empty_cache()
        import lightgbm as lgb
        dtr = lgb.Dataset(Eft[tri], label=y[tri]); dva = lgb.Dataset(Eft[vai], label=y[vai], reference=dtr)
        b = lgb.train(paw_params(), dtr, num_boost_round=2000, valid_sets=[dva],
                      callbacks=[lgb.early_stopping(100, verbose=False)])
        oof_ft_emb[vai] = b.predict(Eft[vai], num_iteration=b.best_iteration)
        b.save_model(f'{OUT}/boosters/paw_ft_emb_fold{fi}.txt')
        XM = np.hstack([Eft, M])
        dtr = lgb.Dataset(XM[tri], label=y[tri]); dva = lgb.Dataset(XM[vai], label=y[vai], reference=dtr)
        b = lgb.train(paw_params(feature_fraction=0.8), dtr, num_boost_round=2000, valid_sets=[dva],
                      callbacks=[lgb.early_stopping(100, verbose=False)])
        oof_ft_embmeta[vai] = b.predict(XM[vai], num_iteration=b.best_iteration)
        b.save_model(f'{OUT}/boosters/paw_ft_embmeta_fold{fi}.txt')
        log('  ftpaw fold %d ft-emb rmse %.4f ft-emb-meta rmse %.4f' % (
            fi, float(np.sqrt(np.mean((y[vai] - oof_ft_emb[vai]) ** 2))),
            float(np.sqrt(np.mean((y[vai] - oof_ft_embmeta[vai]) ** 2)))))
        np.save(f'{OUT}/oof/oof_paw_ft_head.npy', oof_head)
    np.save(f'{OUT}/oof/oof_paw_ft_emb.npy', oof_ft_emb)
    np.save(f'{OUT}/oof/oof_paw_ft_embmeta.npy', oof_ft_embmeta)
    mets = {
        'note': 'last MobileNetV3 block + classifier, 2 epochs, lr 3e-4, MSE on fold-standardised target, per-fold fine-tune, no leakage',
        'finetune_head': dict(reg_metrics(y, oof_head), fold_rmse=[f['rmse'] for f in folds]),
        'ft_emb_only': reg_metrics(y, oof_ft_emb),
        'ft_emb_meta': reg_metrics(y, oof_ft_embmeta),
    }
    blend = {}
    for w in (0.0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0):
        p = w * oof_head + (1 - w) * oof_ft_embmeta
        blend['head_%.1f' % w] = reg_metrics(y, p)
    mets['blend_head_ftembmeta'] = blend
    save_json(name, mets)
    log('ftpaw done', json.dumps({k: (v.get('rmse') if isinstance(v, dict) else None) for k, v in mets.items() if k != 'note'}, default=str))
    upload_all()


# ------------------------------------------------------------------ adoption fine-tune
def stage_ftadopt():
    import torch
    from sklearn.model_selection import StratifiedKFold
    from sklearn.metrics import cohen_kappa_score
    name = 'ft_adopt.json'
    if has_metric(name, 'emb_meta'):
        log('ftadopt cached')
        return
    df = load_adopt()
    y = df['AdoptionSpeed'].values.astype(int)
    paths = df['img'].tolist()
    M, _ = adopt_meta(df)
    splits = list(StratifiedKFold(5, shuffle=True, random_state=42).split(np.zeros(len(y)), y))
    dev = 'cuda'
    ttrain, teval = transforms_pair()
    EPOCHS, BS, LR = 2, 64, 3e-4
    oof_head = np.zeros((len(y), 5)); oof_ft_emb = np.zeros((len(y), 5)); oof_ft_embmeta = np.zeros((len(y), 5))
    folds = []
    Eft_store = {}
    for fi, (tri, vai) in enumerate(splits):
        wp = f'{OUT}/weights/ft_adopt_fold{fi}.pt'
        model = build_ft_model(5, dev)
        if os.path.exists(wp):
            _load_ft(wp, model)
            log('ftadopt fold', fi, 'weights loaded')
        else:
            torch.manual_seed(42 + fi)
            opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=LR, weight_decay=1e-4)
            steps = max(1, len(tri) // BS) * EPOCHS
            sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps)
            scaler = torch.cuda.amp.GradScaler()
            tr, _ = ft_dataloaders(paths, y, tri, vai, ttrain, teval, dev, BS, 4)
            crit = torch.nn.CrossEntropyLoss(label_smoothing=0.05)
            for ep in range(EPOCHS):
                model.train(); run = 0.0; nb = 0; t = time.time()
                for xb, yb in tr:
                    xb = xb.to(dev, non_blocking=True); yb = yb.to(dev, non_blocking=True)
                    opt.zero_grad(set_to_none=True)
                    with torch.autocast('cuda', dtype=torch.float16):
                        loss = crit(model(xb), yb)
                    scaler.scale(loss).backward(); scaler.step(opt); scaler.update(); sched.step()
                    run += float(loss); nb += 1
                log('  ftadopt fold %d epoch %d loss %.4f (%.0fs)' % (fi, ep, run / max(nb, 1), time.time() - t))
            torch.save(model.state_dict(), wp)
        model.eval()
        _, va = ft_dataloaders(paths, y, tri, vai, ttrain, teval, dev, BS, 4)
        ps = []
        with torch.no_grad():
            for xb, _ in va:
                xb = xb.to(dev, non_blocking=True)
                with torch.autocast('cuda', dtype=torch.float16):
                    lg = model(xb)
                ps.append(torch.softmax(lg.float(), 1).cpu().numpy())
        prob = np.vstack(ps)
        oof_head[vai] = prob
        folds.append({'fold': fi, 'qwk': float(cohen_kappa_score(y[vai], prob.argmax(1), weights='quadratic')),
                      'acc': float((prob.argmax(1) == y[vai]).mean())})
        log('  ftadopt fold %d qwk %.4f acc %.4f' % (fi, folds[-1]['qwk'], folds[-1]['acc']))
        Eft = embed_from_model(model, paths, f'adopt_ft_fold{fi}')
        Eft_store[fi] = Eft.astype(np.float32)
        del model
        torch.cuda.empty_cache()
        np.save(f'{OUT}/oof/oof_adopt_ft_head.npy', oof_head)
        log('  ftadopt fold %d embeddings extracted' % fi)
    import lightgbm as lgb
    for fi, (tri, vai) in enumerate(splits):
        Eft = Eft_store[fi]
        dtr = lgb.Dataset(Eft[tri], label=y[tri]); dva = lgb.Dataset(Eft[vai], label=y[vai], reference=dtr)
        b = lgb.train(clf_params(), dtr, num_boost_round=1500, valid_sets=[dva],
                      callbacks=[lgb.early_stopping(100, verbose=False)])
        oof_ft_emb[vai] = b.predict(Eft[vai], num_iteration=b.best_iteration)
        b.save_model(f'{OUT}/boosters/adopt_ft_emb_fold{fi}.txt')
        XM = np.hstack([Eft, M])
        dtr = lgb.Dataset(XM[tri], label=y[tri]); dva = lgb.Dataset(XM[vai], label=y[vai], reference=dtr)
        b = lgb.train(clf_params(), dtr, num_boost_round=1500, valid_sets=[dva],
                      callbacks=[lgb.early_stopping(100, verbose=False)])
        oof_ft_embmeta[vai] = b.predict(XM[vai], num_iteration=b.best_iteration)
        b.save_model(f'{OUT}/boosters/adopt_ft_embmeta_fold{fi}.txt')
        log('  ftadopt fold %d ft-emb qwk %.4f ft-emb-meta qwk %.4f' % (
            fi, cohen_kappa_score(y[vai], oof_ft_emb[vai].argmax(1), weights='quadratic'),
            cohen_kappa_score(y[vai], oof_ft_embmeta[vai].argmax(1), weights='quadratic')))
    np.save(f'{OUT}/oof/oof_adopt_ft_emb.npy', oof_ft_emb)
    np.save(f'{OUT}/oof/oof_adopt_ft_embmeta.npy', oof_ft_embmeta)
    mets = {'note': 'last MobileNetV3 block + 5-way head, 2 epochs, lr 3e-4, CE label smoothing 0.05, per-fold fine-tune, no leakage',
            'finetune_head': dict(clf_metrics(y, oof_head), fold_qwk=[f['qwk'] for f in folds],
                                  fold_qwk_mean=float(np.mean([f['qwk'] for f in folds]))),
            'ft_emb_only': clf_metrics(y, oof_ft_emb),
            'ft_emb_meta': clf_metrics(y, oof_ft_embmeta)}
    blend = {}
    tp = f'{OUT}/oof/oof_emb_meta_text.npy'
    if os.path.exists(tp):
        p2 = np.load(tp)
        for w in (0.0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0):
            bp = w * oof_head + (1 - w) * p2
            blend['head_%.1f' % w] = clf_metrics(y, bp)
        mets['blend_head_tabular'] = blend
    save_json(name, mets)
    log('ftadopt done', json.dumps({k: (v.get('qwk') if isinstance(v, dict) else None) for k, v in mets.items() if k != 'note'}, default=str))
    upload_all()


# ------------------------------------------------------------------ upload / merge
def merged_metrics():
    m = {'meta': {'competition': 'petfinder-ai-fur-good', 'data': 'official Kaggle competition data',
                  'script': 'petfinder/pass3/pass3_official.py', 'pass2_reference': {
                      'paw_rmse': 18.448737388911404, 'paw_spearman': 0.37912339826567326,
                      'paw_mae': 13.634303752215665, 'paw_pearson': 0.4450797416340774,
                      'paw_baseline_rmse': 20.591943180770716,
                      'adopt_qwk_emb': 0.2577303608359197, 'adopt_qwk_meta': 0.35145593238033657,
                      'adopt_qwk_emb_meta': 0.33085238746780443,
                      'adopt_baseline_qwk': -0.01038181052192444, 'adopt_acc_meta': 0.40185640185640187}}}
    for p in sorted(glob.glob(f'{OUT}/metrics/*.json')):
        k = os.path.basename(p).replace('.json', '')
        try:
            m[k] = json.load(open(p))
        except Exception:
            pass
    return m


def upload_all():
    tok = os.environ.get('HF_TOKEN')
    if not tok:
        log('upload skipped: no HF_TOKEN')
        return
    try:
        from huggingface_hub import HfApi
        api = HfApi(token=tok)
        repo = 'Hitelcy/petfinder-furgood'
        mp = f'{OUT}/metrics/pass3_metrics.json'
        json.dump(merged_metrics(), open(mp, 'w'), indent=2, default=float)
        items = [(mp, 'pass3/metrics/pass3_metrics.json')]
        for sub in ('metrics', 'boosters', 'oof'):
            for p in sorted(glob.glob(f'{OUT}/{sub}/*')):
                if sub == 'metrics' and os.path.basename(p) == 'pass3_metrics.json':
                    continue
                items.append((p, f'pass3/{sub}/{os.path.basename(p)}'))
        for p in sorted(glob.glob(f'{OUT}/weights/*.pt')):
            items.append((p, f'pass3/weights/{os.path.basename(p)}'))
        if os.path.exists(f'{ROOT}/pass3_official.py'):
            items.append((f'{ROOT}/pass3_official.py', 'pass3/scripts/pass3_official.py'))
        if os.path.exists(LOG):
            items.append((LOG, 'pass3/logs/pass3_log.txt'))
        ok = 0
        for p, rp in items:
            try:
                api.upload_file(path_or_fileobj=p, path_in_repo=rp, repo_id=repo, repo_type='model',
                                commit_message='pass3: ' + os.path.basename(p))
                ok += 1
            except Exception as e:
                log('upload fail', rp, repr(e)[:200])
        log('uploaded', ok, '/', len(items), 'files to', repo, 'under pass3/')
    except Exception as e:
        log('upload_all error', repr(e)[:300])


# ------------------------------------------------------------------ main
STAGES = {'setup': setup, 'paw': stage_paw, 'adopt': stage_adopt, 'text': stage_text,
          'ftpaw': stage_ftpaw, 'ftadopt': stage_ftadopt}


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else 'all'
    log('=== pass3_official start what=%s ===' % what)
    if what == 'all':
        for n, f in STAGES.items():
            try:
                f()
            except Exception:
                log('STAGE FAILED', n, traceback.format_exc()[-1200:])
                upload_all()
        upload_all()
    elif what == 'upload':
        upload_all()
    else:
        STAGES[what]()
    log('=== pass3_official end ===')


if __name__ == '__main__':
    main()
