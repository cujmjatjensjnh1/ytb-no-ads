"""Vercel Python serverless function: GET /api/search?q=...&page=1"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

import yt_dlp

PAGE_SIZE = 24
MAX_PAGE = 5          # each page re-fetches all previous results, keep it small on serverless
CACHE_TTL = 600       # seconds (per warm instance)

_cache = {}
_lock = threading.Lock()


def _search(q, page):
    n = page * PAGE_SIZE
    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
        "socket_timeout": 15,
        "cachedir": False,   # Vercel filesystem is read-only (except /tmp)
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch{n}:{q}", download=False)
    entries = [e for e in (info.get("entries") or []) if e and e.get("id")]
    items = [{
        "id": e["id"],
        "title": e.get("title") or "",
        "channel": e.get("channel") or e.get("uploader") or "",
        "duration": e.get("duration"),
        "views": e.get("view_count"),
    } for e in entries[(page - 1) * PAGE_SIZE:n]]
    return {"items": items, "hasMore": len(entries) >= n}


def search(q, page):
    key = (q.lower(), page)
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < CACHE_TTL:
            return hit[1]
    data = _search(q, page)
    with _lock:
        _cache[key] = (now, data)
    return data


class handler(BaseHTTPRequestHandler):
    def _send(self, code, payload, cache=False):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if cache:  # let Vercel's CDN cache identical searches
            self.send_header("Cache-Control", "public, s-maxage=600, stale-while-revalidate=86400")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        qs = parse_qs(urlparse(self.path).query)
        q = (qs.get("q") or [""])[0].strip()
        try:
            page = max(1, min(MAX_PAGE, int((qs.get("page") or ["1"])[0])))
        except ValueError:
            page = 1
        if not q:
            return self._send(400, {"error": "Thieu tu khoa"})
        try:
            return self._send(200, search(q, page), cache=True)
        except Exception as e:
            return self._send(500, {"error": str(e)[:300]})
