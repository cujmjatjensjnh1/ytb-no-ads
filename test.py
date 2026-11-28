#!/usr/bin/env python3
"""
NoCookie Tube - tim kiem YouTube that, phat bang youtube-nocookie.com.
Khong can API key. Chi can Python 3.8+.

Chay:  python nocookie_tube.py     (hoac double-click start.bat tren Windows)
Lan dau chay se tu cai yt-dlp. Trinh duyet tu mo, dong cua so console de tat.
"""
import json, subprocess, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

PORT = 8000          # neu ban -> tu dong thu cong tiep theo
PAGE_SIZE = 24
CACHE_TTL = 600      # giay


def ensure_ytdlp(upgrade=False):
    """Cai (hoac nang cap) yt-dlp bang pip."""
    cmd = [sys.executable, "-m", "pip", "install", "-q"]
    if upgrade:
        cmd.append("-U")
    cmd.append("yt-dlp")
    try:
        subprocess.check_call(cmd)
    except subprocess.CalledProcessError:
        # He thong Linux/macOS "externally managed"
        subprocess.check_call(cmd + ["--user", "--break-system-packages"])


try:
    import yt_dlp
except ImportError:
    print("Dang cai yt-dlp (chi lan dau)...")
    ensure_ytdlp()
    import yt_dlp

_cache = {}
_lock = threading.Lock()
_upgraded = False


def _search(q, page):
    n = page * PAGE_SIZE
    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
        "socket_timeout": 15,

        # Use system certificate store instead of certifi
        "compat_opts": {"no-certifi"},
    }

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch{n}:{q}", download=False)
    entries = [e for e in (info.get("entries") or []) if e and e.get("id")]
    items = []
    for e in entries[(page - 1) * PAGE_SIZE:n]:
        items.append({
            "id": e["id"],
            "title": e.get("title") or "",
            "channel": e.get("channel") or e.get("uploader") or "",
            "duration": e.get("duration"),
            "views": e.get("view_count"),
        })
    return {"items": items, "hasMore": len(entries) >= n}


def search(q, page):
    """Tim kiem co cache; neu yt-dlp loi thi tu nang cap 1 lan roi thu lai."""
    global _upgraded
    key = (q.lower(), page)
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < CACHE_TTL:
            return hit[1]
    try:
        data = _search(q, page)
    except Exception:
        if _upgraded:
            raise
        _upgraded = True
        print("Tim kiem loi, dang nang cap yt-dlp...")
        ensure_ytdlp(upgrade=True)
        import importlib
        importlib.reload(yt_dlp)
        data = _search(q, page)
    with _lock:
        _cache[key] = (now, data)
    return data


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype):
        b = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            return self._send(200, HTML, "text/html")
        if u.path == "/api/search":
            qs = parse_qs(u.query)
            q = (qs.get("q") or [""])[0].strip()
            try:
                page = max(1, min(10, int((qs.get("page") or ["1"])[0])))
            except ValueError:
                page = 1
            if not q:
                return self._send(400, json.dumps({"error": "Thieu tu khoa"}), "application/json")
            try:
                return self._send(200, json.dumps(search(q, page)), "application/json")
            except Exception as e:
                return self._send(500, json.dumps({"error": str(e)[:300]}), "application/json")
        self._send(404, "Not found", "text/plain")


def main():
    port = PORT
    while True:
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            port += 1
            if port > PORT + 50:
                sys.exit("Khong tim duoc cong trong.")
    url = f"http://localhost:{port}/"
    print(f"NoCookie Tube dang chay tai {url}")
    print("Dong cua so nay (hoac Ctrl+C) de tat.")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


HTML = r"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>Fomai Con Bò Bùn Tube</title>
<style>
:root{--bg:#0f0f0f;--surface:#272727;--hover:#3f3f3f;--text:#f1f1f1;--muted:#aaa;--red:#f00}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.4 Roboto,Arial,sans-serif}
header{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:16px;padding:10px 20px;background:var(--bg)}
.logo{display:flex;align-items:center;gap:6px;font-weight:700;font-size:20px;letter-spacing:-.5px;cursor:pointer;white-space:nowrap}
.logo i{display:inline-block;width:30px;height:21px;background:var(--red);border-radius:6px;position:relative}
.logo i:after{content:"";position:absolute;left:12px;top:5px;border:5.5px solid transparent;border-left:9px solid #fff;border-right:0}
#searchForm{flex:1;display:flex;max-width:640px;margin:0 auto}
#q{flex:1;min-width:0;background:#121212;border:1px solid #303030;border-radius:20px 0 0 20px;padding:0 16px;height:40px;color:var(--text);font-size:16px}
#q:focus{outline:none;border-color:#1c62b9}
#searchForm button{width:64px;height:40px;border:1px solid #303030;border-left:0;border-radius:0 20px 20px 0;background:var(--surface);color:var(--text);cursor:pointer}
#searchForm button:hover{background:var(--hover)}
.pill{background:var(--surface);color:var(--text);border:0;border-radius:18px;height:36px;padding:0 14px;cursor:pointer;font-size:14px;display:inline-flex;align-items:center;text-decoration:none}
.pill:hover{background:var(--hover)}
main{padding:12px 24px 40px}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:24px 16px}
.card{cursor:pointer;background:none;border:0;color:inherit;text-align:left;padding:0;font:inherit}
.thumb{position:relative;aspect-ratio:16/9;border-radius:12px;overflow:hidden;background:var(--surface)}
.thumb img{width:100%;height:100%;object-fit:cover;display:block}
.dur{position:absolute;right:6px;bottom:6px;background:rgba(0,0,0,.8);border-radius:4px;padding:1px 5px;font-size:12px;font-weight:500}
.card:hover .thumb{border-radius:0}
.card:focus-visible{outline:2px solid #3ea6ff;outline-offset:4px;border-radius:8px}
.meta{padding:10px 4px 0}
.title{font-weight:500;font-size:16px;line-height:1.3;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.sub{color:var(--muted);font-size:13px;margin-top:4px}
#more{display:block;margin:32px auto 0}
.msg{max-width:560px;margin:60px auto;text-align:center;color:var(--muted)}
.msg h2{color:var(--text);font-weight:500}
.msg code{background:var(--surface);padding:2px 6px;border-radius:4px}
#watch{display:none;grid-template-columns:minmax(0,1fr) 400px;gap:24px;max-width:1700px;margin:0 auto}
body.watching #watch{display:grid}
body.watching #list{display:none}
.player{aspect-ratio:16/9;background:#000;border-radius:12px;overflow:hidden}
.player iframe{width:100%;height:100%;border:0;display:block}
#wTitle{font-size:20px;font-weight:600;margin:12px 0 4px}
#wInfo{color:var(--muted);margin-bottom:12px}
.actions{display:flex;gap:8px;flex-wrap:wrap}
.side .card{display:grid;grid-template-columns:168px 1fr;gap:8px;margin-bottom:10px}
.side .meta{padding:0}
.side .title{font-size:14px}
@media(max-width:1000px){#watch{grid-template-columns:1fr}}
@media(max-width:600px){header{flex-wrap:wrap;padding:10px 12px}#searchForm{order:3;flex-basis:100%}main{padding:12px}}
</style>
</head>
<body>
<header>
  <div class="logo" id="home" tabindex="0" title="Trang chủ"><i></i>Fomai Con Bò Bùn Tube</div>
  <form id="searchForm" autocomplete="off">
    <input id="q" type="search" placeholder="Tìm kiếm hoặc dán link YouTube" aria-label="Tìm kiếm">
    <button type="submit" aria-label="Tìm">&#128269;</button>
  </form>
</header>
<main>
  <section id="list">
    <div id="grid"></div>
    <div id="status" class="msg"></div>
    <button class="pill" id="more" hidden>Xem thêm</button>
  </section>
  <section id="watch">
    <div>
      <div class="player" id="player"></div>
      <h1 id="wTitle"></h1>
      <div id="wInfo"></div>
      <div class="actions">
        <button class="pill" id="back">&larr; Quay lại kết quả</button>
        <a class="pill" id="ytLink" target="_blank" rel="noopener noreferrer">Mở trên YouTube</a>
      </div>
    </div>
    <aside class="side" id="side"></aside>
  </section>
</main>
<script>
const $ = s => document.querySelector(s);
const NOCOOKIE = "https://www.youtube-nocookie.com/embed/";
let results = [], page = 1, hasMore = false, lastQuery = "";

function parseId(s){
  s = s.trim();
  if (/^[\w-]{11}$/.test(s)) return s;
  try {
    const u = new URL(s);
    if (u.hostname.includes("youtu.be")) return u.pathname.slice(1, 12);
    if (u.hostname.includes("youtube")) {
      if (u.searchParams.get("v")) return u.searchParams.get("v");
      const m = u.pathname.match(/\/(embed|shorts|live)\/([\w-]{11})/);
      if (m) return m[2];
    }
  } catch(e){}
  return null;
}
const fmtDur = s => { if (!s) return ""; s = Math.round(s); const h = Math.floor(s/3600), m = Math.floor(s%3600/60), x = s%60;
  return (h ? h + ":" + String(m).padStart(2,"0") : m) + ":" + String(x).padStart(2,"0"); };
const fmtViews = n => n == null ? "" : n >= 1e9 ? (n/1e9).toFixed(1) + " tỷ lượt xem" : n >= 1e6 ? (n/1e6).toFixed(1) + " triệu lượt xem" : n >= 1e3 ? Math.round(n/1e3) + " N lượt xem" : n + " lượt xem";

function card(v){
  const b = document.createElement("button"); b.className = "card";
  const th = document.createElement("div"); th.className = "thumb";
  const img = document.createElement("img");
  img.loading = "lazy"; img.alt = ""; img.referrerPolicy = "no-referrer";
  img.src = "https://i.ytimg.com/vi/" + v.id + "/mqdefault.jpg";
  th.appendChild(img);
  if (v.duration){ const d = document.createElement("span"); d.className = "dur"; d.textContent = fmtDur(v.duration); th.appendChild(d); }
  const m = document.createElement("div"); m.className = "meta";
  const t = document.createElement("div"); t.className = "title"; t.textContent = v.title;
  const s = document.createElement("div"); s.className = "sub";
  s.textContent = [v.channel, fmtViews(v.views)].filter(Boolean).join(" • ");
  m.append(t, s); b.append(th, m);
  b.onclick = () => play(v);
  return b;
}
function status(html){ $("#status").innerHTML = html; }
function render(){ $("#grid").replaceChildren(...results.map(card)); $("#more").hidden = !hasMore; }

async function search(q, more){
  if (!more){ results = []; page = 1; lastQuery = q; $("#grid").replaceChildren(); $("#more").hidden = true; }
  else page++;
  status("Đang tìm...");
  try {
    const r = await fetch("/api/search?q=" + encodeURIComponent(lastQuery) + "&page=" + page);
    const d = await r.json();
    if (d.error){ status("<h2>Lỗi tìm kiếm</h2>" + d.error.replace(/[<>&]/g, "")); if (more) page--; return; }
    results = results.concat(d.items); hasMore = d.hasMore;
    status(results.length ? "" : "<h2>Không có kết quả</h2>Thử từ khóa khác.");
    render();
  } catch(e){
    status("<h2>Mất kết nối tới máy chủ</h2>Kiểm tra cửa sổ console còn chạy không."); if (more) page--;
  }
}

function play(v){
  document.body.classList.add("watching");
  const f = document.createElement("iframe");
  f.src = NOCOOKIE + v.id + "?autoplay=1&rel=0";
  f.title = v.title || "Video";
  f.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
  f.referrerPolicy = "strict-origin-when-cross-origin";
  f.allowFullscreen = true;
  $("#player").replaceChildren(f);
  $("#wTitle").textContent = v.title || "Video";
  $("#wInfo").textContent = v.channel || "";
  $("#ytLink").href = "https://www.youtube.com/watch?v=" + v.id;
  $("#side").replaceChildren(...results.filter(x => x.id !== v.id).slice(0, 20).map(card));
  window.scrollTo(0, 0);
}
function closeWatch(){ document.body.classList.remove("watching"); $("#player").replaceChildren(); }
function showHome(){
  closeWatch(); results = []; $("#grid").replaceChildren(); $("#more").hidden = true; $("#q").value = "";
  status("<h2>Bạn muốn xem gì?</h2>Nhập từ khóa hoặc dán link YouTube vào ô tìm kiếm. Video luôn mở bằng <code>youtube-nocookie.com</code>.");
}

$("#searchForm").addEventListener("submit", e => {
  e.preventDefault();
  const q = $("#q").value.trim(); if (!q) return;
  const id = parseId(q);
  if (id){ play({id, title:"", channel:""}); return; }
  closeWatch(); search(q, false);
});
$("#more").onclick = () => search(lastQuery, true);
$("#back").onclick = closeWatch;
$("#home").onclick = showHome;
$("#home").onkeydown = e => { if (e.key === "Enter") showHome(); };
showHome();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
