import json, os, time, datetime
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

TARGETS = [
    ("live", "https://continuum-urwxbwfq.myshopify.com/"),
    ("preview", "https://continuum-urwxbwfq.myshopify.com/?preview_theme_id=160777961643"),
]
PW = os.environ.get("STORE_PW") or "***"
WAIT_MS = 12000

INIT = r"""
window.__pl = {lcp: null, cls: 0, longtasks: [], curtainHiddenAt: null, videoEndedAt: null, videoMeta: null};
try {
  new PerformanceObserver((l) => { for (const e of l.getEntries()) {
    const el = e.element;
    let cn = null;
    try { cn = el ? (typeof el.className === 'string' ? el.className : null) : null; } catch (x) {}
    window.__pl.lcp = {t: e.startTime, size: e.size, url: e.url || null,
      tag: el ? el.tagName : null, id: el ? el.id : null, cls: cn ? cn.slice(0, 120) : null,
      src: el && (el.currentSrc || el.src) ? (el.currentSrc || el.src) : null};
  }}).observe({type: 'largest-contentful-paint', buffered: true});
} catch (e) {}
try {
  new PerformanceObserver((l) => { for (const e of l.getEntries()) { if (!e.hadRecentInput) window.__pl.cls += e.value; } }).observe({type: 'layout-shift', buffered: true});
} catch (e) {}
try {
  new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__pl.longtasks.push({s: Math.round(e.startTime), d: Math.round(e.duration)}); }).observe({type: 'longtask', buffered: true});
} catch (e) {}
(function () {
  var sawCurtain = false;
  function hidden(el) {
    var s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden') return true;
    if (parseFloat(s.opacity) === 0) return true;
    return el.getClientRects().length === 0;
  }
  function tick() {
    try {
      var els = document.querySelectorAll('[class*="curtain"], [id*="curtain"], .cc-curtain-loader');
      if (els.length) {
        var allHidden = true;
        for (var i = 0; i < els.length; i++) { if (!hidden(els[i])) { allHidden = false; break; } }
        if (!allHidden) sawCurtain = true;
        else if (sawCurtain && window.__pl.curtainHiddenAt == null) window.__pl.curtainHiddenAt = performance.now();
      }
      var vids = document.querySelectorAll('video');
      for (var j = 0; j < vids.length; j++) {
        var v = vids[j];
        if (v.readyState >= 2 && window.__pl.videoMeta == null) {
          window.__pl.videoMeta = {src: v.currentSrc || v.src, duration: v.duration, preload: v.preload, autoplay: v.autoplay, muted: v.muted, loop: v.loop};
        }
        if (v.ended && window.__pl.videoEndedAt == null) window.__pl.videoEndedAt = performance.now();
      }
    } catch (e) {}
  }
  var iv = setInterval(tick, 100);
  setTimeout(function () { clearInterval(iv); }, 40000);
})();
"""

DOM_JS = r"""() => {
  const nav = performance.getEntriesByType('navigation')[0];
  const paints = {};
  for (const e of performance.getEntriesByType('paint')) paints[e.name] = e.startTime;
  const res = performance.getEntriesByType('resource').map(e => ({name: e.name, initiator: e.initiatorType, start: e.startTime, dur: e.duration, transfer: e.transferSize, enc: e.encodedBodySize, dec: e.decodedBodySize, proto: e.nextHopProtocol}));
  const headBlocking = [];
  for (const el of document.querySelectorAll('head link[rel="stylesheet"], head script[src]')) {
    const isScript = el.tagName === 'SCRIPT';
    const isModule = isScript && el.type === 'module';
    const deferred = isScript && (el.hasAttribute('defer') || el.hasAttribute('async') || isModule);
    headBlocking.push({tag: el.tagName, url: el.src || el.href, blocking: isScript ? !deferred : true});
  }
  const scripts = [...document.querySelectorAll('script[src]')].map(s => ({src: s.src, defer: s.hasAttribute('defer'), async: s.hasAttribute('async'), module: s.type === 'module'}));
  const videos = [...document.querySelectorAll('video')].map(v => ({src: v.currentSrc || v.src, preload: v.preload, autoplay: v.autoplay, loop: v.loop, muted: v.muted, duration: v.duration, readyState: v.readyState}));
  const canvases = [...document.querySelectorAll('canvas')].map(c => ({w: c.width, h: c.height, cls: String(c.className || '').slice(0, 80)}));
  const loaderEls = [...document.querySelectorAll('[class*="curtain"], [id*="curtain"], .cc-curtain-loader')].map(e => ({tag: e.tagName, cls: String(e.className || '').slice(0, 120)}));
  const imgs = [...document.images].map(i => ({src: i.currentSrc || i.src, loading: i.loading || 'eager', w: i.naturalWidth, h: i.naturalHeight, shownW: i.clientWidth, shownH: i.clientHeight, top: Math.round(i.getBoundingClientRect().top + window.scrollY)}));
  return {
    nav: nav ? {ttfb: nav.responseStart, dcl: nav.domContentLoadedEventEnd, load: nav.loadEventEnd, domInteractive: nav.domInteractive, duration: nav.duration, type: nav.type, transferSize: nav.transferSize, encodedBodySize: nav.encodedBodySize} : null,
    paints, resources: res, headBlocking, scripts, videos, canvases, loaderEls, imgs,
    pageHeight: document.documentElement.scrollHeight,
    title: document.title,
    pl: window.__pl
  };
}"""


def login(page, url):
    page.goto(url.rstrip("/") + "/password", wait_until="domcontentloaded", timeout=90000)
    if page.locator('input[name="password"]').count():
        page.fill('input[name="password"]', PW)
        page.press('input[name="password"]', "Enter")
        page.wait_for_url(lambda u: "/password" not in u, timeout=90000)
        page.wait_for_timeout(1200)
    if page.locator('input[name="password"]').count():
        raise RuntimeError("login failed: password form still present")
    return page.url


def do_measure(page, ctx, url, label, do_reload=False):
    client = ctx.new_cdp_session(page)
    client.send("Network.enable")
    reqs = {}

    def on_req(p):
        reqs[p["requestId"]] = {"url": p["request"]["url"], "type": p.get("type"), "ts": p["timestamp"], "method": p["request"]["method"]}

    def on_resp(p):
        r = reqs.get(p["requestId"])
        if r is not None:
            resp = p["response"]
            r["status"] = resp.get("status")
            r["mime"] = resp.get("mimeType")
            r["cache"] = bool(resp.get("fromDiskCache")) or bool(resp.get("fromPrefetchCache")) or bool(resp.get("fromServiceWorker"))
            r["protocol"] = resp.get("protocol")

    def on_fin(p):
        r = reqs.get(p["requestId"])
        if r is not None:
            r["bytes"] = p.get("encodedDataLength", 0)
            r["finTs"] = p.get("timestamp")

    def on_fail(p):
        r = reqs.get(p["requestId"])
        if r is not None:
            r["failed"] = p.get("errorText")

    client.on("Network.requestWillBeSent", on_req)
    client.on("Network.responseReceived", on_resp)
    client.on("Network.loadingFinished", on_fin)
    client.on("Network.loadingFailed", on_fail)

    if do_reload:
        page.reload(wait_until="load", timeout=90000)
    else:
        page.goto(url, wait_until="load", timeout=90000)
    page.wait_for_timeout(WAIT_MS)
    dom = page.evaluate(DOM_JS)

    doc_reqs = [r for r in reqs.values() if r.get("type") == "Document"]
    t0 = min((r["ts"] for r in doc_reqs), default=min((r["ts"] for r in reqs.values()), default=0))

    items = []
    for r in reqs.values():
        if "status" not in r and "failed" not in r:
            continue
        start_ms = round((r["ts"] - t0) * 1000, 1) if r.get("ts") is not None else None
        end_ms = round((r["finTs"] - t0) * 1000, 1) if r.get("finTs") is not None else None
        items.append({
            "url": r["url"], "type": r.get("type"), "status": r.get("status"), "mime": r.get("mime"),
            "bytes": r.get("bytes", 0), "cache": r.get("cache", False), "failed": r.get("failed"),
            "start_ms": start_ms, "end_ms": end_ms,
            "dur_ms": round(end_ms - start_ms, 1) if (start_ms is not None and end_ms is not None) else None,
            "host": urlparse(r["url"]).netloc,
        })

    total_bytes = sum(i["bytes"] or 0 for i in items)
    total_requests = len(items)
    by_type = {}
    by_host = {}
    for i in items:
        t = i["type"] or "Other"
        by_type.setdefault(t, {"count": 0, "bytes": 0})
        by_type[t]["count"] += 1
        by_type[t]["bytes"] += i["bytes"] or 0
        h = i["host"] or "-"
        by_host.setdefault(h, {"count": 0, "bytes": 0})
        by_host[h]["count"] += 1
        by_host[h]["bytes"] += i["bytes"] or 0

    blocking_urls = {b["url"] for b in dom.get("headBlocking", []) if b.get("blocking")}
    for i in items:
        i["head_blocking"] = i["url"] in blocking_urls

    top_bytes = sorted(items, key=lambda x: x["bytes"] or 0, reverse=True)[:14]
    top_dur = sorted([i for i in items if i.get("dur_ms") is not None], key=lambda x: x["dur_ms"], reverse=True)[:10]
    failed_list = [i for i in items if i.get("failed")]
    blocking_items = [i for i in items if i.get("head_blocking")]

    imgs = dom.get("imgs") or []
    img_lazy_flags = {}
    for im in imgs:
        img_lazy_flags[im.get("src")] = im
    img_eager_bytes = 0
    img_lazy_bytes = 0
    for i in items:
        if i.get("type") == "Image":
            im = img_lazy_flags.get(i["url"])
            if im and im.get("loading") == "lazy":
                img_lazy_bytes += i["bytes"] or 0
            else:
                img_eager_bytes += i["bytes"] or 0
    img_stats = {
        "count": len(imgs),
        "eager": sum(1 for x in imgs if (x.get("loading") or "eager") != "lazy"),
        "lazy": sum(1 for x in imgs if x.get("loading") == "lazy"),
        "requested_eager_bytes": img_eager_bytes,
        "requested_lazy_bytes": img_lazy_bytes,
    }

    nav = dom.get("nav") or {}
    paints = dom.get("paints") or {}
    pl = dom.get("pl") or {}
    rts = dom.get("resources", [])
    rt_transfer = sum(r.get("transfer") or 0 for r in rts)
    rt_decoded = sum(r.get("dec") or 0 for r in rts)
    last_res_end = max([(r.get("start") or 0) + (r.get("dur") or 0) for r in rts], default=0)

    longtasks = pl.get("longtasks") or []
    tbt = sum(max(0, (lt.get("d") or 0) - 50) for lt in longtasks)

    def rnd(v):
        return round(v) if isinstance(v, (int, float)) else None

    out = {
        "label": label,
        "timings_ms": {
            "ttfb": rnd(nav.get("ttfb")),
            "first_paint": rnd(paints.get("first-paint")),
            "fcp": rnd(paints.get("first-contentful-paint")),
            "lcp": rnd((pl.get("lcp") or {}).get("t")),
            "dom_content_loaded": rnd(nav.get("dcl")),
            "dom_interactive": rnd(nav.get("domInteractive")),
            "load_event": rnd(nav.get("load")),
            "last_resource_end": rnd(last_res_end),
            "video_ended": rnd(pl.get("videoEndedAt")),
            "curtain_hidden": rnd(pl.get("curtainHiddenAt")),
        },
        "lcp_element": pl.get("lcp"),
        "cls": round(pl.get("cls") or 0, 4),
        "long_tasks": {"count": len(longtasks), "total_blocking_time_ms": round(tbt), "top": sorted(longtasks, key=lambda x: x.get("d", 0), reverse=True)[:5]},
        "requests": {"total": total_requests, "failed": sum(1 for i in items if i.get("failed")), "from_cache": sum(1 for i in items if i.get("cache"))},
        "bytes": {
            "transferred_cdp": total_bytes,
            "resource_timing_transfer": rt_transfer,
            "resource_timing_decoded": rt_decoded,
            "document_transfer": nav.get("transferSize"),
            "by_type": {k: {"count": v["count"], "bytes": v["bytes"]} for k, v in sorted(by_type.items(), key=lambda kv: kv[1]["bytes"], reverse=True)},
            "by_host": {k: {"count": v["count"], "bytes": v["bytes"]} for k, v in sorted(by_host.items(), key=lambda kv: kv[1]["bytes"], reverse=True)[:10]},
        },
        "top_bytes": [{k: v for k, v in i.items() if k not in ("mime", "protocol")} for i in top_bytes],
        "top_duration": [{k: v for k, v in i.items() if k not in ("mime", "protocol")} for i in top_dur],
        "failed_requests": [{k: v for k, v in i.items() if k in ("url", "type", "status", "failed")} for i in failed_list],
        "blocking_resources": [{"url": i["url"], "type": i["type"], "bytes": i["bytes"], "start_ms": i["start_ms"], "end_ms": i["end_ms"], "dur_ms": i["dur_ms"], "status": i["status"]} for i in sorted(blocking_items, key=lambda x: x["end_ms"] or 0, reverse=True)],
        "head_blocking": [b for b in dom.get("headBlocking", []) if b.get("blocking")],
        "scripts_local": [s for s in dom.get("scripts", []) if "/assets/" in s["src"] or "/compiled_assets/" in s["src"]],
        "scripts_count": len(dom.get("scripts", [])),
        "videos": dom.get("videos"),
        "video_meta": pl.get("videoMeta"),
        "canvases": dom.get("canvases"),
        "loader_elements": dom.get("loaderEls"),
        "images": img_stats,
        "page_height": dom.get("pageHeight"),
        "resource_count_rt": len(rts),
    }
    client.detach()
    return out


def run_viewport(p, cookies, url, name, vp, mobile):
    out = []
    for cold_i in (1, 2):
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        args = dict(viewport=vp, device_scale_factor=3 if mobile else 1, is_mobile=mobile, has_touch=mobile)
        ctx = browser.new_context(**args)
        ctx.add_cookies(cookies)
        ctx.add_init_script(INIT)
        page = ctx.new_page()
        label = "%s-cold%d" % (name, cold_i)
        print("running", label, flush=True)
        out.append(do_measure(page, ctx, url, label, do_reload=False))
        if cold_i == 1:
            for wi in (1, 2):
                label2 = "%s-warm%d" % (name, wi)
                print("running", label2, flush=True)
                out.append(do_measure(page, ctx, url, label2, do_reload=True))
        ctx.close()
        browser.close()
    return out


def main():
    res = {"measured_at_utc": datetime.datetime.utcnow().isoformat() + "Z",
           "method": "Playwright headless Chromium (GitHub Actions ubuntu-latest), no CPU/network throttling; fresh browser profile for cold, reload with HTTP cache for warm; viewport emulation (mobile 390x844 dpr3 touch, desktop 1440x900 dpr1); password gate passed once, session cookie reused.",
           "targets": {}}
    with sync_playwright() as p:
        b0 = p.chromium.launch()
        ctx0 = b0.new_context(viewport={"width": 1280, "height": 800})
        pg0 = ctx0.new_page()
        landed = login(pg0, TARGETS[0][1])
        res["login_landed_url"] = landed
        cookies = ctx0.cookies()
        b0.close()
        for key, url in TARGETS:
            tres = {"url": url, "runs": {}}
            tres["runs"]["mobile"] = run_viewport(p, cookies, url, key + "-mobile", {"width": 390, "height": 844}, True)
            tres["runs"]["desktop"] = run_viewport(p, cookies, url, key + "-desktop", {"width": 1440, "height": 900}, False)
            res["targets"][key] = tres
    os.makedirs("sandbox", exist_ok=True)
    with open("sandbox/continuum-perf.json", "w") as f:
        json.dump(res, f, indent=1)
    with open("sandbox/continuum-perf-compact.json", "w") as f:
        json.dump(res, f, indent=1)
    print("WROTE", os.path.getsize("sandbox/continuum-perf.json"), os.path.getsize("sandbox/continuum-perf-compact.json"))
    for key, tres in res["targets"].items():
        for vp, runs in tres["runs"].items():
            for r in runs:
                print(key, vp, r["label"], r["timings_ms"], "req", r["requests"]["total"], "bytes", r["bytes"]["transferred_cdp"])


if __name__ == "__main__":
    main()
