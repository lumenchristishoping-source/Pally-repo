import os, sys, json, urllib.parse, urllib.request, urllib.error, datetime

def post(url, data):
    req = urllib.request.Request(url, data=data)
    return json.loads(urllib.request.urlopen(req, timeout=30).read().decode())

def get(url, token):
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token, 'Accept': 'application/json'})
    try:
        return True, json.loads(urllib.request.urlopen(req, timeout=60).read().decode())
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode()[:1500]
        except Exception:
            body = ''
        return False, {'http_error': e.code, 'body': body}

def load_json_env(name):
    raw = os.environ.get(name, '').strip()
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except Exception:
        return {'_raw': raw}

def token_dict():
    raw = os.environ.get('COLAB_TOKEN', '').strip()
    t = load_json_env('COLAB_TOKEN')
    if '_raw' in t or 'refresh_token' not in t:
        if raw and not raw.startswith('{'):
            return {'refresh_token': raw}
    return t

def client_creds(tok):
    cid = tok.get('client_id'); csec = tok.get('client_secret')
    if not (cid and csec):
        g = load_json_env('GOOGLE_OAUTH_JSON')
        cl = g.get('installed') or g.get('web') or g
        cid = cid or cl.get('client_id'); csec = csec or cl.get('client_secret')
    return cid, csec

def get_token():
    tok = token_dict()
    cid, csec = client_creds(tok)
    if not tok.get('refresh_token'):
        raise RuntimeError('COLAB_TOKEN has no refresh_token')
    if not (cid and csec):
        raise RuntimeError('no client_id/client_secret found')
    body = urllib.parse.urlencode({'client_id': cid, 'client_secret': csec, 'refresh_token': tok['refresh_token'], 'grant_type': 'refresh_token'}).encode()
    tr = post('https://oauth2.googleapis.com/token', body)
    return tr

def analytics(token, channel_id, start, end):
    q = urllib.parse.urlencode({'ids': 'channel==' + channel_id, 'startDate': start, 'endDate': end, 'metrics': 'views,estimatedMinutesWatched,subscribersGained,subscribersLost'})
    ok, d = get('https://youtubeanalytics.googleapis.com/v2/reports?' + q, token)
    if not ok:
        return {'error': d}
    heads = [h.get('name') for h in d.get('columnHeaders', [])]
    rows = d.get('rows') or []
    if not rows:
        return {'period': [start, end], 'totals': {h: 0 for h in heads if h not in ('day',)}}
    row = rows[0]
    return {'period': [start, end], 'totals': {h: row[i] for i, h in enumerate(heads)}}

def main():
    out = {'generated_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    try:
        tr = get_token()
        token = tr['access_token']
        out['granted_scope'] = tr.get('scope')
    except urllib.error.HTTPError as e:
        try:
            err = e.read().decode()[:1200]
        except Exception:
            err = ''
        out['token_error'] = {'http_error': e.code, 'body': err}
        json.dump(out, open('sandbox/yt_result.txt', 'w'), indent=1)
        print(json.dumps(out)[:400])
        return
    except Exception as e:
        out['token_error'] = str(e)[:800]
        json.dump(out, open('sandbox/yt_result.txt', 'w'), indent=1)
        print(json.dumps(out)[:400])
        return
    today = datetime.datetime.now(datetime.timezone.utc).date()
    end = today - datetime.timedelta(days=1)
    start = end - datetime.timedelta(days=27)
    out['analytics_window'] = [start.isoformat(), end.isoformat()]
    q = urllib.parse.urlencode({'part': 'snippet,statistics,contentDetails,brandingSettings', 'mine': 'true'})
    ok, ch = get('https://www.googleapis.com/youtube/v3/channels?' + q, token)
    if not ok:
        out['channels_error'] = ch
        json.dump(out, open('sandbox/yt_result.txt', 'w'), indent=1)
        print(json.dumps(out)[:400])
        return
    out['channels_found'] = len(ch.get('items', []))
    channels = []
    for item in ch.get('items', []):
        s = item.get('snippet', {}); st = item.get('statistics', {}); cd = item.get('contentDetails', {}); bs = item.get('brandingSettings', {})
        c = {'id': item.get('id'), 'title': s.get('title'), 'handle': s.get('customUrl'), 'description': (s.get('description') or '')[:300], 'country': s.get('country'), 'publishedAt': s.get('publishedAt'), 'subscriberCount': st.get('subscriberCount'), 'hiddenSubscriberCount': st.get('hiddenSubscriberCount'), 'viewCount': st.get('viewCount'), 'videoCount': st.get('videoCount'), 'commentCount': st.get('commentCount'), 'uploads_playlist': (cd.get('relatedPlaylists') or {}).get('uploads'), 'branding_title': (bs.get('channel') or {}).get('title'), 'keywords': (bs.get('channel') or {}).get('keywords')}
        up = c['uploads_playlist']
        uploads = []
        if up:
            q2 = urllib.parse.urlencode({'part': 'snippet,contentDetails', 'playlistId': up, 'maxResults': 50})
            ok2, pl = get('https://www.googleapis.com/youtube/v3/playlistItems?' + q2, token)
            if ok2:
                ids = [((it.get('contentDetails') or {}).get('videoId')) for it in pl.get('items', [])]
                ids = [i for i in ids if i]
                if ids:
                    q3 = urllib.parse.urlencode({'part': 'snippet,statistics,contentDetails', 'id': ','.join(ids)})
                    ok3, vids = get('https://www.googleapis.com/youtube/v3/videos?' + q3, token)
                    if ok3:
                        rows = []
                        for v in vids.get('items', []):
                            vs = v.get('snippet', {}); vst = v.get('statistics', {})
                            rows.append({'id': v.get('id'), 'title': vs.get('title'), 'publishedAt': vs.get('publishedAt'), 'views': vst.get('viewCount'), 'likes': vst.get('likeCount'), 'comments': vst.get('commentCount'), 'duration': (v.get('contentDetails') or {}).get('duration')})
                        rows.sort(key=lambda r: r.get('publishedAt') or '', reverse=True)
                        uploads = rows[:10]
                    else:
                        c['videos_error'] = vids
            else:
                c['playlist_error'] = pl
        c['last_10_uploads'] = uploads
        if c.get('id'):
            c['analytics_28d'] = analytics(token, c['id'], start.isoformat(), end.isoformat())
        channels.append(c)
    out['channels'] = channels
    json.dump(out, open('sandbox/yt_result.txt', 'w'), indent=1)
    print(json.dumps(out)[:400])

if __name__ == '__main__':
    main()
