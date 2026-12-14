#!/usr/bin/env python3
"""
WINTER OF PAYLOADS: Dungeon I, "Pip's Toy Emporium"

    pip install flask
    python3 app.py
    http://127.0.0.1:5010      (proxy through Burp)

    Login: wiener:peter

  ####################################################################
  #  ⚠  SPOILER WARNING: THIS FILE IS THE ANSWER KEY.                #
  #  Close it now if you haven't played the dungeon yet.             #
  #  The briefing lives in the game (DUNGEONS panel), not here.      #
  ####################################################################

Safety (safe to run locally):
  - binds to 127.0.0.1 only
  - every "file" the app can read lives in FAKE_FS below, never your real disk
  - SQLite is in-memory; nothing executes user input
"""

import base64
import hashlib
import hmac
import html as html_mod
import json
import posixpath
import re
import secrets
import sqlite3
import time

try:
    from flask import Flask, request, make_response, redirect
except ImportError:
    print("Run: pip install flask")
    raise SystemExit(1)

app = Flask(__name__)
H = html_mod.escape
PORT = 5010

# -- fake world ----------------------------------------------------------------

JWT_SECRET = b"jingle-bells"

USERS = {
    "wiener": {"password": "peter", "email": "wiener@normal-user.net", "role": "elf",
               "apikey": "eLf-7f3a9c21-wiener"},
    "carlos": {"password": "x9!Kq2#vLm", "email": "carlos@normal-user.net", "role": "santa",
               "apikey": "SaNtA-00d4e81b-carlos"},
}

FAKE_FS = {
    "/etc/passwd": "root:x:0:0:root:/root:/bin/bash\n"
                   "daemon:x:1:1:daemon:/usr/sbin:/usr/sbin/nologin\n"
                   "pip:x:1000:1000:Pip the Packet-Elf:/home/pip:/bin/bash\n"
                   "jingle:x:1001:1001:Jingle (Elf Platform Team):/home/jingle:/bin/bash\n",
    "/etc/hostname": "toy-emporium-prod-01\n",
    "/home/pip/wishlist.txt": "1. pass the BSCP\n2. a tin robot\n3. for a clever elf to find this file\n",
}

SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="160" height="120" viewBox="0 0 160 120">'
       '<rect width="160" height="120" fill="#0d1030"/><text x="80" y="70" font-size="48" '
       'text-anchor="middle">{e}</text></svg>')
IMAGES = {
    "/var/www/images/robot.svg": SVG.format(e="🤖"),
    "/var/www/images/sleigh.svg": SVG.format(e="🛷"),
    "/var/www/images/globe.svg": SVG.format(e="🔮"),
    "/var/www/images/duck.svg": SVG.format(e="🦆"),
}

DB = sqlite3.connect(":memory:", check_same_thread=False)
DB.executescript("""
CREATE TABLE products (id INTEGER, name TEXT, price TEXT, descr TEXT, img TEXT, released INTEGER);
INSERT INTO products VALUES
 (1,'Tin Robot','£12.00','Wind it up, watch it march. Batteries not included (it has none).','robot.svg',1),
 (2,'Wooden Sleigh','£34.99','Hand-carved. Reindeer sold separately.','sleigh.svg',1),
 (3,'Snow Globe','£8.50','Shake it. Contains exactly one tiny Exam Gate.','globe.svg',1),
 (4,'Rubber Duck (Santa hat)','£4.00','For debugging. Explain your code to the duck.','duck.svg',1),
 (5,'Prototype: Self-Wrapping Present','£999.00','UNRELEASED: do not list.','robot.svg',0);
""")
STOCK = {"1": 42, "2": 7, "3": 113, "4": 999, "5": 0}

CSRF = {}  # visitor/user id -> token (server-side, properly checked)

# -- helpers -------------------------------------------------------------------

def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

def b64u_dec(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def make_jwt(user):
    h = b64u(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    p = b64u(json.dumps({"sub": user, "role": USERS[user]["role"], "iat": int(time.time())},
                        separators=(",", ":")).encode())
    sig = b64u(hmac.new(JWT_SECRET, f"{h}.{p}".encode(), hashlib.sha256).digest())
    return f"{h}.{p}.{sig}"

def current_user():
    tok = request.cookies.get("session", "")
    try:
        h, p, sig = tok.split(".")
        hdr = json.loads(b64u_dec(h))
        if hdr.get("alg") != "HS256":
            return None
        good = b64u(hmac.new(JWT_SECRET, f"{h}.{p}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(good, sig):
            return None
        claims = json.loads(b64u_dec(p))
        if claims.get("sub") in USERS:
            return claims
    except Exception:
        return None
    return None

def csrf_for(key):
    if key not in CSRF:
        CSRF[key] = secrets.token_hex(16)
    return CSRF[key]

CSS = """
body{margin:0;font-family:Georgia,serif;background:#fdf6ec;color:#2a1a10}
header{background:#b02a3e;color:#fff;padding:14px 24px;display:flex;gap:18px;align-items:center}
header a{color:#fff;text-decoration:none;font-family:monospace}
header .logo{font-size:22px;font-weight:bold;margin-right:auto}
main{max-width:860px;margin:24px auto;padding:0 18px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:16px}
.card{background:#fff;border:2px solid #e8d8c0;padding:12px;border-radius:6px}
.card img{width:100%;background:#0d1030}
input,textarea,button{font:inherit;padding:6px}
button{background:#2e9e5b;color:#fff;border:0;border-radius:4px;cursor:pointer}
footer{text-align:center;color:#9a8670;font-size:13px;margin:40px 0}
pre{background:#fff;border:1px solid #e8d8c0;padding:10px;overflow:auto}
"""

def page(title, body, user=None):
    u = user or current_user()
    nav = (f'<a href="/my-account">my account ({H(u["sub"])})</a><a href="/logout">log out</a>'
           if u else '<a href="/login">log in</a>')
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{H(title)} · Pip's Toy Emporium</title>
<style>{CSS}</style></head><body>
<header><span class="logo">🎁 Pip's Toy Emporium</span><a href="/">shop</a><a href="/contact">contact</a>{nav}</header>
<main>{body}</main>
<footer>© 2026 Pip's Toy Emporium · North Pole Retail Division · all toys elf-tested</footer>
</body></html>"""

@app.after_request
def headers(resp):
    if request.path != "/my-account":
        resp.headers["X-Frame-Options"] = "DENY"
    return resp

# -- routes --------------------------------------------------------------------

@app.route("/")
def home():
    rows = DB.execute("SELECT id,name,price,img FROM products WHERE released=1").fetchall()
    cards = "".join(
        f'<div class="card"><img src="/image?filename={H(img)}" alt=""><h3>{H(n)}</h3>'
        f'<p>{H(p)}</p><a href="/product?id={i}">view toy →</a></div>' for i, n, p, img in rows)
    body = f"""
<!-- TODO(jingle): take /debug down before the Christmas rush!! -->
<h1>Welcome to the Emporium</h1>
<form action="/search"><input name="q" placeholder="search toys…" size="30"> <button>search</button></form>
<h2>This season's toys</h2><div class="grid">{cards}</div>"""
    return page("Shop", body)

@app.route("/product")
def product():
    pid = request.args.get("id", "1")
    q = "SELECT id,name,price,descr,img FROM products WHERE released=1 AND id=" + pid
    try:
        row = DB.execute(q).fetchone()
    except sqlite3.Error as e:
        return make_response(
            f"<h1>Internal Server Error</h1><pre>Traceback (most recent call last):\n"
            f"  File \"shop.py\", line 88, in product\n    row = DB.execute(q).fetchone()\n"
            f"sqlite3.{type(e).__name__}: {H(str(e))}</pre>", 500)
    if not row:
        return make_response(page("Not found", "<h1>No such toy</h1>"), 404)
    i, n, p, d, img = row
    body = f"""
<h1>{H(n)}</h1><div class="card" style="max-width:360px"><img src="/image?filename={H(img)}" alt=""></div>
<p><b>{H(p)}</b></p><p>{H(d)}</p>
<h3>Check stock</h3>
<form id="stock"><select name="storeId"><option value="1">North Pole</option><option value="2">Lapland</option></select>
<button>check</button></form><p id="stockResult"></p>
<script>
document.getElementById('stock').onsubmit = async (e) => {{
  e.preventDefault();
  const store = e.target.storeId.value;
  const xml = '<?xml version="1.0" encoding="UTF-8"?><stockCheck><productId>{i}</productId><storeId>' + store + '</storeId></stockCheck>';
  const r = await fetch('/product/stock', {{method:'POST', headers:{{'Content-Type':'application/xml'}}, body: xml}});
  document.getElementById('stockResult').textContent = await r.text();
}};
</script>
<p><a href="/">← back to the shop</a></p>"""
    return page(n, body)

ENTITY_RE = re.compile(r'<!ENTITY\s+(%\s*)?([\w.-]+)\s+(?:(SYSTEM|PUBLIC\s+"[^"]*")\s+)?["\']([^"\']*)["\']\s*>', re.I)

@app.route("/product/stock", methods=["POST"])
def stock():
    """A tiny hand-rolled 'XML parser' that resolves DTD entities against FAKE_FS only."""
    xml = request.get_data(as_text=True)
    ents = {}
    for m in ENTITY_RE.finditer(xml):
        is_param, name, ext, val = m.group(1), m.group(2), m.group(3), m.group(4)
        if is_param:
            continue  # this parser doesn't do parameter entities
        if ext:
            if val.startswith("file://"):
                path = val[len("file://"):]
                if path not in FAKE_FS:
                    return make_response(f'XML parser error: failed to load external entity "{val}"', 400,
                                         {"Content-Type": "text/plain"})
                ents[name] = FAKE_FS[path]
            else:
                return make_response(f'XML parser error: external entity "{val}" could not be fetched (no network in the North Pole)',
                                     400, {"Content-Type": "text/plain"})
        else:
            ents[name] = val
    m = re.search(r"<productId>(.*?)</productId>", xml, re.S)
    s = re.search(r"<storeId>(.*?)</storeId>", xml, re.S)
    if not m or not s:
        return make_response("XML parser error: missing productId or storeId", 400, {"Content-Type": "text/plain"})

    def expand(t):
        return re.sub(r"&([\w.-]+);", lambda x: ents.get(x.group(1), x.group(0)), t)

    pid = expand(m.group(1)).strip()
    if pid not in STOCK:
        return make_response(f"Invalid product ID: {pid}", 400, {"Content-Type": "text/plain"})
    return make_response(f"{STOCK[pid]} units in stock", 200, {"Content-Type": "text/plain"})

@app.route("/image")
def image():
    fn = request.args.get("filename", "")
    path = posixpath.normpath("/var/www/images/" + fn)
    if path in IMAGES:
        return make_response(IMAGES[path], 200, {"Content-Type": "image/svg+xml"})
    if path in FAKE_FS:
        return make_response(FAKE_FS[path], 200, {"Content-Type": "text/plain"})
    return make_response("No such file", 404, {"Content-Type": "text/plain"})

@app.route("/search")
def search():
    q = request.args.get("q", "")
    rows = DB.execute("SELECT id,name FROM products WHERE released=1 AND name LIKE ?", (f"%{q}%",)).fetchall()
    hits = "".join(f'<li><a href="/product?id={i}">{H(n)}</a></li>' for i, n in rows)
    body = f"<h2>{len(rows)} search results for '{q}'</h2><ul>{hits}</ul><p><a href='/'>← back</a></p>"
    return page("Search", body)

@app.route("/robots.txt")
def robots():
    return make_response("User-agent: *\nDisallow: /backup/\n", 200, {"Content-Type": "text/plain"})

@app.route("/backup/")
def backup_index():
    return make_response('<html><body><h1>Index of /backup/</h1><pre><a href="../">../</a>\n'
                         '<a href="shop.py.bak">shop.py.bak</a>          30-Nov-2026 23:41    2.1K\n</pre></body></html>')

@app.route("/backup/shop.py.bak")
def backup_file():
    src = '''# shop.py: Pip's Toy Emporium (backup 2026-11-30, DO NOT DEPLOY)
import sqlite3, hmac, hashlib, json, base64
from flask import Flask, request

app = Flask(__name__)
JWT_SECRET = b"jingle-bells"   # TODO(jingle): move to env before prod. prod is next week, it's fine
DB = sqlite3.connect(":memory:")

def current_user():
    # verify HS256 session token ...
    ...

@app.route("/admin")
def admin():
    u = current_user()
    if not u or u.get("role") != "santa":
        return "Admins only", 401
    ...
'''
    return make_response(src, 200, {"Content-Type": "text/plain"})

@app.route("/debug")
def debug():
    rows = {"FLASK_ENV": "development", "APP_VERSION": "toy-emporium 0.9.3-beta", "DB": "sqlite3 (in-memory)",
            "ADMIN_CONTACT": "jingle@toy-emporium.local", "SECRET_KEY": "******** (redacted, nice try)",
            "XML_PARSER": "PipXML 1.0 (external entities: ENABLED)", "SERVER": "werkzeug"}
    trs = "".join(f"<tr><td><b>{H(k)}</b></td><td>{H(v)}</td></tr>" for k, v in rows.items())
    return page("Debug", f"<h1>🛠 Debug info</h1><table>{trs}</table>")

@app.route("/login", methods=["GET", "POST"])
def login():
    err = ""
    if request.method == "POST":
        u, p = request.form.get("username", ""), request.form.get("password", "")
        if u in USERS and USERS[u]["password"] == p:
            r = redirect("/my-account")
            r.set_cookie("session", make_jwt(u), httponly=True, samesite="Lax")
            return r
        err = "<p style='color:#b02a3e'>Invalid username or password.</p>"
    body = f"""<h1>Log in</h1>{err}<form method="post">
<p><input name="username" placeholder="username"></p><p><input name="password" type="password" placeholder="password"></p>
<button>log in</button></form>"""
    return page("Log in", body)

@app.route("/logout")
def logout():
    r = redirect("/")
    r.delete_cookie("session")
    return r

@app.route("/my-account", methods=["GET", "POST"])
def my_account():
    u = current_user()
    if not u:
        return redirect("/login")
    msg = ""
    if request.method == "POST":
        if request.form.get("csrf") != csrf_for("u:" + u["sub"]):
            return make_response("Invalid CSRF token", 400)
        USERS[u["sub"]]["email"] = request.form.get("email", "")[:80]
        msg = "<p style='color:#2e9e5b'>Email updated.</p>"
    body = f"""<h1>My account</h1>{msg}
<p>Username: <b>{H(u['sub'])}</b></p>
<p>Your API key: <code id="key">loading…</code></p>
<h3>Change email</h3>
<form method="post"><input name="email" value="{H(USERS[u['sub']]['email'])}" size="30">
<input type="hidden" name="csrf" value="{csrf_for('u:' + u['sub'])}"> <button>update email</button></form>
<script>
fetch('/api/account', {{credentials:'include'}}).then(r => r.json()).then(j => {{ document.getElementById('key').textContent = j.apikey; }});
</script>"""
    return page("My account", body, u)

@app.route("/api/account")
def api_account():
    u = current_user()
    origin = request.headers.get("Origin")
    if not u:
        resp = make_response(json.dumps({"error": "not logged in"}), 401)
    else:
        d = USERS[u["sub"]]
        resp = make_response(json.dumps({"username": u["sub"], "email": d["email"], "apikey": d["apikey"]}))
    resp.headers["Content-Type"] = "application/json"
    if origin:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Access-Control-Allow-Credentials"] = "true"
    return resp

@app.route("/admin")
def admin():
    u = current_user()
    if not u or u.get("role") != "santa":
        return make_response(page("Admins only", "<h1>🎅 Admins only</h1><p>Santa's workshop. Elves wait outside.</p>"), 401)
    lines = "".join(f"<li>{H(k)} · {H(v['email'])}</li>" for k, v in USERS.items())
    return page("Workshop", f"<h1>🎅 Santa's workshop</h1><p>Welcome, boss.</p><ul>{lines}</ul>", u)

@app.route("/contact", methods=["GET", "POST"])
def contact():
    vid = request.cookies.get("visitor") or secrets.token_hex(8)
    tok = csrf_for("v:" + vid)
    msg = ""
    if request.method == "POST":
        if request.form.get("csrf") != tok:
            return make_response("Invalid CSRF token", 400)
        msg = f"<p style='color:#2e9e5b'>Thanks, {H(request.form.get('name', ''))}! Pip will read your letter.</p>"
    body = f"""<h1>Write to Pip</h1>{msg}<form method="post">
<p><input name="name" placeholder="your name"></p><p><textarea name="message" rows="4" cols="40" placeholder="dear Pip…"></textarea></p>
<input type="hidden" name="csrf" value="{tok}"><button>send letter</button></form>"""
    r = make_response(page("Contact", body))
    r.set_cookie("visitor", vid, httponly=True, samesite="Lax")
    return r

if __name__ == "__main__":
    print(f"\n  🎁 Pip's Toy Emporium is open: http://127.0.0.1:{PORT}  (Ctrl+C to close the shop)\n")
    app.run(host="127.0.0.1", port=PORT, debug=False)
