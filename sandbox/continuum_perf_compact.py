import json, os
d = json.load(open("sandbox/continuum-perf.json"))
out = {"measured_at_utc": d["measured_at_utc"], "method": d["method"], "login_landed_url": d.get("login_landed_url"), "targets": {}}
for key, t in d["targets"].items():
    runs = {}
    for vp, rl in t["runs"].items():
        arr = []
        for r in rl:
            arr.append({
                "label": r["label"],
                "timings_ms": r["timings_ms"],
                "lcp_element": r["lcp_element"],
                "cls": r["cls"],
                "long_tasks": r["long_tasks"],
                "requests": r["requests"],
                "bytes": r["bytes"],
                "top_bytes": [{k: x.get(k) for k in ("url", "type", "bytes", "start_ms", "end_ms", "cache", "head_blocking")} for x in r["top_bytes"][:10]],
                "top_duration": [{k: x.get(k) for k in ("url", "type", "dur_ms", "end_ms", "bytes")} for x in r["top_duration"][:6]],
                "failed_requests": r["failed_requests"],
                "blocking_resources": r["blocking_resources"],
                "videos": r["videos"],
                "video_meta": r["video_meta"],
                "canvases": r["canvases"],
                "loader_elements": r["loader_elements"],
                "images": r["images"],
                "page_height": r["page_height"],
                "scripts_count": r["scripts_count"],
                "scripts_local": [s["src"].split("/")[-1].split("?")[0] + (" [defer]" if s.get("defer") else " [blocking]") for s in r["scripts_local"]],
            })
        runs[vp] = arr
    out["targets"][key] = {"url": t["url"], "runs": runs}
json.dump(out, open("sandbox/continuum-perf-compact.json", "w"), indent=1)
print("compact", os.path.getsize("sandbox/continuum-perf-compact.json"))
