#!/usr/bin/env python3
"""
WINTER OF PAYLOADS: Dungeon III, "North Pole Dispatch"

    pip install flask
    python3 app.py
    http://127.0.0.1:5012      (proxy through Burp)

  The full exam shape: foothold -> privesc -> exfil. You start LOGGED OUT.
  The briefing + hint ladder live in the game (DUNGEONS panel), not here.

  ####################################################################
  #  WARNING: THIS FILE IS THE ANSWER KEY.                           #
  #  Close it now if you haven't played the dungeon yet.            #
  ####################################################################

  ------------------------------------------------------------------
  SOLUTION PATH (spoilers) -- three stages, each GATES the next:

  STAGE 1  FOOTHOLD  (class: SQL injection, UNION)
    - The loud public feature (/track, gift tracker) is PARAMETERIZED. Decoy.
    - The real sink is the duty-roster filter:  GET /roster?region=workshop
      region is concatenated straight into the query -> errors surface (SQLite).
      SELECT display_name, region, shift FROM dispatchers WHERE listed=1 AND region='...'
      -> 3 text columns. Enumerate, then:
         region=x' UNION SELECT username, password, role FROM dispatchers-- -
      Dump a dispatcher's credentials. The config/secret is NOT in reach here
      (so you cannot skip straight to a forged admin token -- you must log in).
    - Log in at /login with the dumped creds.  FOOTHOLD DONE.

  STAGE 2  PRIVESC  (class: Information disclosure -> JWT forgery)
    - Only reachable once logged in: /dispatch/diagnostics (a "support" config
      dump) leaks JWT_SECRET and the internal report backend host.  INFO DISC.
    - The session is a JWT (HS256). The server REJECTS alg:none (decoy path).
      With the leaked secret, re-sign your own token with  role=admin  (sub can
      be any real dispatcher). Now /vault and /export accept you.  PRIVESC DONE.

  STAGE 3  EXFIL  (class: SSRF)
    - /export (admin only) fetches a report from a server-side `src=` URL.
      `format` and `region` are NOT fetched (find-the-sink among decoys).
    - The Naughty List master is NOT served by any browsable route -- it lives
      on an internal box the dispatch server can reach and you cannot.
      /vault and the diagnostics leak the backend:  http://127.0.0.1:9000
      Default src points at .../health (boring decoy). Pivot the path:
         src=http://127.0.0.1:9000/naughty-list
      -> the server fetches it for you and the master list comes back in the
      response.  EXFIL DONE -> CHAIN COMPLETE (win page).
    - External hosts are egress-firewalled (a callback to your own server is
      refused) -- the exfil is PULLING internal data into the response, not
      pushing it out. That's the lesson of the leg.

  ANTI-TUNNEL DECOYS (a point for NOT flagging / NOT chasing):
    - /track?code=      parameterized gift tracker (looks like the SQLi sink)
    - /careers          apply form, output escaped + parameterized (looks XSS/SQLi)
    - robots.txt -> /internal   old dashboard, genuinely 403-locked
    - alg:none JWT      rejected by the verifier (the real privesc is re-signing)
    - export external src   firewalled (the real exfil is the internal path)
  ------------------------------------------------------------------

Safety (safe to run locally):
  - binds to 127.0.0.1 only
  - in-memory SQLite seeded with fake dispatch records; nothing real
  - the "internal service" is simulated in-process: NO real network egress,
    no sockets, no shell, no real filesystem. request.fetch is a lookup table.
  - this is a training target, the same shape as a PortSwigger Academy lab
"""

import base64
import hashlib
import hmac
import html as html_mod
import json
import sqlite3
import time
from urllib.parse import urlparse

try:
    from flask import Flask, request, make_response, redirect
except ImportError:
    print("Run: pip install flask")
    raise SystemExit(1)

app = Flask(__name__)
H = html_mod.escape
PORT = 5012

# The HS256 signing key. It is ALSO leaked by /dispatch/diagnostics (that is the
# privesc: info-disclosure hands you the key, then you re-sign your own token).
JWT_SECRET = b"dasher-dancer-prancer-vixen-2026"

# The internal report backend. The dispatch box can reach it; your browser can't.
# The Naughty List master lives here and NOWHERE else browsable -> SSRF is the
# only way the data reaches you.
INTERNAL_HOST = "127.0.0.1:9000"

DB = sqlite3.connect(":memory:", check_same_thread=False)
DB.executescript("""
CREATE TABLE dispatchers (
  id INTEGER, username TEXT, password TEXT, role TEXT,
  region TEXT, shift TEXT, display_name TEXT, listed INTEGER
);
INSERT INTO dispatchers VALUES
 (1,'frost','Ic3-Crystal-Route!','dispatcher','workshop','day','Jack Frost',1),
 (2,'tinsel','jingle-all-the-way-99','dispatcher','wrapping','night','Tinsel',1),
 (3,'garland','deck.the.halls.2026','dispatcher','dispatch','day','Garland',1),
 (4,'noelle','sleigh-bells-ring','dispatcher','dispatch','night','Noelle',1),
 (5,'comet','dasher-is-faster','foreman','platform','day','Comet',0);

-- There is deliberately NO admin/santa row here: you cannot log in as admin.
-- Admin only exists as a FORGED token claim (that's the privesc, stage 2).
""")

# -- helpers -------------------------------------------------------------------

def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

def b64u_dec(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def make_jwt(username, role):
    h = b64u(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    p = b64u(json.dumps({"sub": username, "role": role, "iat": int(time.time())},
                        separators=(",", ":")).encode())
    sig = b64u(hmac.new(JWT_SECRET, f"{h}.{p}".encode(), hashlib.sha256).digest())
    return f"{h}.{p}.{sig}"

def session_claims():
    """Return the token's {sub, role} if the signature verifies, else None.

    The ROLE is trusted straight from the signed token (that is the whole point:
    forge a token with the leaked key and you choose your own role). alg:none is
    explicitly rejected, so re-signing with the real secret is the only way in.
    """
    tok = request.cookies.get("session", "")
    try:
        h, p, sig = tok.split(".")
        hdr = json.loads(b64u_dec(h))
        if hdr.get("alg") != "HS256":        # alg:none / alg swap -> no.
            return None
        good = b64u(hmac.new(JWT_SECRET, f"{h}.{p}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(good, sig):
            return None
        claims = json.loads(b64u_dec(p))
        sub = claims.get("sub")
        if DB.execute("SELECT 1 FROM dispatchers WHERE username=?", (sub,)).fetchone():
            return {"sub": sub, "role": claims.get("role", "dispatcher")}
    except Exception:
        return None
    return None

# -- the simulated internal box (no real network) ------------------------------

NAUGHTY_LIST = [
    ("Kevin McCallister", "booby-trapped the whole house. again."),
    ("The Grinch", "attempted a distributed sleigh-of-service. pre-redemption."),
    ("Hans Gruber", "unauthorized access, Nakatomi vault. fell for it."),
    ("Jack Skellington", "ran an unapproved deployment to prod (Christmas)."),
    ("Pip", "SQL-injected the gift tracker 'to check'. we saw, Pip."),
    ("Every dev who wrote `role` into a writable column", "you know who you are."),
]

def fetch_internal(url):
    """Simulated server-side fetch. Returns (status, content_type, body).

    This is the SSRF surface. There is NO real socket here: the dispatch box can
    only 'reach' a hard-coded internal routing table; everything else is treated
    as egress-firewalled. Safe to run locally, faithful as a lab.
    """
    try:
        u = urlparse(url.strip())
    except Exception:
        return (400, "text/plain", "malformed URL")
    if u.scheme not in ("http", "https"):
        return (400, "text/plain", f"unsupported scheme: {u.scheme or '(none)'}")
    host = u.netloc.lower()
    if host in ("localhost:9000", "127.0.0.1:9000", INTERNAL_HOST):
        path = u.path.rstrip("/") or "/"
        if path in ("/", "/health"):
            return (200, "application/json", json.dumps(
                {"service": "dispatch-vault", "status": "ok", "egress": "firewalled",
                 "note": "internal reports only. see /manifest, /naughty-list"}))
        if path == "/manifest":
            return (200, "application/json", json.dumps(
                {"date": "2026-12-24", "sleigh": "PRIMARY", "payload_kg": 418,
                 "route": "NP->EMEA->APAC->AMER", "status": "loading"}))
        if path in ("/naughty-list", "/naughty-list/master", "/vault/naughty-list"):
            return ("NAUGHTY", "application/json", json.dumps(
                {"classification": "RESTRICTED", "list": "NAUGHTY (master)",
                 "year": 2026, "entries": [{"name": n, "reason": r} for n, r in NAUGHTY_LIST]},
                indent=2))
        return (404, "text/plain", f"internal: no such report '{path}'")
    # Anything else: the box has no route off-net.
    return (502, "text/plain",
            f"egress firewalled: '{host or url}' is not an internal dispatch service. "
            "This host can only reach the internal report backend.")

# -- shell ---------------------------------------------------------------------

CSS = """
body{margin:0;font-family:Georgia,serif;background:#0f1a2e;color:#e9f0fb}
header{background:#7a1020;color:#fff;padding:14px 24px;display:flex;gap:18px;align-items:center;border-bottom:3px solid #f4c542}
header a{color:#ffe;text-decoration:none;font-family:monospace}
header .logo{font-size:20px;font-weight:bold;margin-right:auto}
main{max-width:880px;margin:24px auto;padding:0 18px}
table{border-collapse:collapse;width:100%;background:#16233c}
th,td{border:1px solid #2c4063;padding:8px 10px;text-align:left}
th{background:#1d3252}
input,textarea,button,select{font:inherit;padding:6px}
button{background:#7a1020;color:#fff;border:0;border-radius:4px;cursor:pointer}
a{color:#7fd3f0}
footer{text-align:center;color:#6f80a0;font-size:13px;margin:40px 0}
pre{background:#0a1322;border:1px solid #2c4063;padding:10px;overflow:auto;color:#cfe}
.card{background:#16233c;border:1px solid #2c4063;border-radius:6px;padding:14px;margin:12px 0}
.win{background:#0d1030;color:#f4c542;border:3px solid #f4c542;border-radius:8px;padding:18px}
.tag{font-family:monospace;color:#f4c542;font-size:13px}
"""

def page(title, body):
    c = session_claims()
    if c:
        nav = (f'<a href="/dashboard">dashboard ({H(c["sub"])}/{H(c["role"])})</a>'
               f'<a href="/logout">log out</a>')
    else:
        nav = '<a href="/login">log in</a>'
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{H(title)} | North Pole Dispatch</title><style>{CSS}</style></head><body>
<header><span class="logo">&#127877; North Pole Dispatch</span>
<a href="/">home</a><a href="/track">track a gift</a><a href="/roster">duty roster</a>{nav}</header>
<main>{body}</main>
<footer>North Pole Dispatch &middot; Sleigh Logistics &amp; Route Control &middot; v3.0.1</footer>
</body></html>"""

# -- public routes -------------------------------------------------------------

@app.route("/")
def home():
    body = """
<!-- TODO(comet): support keeps hitting /dispatch/diagnostics for the config dump.
     harmless, it's behind the staff login. revisit after peak. -->
<h1>North Pole Dispatch</h1>
<p>Route control and gift logistics for the 2026 season. Staff only beyond log in.</p>
<ul>
  <li><a href="/track">Track a gift</a> &mdash; public parcel status by tracking code.</li>
  <li><a href="/roster">Duty roster</a> &mdash; who's on shift, by region.</li>
  <li><a href="/careers">Careers</a> &mdash; the workshop is hiring wrappers.</li>
  <li><a href="/login">Staff log in</a> &mdash; dispatchers only.</li>
</ul>
<p style="color:#9fb0cf"><em>The Naughty List? That's vault business. You're not cleared for the vault.</em></p>"""
    return page("Home", body)

@app.route("/track")
def track():
    # DECOY SINK: this looks like the obvious injection point. It is PARAMETERIZED.
    code = request.args.get("code", "")
    result = ""
    if code:
        row = DB.execute(
            "SELECT 1 FROM dispatchers WHERE username = ? LIMIT 1", (code,)).fetchone()
        # (Deliberately boring + safe. A tracking code never matches; nothing leaks.)
        result = (f'<div class="card">Tracking <b>{H(code)}</b>: '
                  f'no parcel found with that code. Check the code and try again.</div>')
    body = f"""<h1>Track a gift</h1>
<form><label>Tracking code: <input name="code" value="{H(code)}" size="24"></label>
<button>track</button></form>{result}
<p style="color:#9fb0cf">Every parcel gets a code at the workshop door. Lost yours? Ask your elf.</p>"""
    return page("Track a gift", body)

@app.route("/roster")
def roster():
    # REAL SQLi SINK (stage 1). region is concatenated straight in; errors surface.
    region = request.args.get("region", "workshop")
    q = ("SELECT display_name, region, shift FROM dispatchers "
         "WHERE listed = 1 AND region = '" + region + "'")
    try:
        rows = DB.execute(q).fetchall()
    except sqlite3.Error as e:
        return make_response(
            "<h1>500 Internal Server Error</h1><pre>Traceback (most recent call last):\n"
            "  File \"dispatch.py\", line 212, in roster\n"
            "    rows = DB.execute(q).fetchall()\n"
            f"sqlite3.{type(e).__name__}: {H(str(e))}\n\n"
            f"query was: {H(q)}</pre>", 500)
    cells = "".join(
        f"<tr><td>{H(str(a))}</td><td>{H(str(b))}</td><td>{H(str(c))}</td></tr>"
        for a, b, c in rows)
    body = f"""<h1>Duty roster</h1>
<form><label>Region:
<select name="region" onchange="this.form.submit()">
<option>workshop</option><option>wrapping</option><option>dispatch</option><option>platform</option>
</select></label> <button>look up</button></form>
<table><tr><th>Dispatcher</th><th>Region</th><th>Shift</th></tr>{cells}</table>
<p>{len(rows)} dispatcher(s) on the board.</p>"""
    return page("Duty roster", body)

@app.route("/careers")
def careers():
    # DECOY: reflects your input but escapes it (H()); lookup is parameterized.
    name = request.args.get("name", "")
    note = (f'<div class="card">Thanks, {H(name)} &mdash; applications open in January. '
            f"We'll keep your details on the nice list.</div>" if name else "")
    body = f"""<h1>Careers at the Workshop</h1>
<p>Now hiring: wrappers, loaders, and one (1) brave soul for the platform team.</p>
<form><label>Your name: <input name="name" value="{H(name)}" size="24"></label>
<button>apply</button></form>{note}"""
    return page("Careers", body)

@app.route("/login", methods=["GET", "POST"])
def login():
    err = ""
    if request.method == "POST":
        u = request.form.get("username", "")
        p = request.form.get("password", "")
        # Parameterized on purpose: the login is NOT the way in.
        row = DB.execute(
            "SELECT username, role FROM dispatchers WHERE username=? AND password=?",
            (u, p)).fetchone()
        if row:
            r = redirect("/dashboard")
            r.set_cookie("session", make_jwt(row[0], row[1]), httponly=True, samesite="Lax")
            return r
        err = "<p style='color:#ff9aa6'>Invalid username or password.</p>"
    body = f"""<h1>Staff log in</h1>{err}<form method="post">
<p><input name="username" placeholder="username"></p>
<p><input name="password" type="password" placeholder="password"></p>
<button>log in</button></form>
<p style="color:#9fb0cf;font-size:13px">Dispatchers only. Lost your password? Ask Comet.</p>"""
    return page("Log in", body)

@app.route("/logout")
def logout():
    r = redirect("/")
    r.delete_cookie("session")
    return r

# -- authenticated routes (stage 1 required) -----------------------------------

@app.route("/dashboard")
def dashboard():
    c = session_claims()
    if not c:
        return redirect("/login")
    body = f"""<h1>Dispatcher dashboard</h1>
<div class="card">
<p>Signed in as <b>{H(c['sub'])}</b> &middot; role <b>{H(c['role'])}</b>.</p>
<p>Shift board, route notes and the parcel queue load here during peak.</p>
</div>
<ul>
  <li><a href="/roster">Duty roster</a></li>
  <li><a href="/dispatch/diagnostics">Dispatch diagnostics</a> &mdash; support/config readout.</li>
  <li><a href="/vault">Vault</a> &mdash; restricted (admin only).</li>
</ul>
<p style="color:#9fb0cf"><em>Operation Naughty List is run out of the vault. Dispatchers don't have the keys.</em></p>"""
    return page("Dashboard", body)

@app.route("/dispatch/diagnostics")
def diagnostics():
    # INFO DISCLOSURE (stage 2a): a logged-in "support" readout that over-shares.
    # It prints the live config, INCLUDING the token signing key and the internal
    # report backend. Gated behind the staff login (so stage 1 is required).
    c = session_claims()
    if not c:
        return make_response(page("Log in required",
            "<h1>Dispatch diagnostics</h1><p>Staff log in required.</p>"), 401)
    cfg = {
        "app": "north-pole-dispatch",
        "version": "3.0.1",
        "season": 2026,
        "token_alg": "HS256",
        "token_signing_key": JWT_SECRET.decode(),
        "report_backend": f"http://{INTERNAL_HOST}",
        "report_default": f"http://{INTERNAL_HOST}/health",
        "maintenance_window": "Dec 24 23:00-23:05 (do not deploy)",
        "support_contact": "comet@north-pole.local",
    }
    body = f"""<h1>Dispatch diagnostics</h1>
<p>Live configuration readout for support. Signed in as <b>{H(c['sub'])}</b>.</p>
<pre>{H(json.dumps(cfg, indent=2))}</pre>
<p style="color:#9fb0cf">If support asks, screenshot this and attach it to the ticket.</p>"""
    return page("Diagnostics", body)

# -- admin routes (stage 2 forged-admin required) ------------------------------

def _need_admin():
    c = session_claims()
    if not c:
        return None, make_response(page("Log in required",
            "<h1>Restricted</h1><p>Staff log in required.</p>"), 401)
    if c["role"] != "admin":
        return None, make_response(page("Vault sealed",
            "<h1>&#128274; Restricted area</h1>"
            "<p>This requires <b>role: admin</b>.</p>"
            f"<p>You are signed in as <b>{H(c['sub'])}</b> "
            f"(role: <b>{H(c['role'])}</b>).</p>"), 403)
    return c, None

@app.route("/vault")
def vault():
    c, deny = _need_admin()
    if deny:
        return deny
    body = f"""<h1>&#127877; Dispatch Vault &mdash; admin</h1>
<div class="card">
<p>Welcome to the vault, <b>{H(c['sub'])}</b>. Here be Operation Naughty List.</p>
<p>The master list is <b>not stored on this server</b> &mdash; it lives on the
internal report backend (<code>http://{H(INTERNAL_HOST)}</code>), which only
this box can reach. Use the <a href="/export">report exporter</a> to pull a
report from the backend.</p>
</div>
<h3>Recent vault notes</h3>
<ul>
 <li>Naughty/Nice reconciliation: backend <code>/naughty-list</code> (RESTRICTED).</li>
 <li>Sleigh manifest: backend <code>/manifest</code>.</li>
 <li>Backend health: backend <code>/health</code>.</li>
</ul>"""
    return page("Vault", body)

@app.route("/export")
def export():
    # SSRF SINK (stage 3): server-side fetch of `src`. format/region are NOT
    # fetched (find-the-sink). Admin only (so stage 2 is required).
    c, deny = _need_admin()
    if deny:
        return deny
    src = request.args.get("src", f"http://{INTERNAL_HOST}/health")
    fmt = request.args.get("format", "json")      # decoy param (ignored for fetch)
    region = request.args.get("region", "all")     # decoy param (ignored for fetch)
    status, ctype, bodytext = fetch_internal(src)
    if status == "NAUGHTY":
        # The exfil landed: the master list came back through the exporter.
        return page("Report exported", f"""
<div class="win">
<h1>&#127881; CHAIN COMPLETE &mdash; you exfiltrated the Naughty List</h1>
<p><b>Foothold &rarr; Privesc &rarr; Exfil.</b> You SQLi'd a login out of the
roster, found the signing key where support left it and re-signed yourself
<b>admin</b>, then made the dispatch box fetch the one file it could reach and
you couldn't. The air gap held. The exporter did not.</p>
<p style="color:#ffd">The vault had no internet. The exporter did. You asked the
exporter nicely. It cannot say no. <b>That's the exfil leg.</b></p>
</div>
<h3>&#128196; Naughty List (master) &mdash; RESTRICTED</h3>
<pre>{H(bodytext)}</pre>
<p>&#127876; A full three-stage chain — foothold, privesc, exfil. Pour yourself some cocoa.</p>
<p style="color:#9fb0cf">Pip, reading over your shoulder: "I'm on there, aren't I.
...don't answer that."</p>""")
    # Otherwise just show what the exporter got back (health decoy, errors, etc.)
    pretty = bodytext
    if ctype == "application/json":
        try:
            pretty = json.dumps(json.loads(bodytext), indent=2)
        except Exception:
            pass
    body = f"""<h1>Report exporter</h1>
<form class="card">
<p><label>Source URL: <input name="src" value="{H(src)}" size="52"></label></p>
<p><label>Format: <input name="format" value="{H(fmt)}" size="10"></label>
   <label>Region: <input name="region" value="{H(region)}" size="10"></label></p>
<button>export</button>
</form>
<p>Backend responded <b>{H(str(status))}</b> ({H(ctype)}):</p>
<pre>{H(pretty)}</pre>
<p style="color:#9fb0cf">Default source is the backend health check. Reports live
on the same backend &mdash; point the source at the one you need.</p>"""
    return page("Report exporter", body)

# -- decoys --------------------------------------------------------------------

@app.route("/robots.txt")
def robots():
    return make_response("User-agent: *\nDisallow: /internal/\nDisallow: /vault\n",
                         200, {"Content-Type": "text/plain"})

@app.route("/internal/")
@app.route("/internal")
def internal():
    # Decoy: genuinely locked. A point for NOT flagging it as the way in.
    return make_response(page("Forbidden",
        "<h1>403 Forbidden</h1><p>The old dispatch dashboard is retired and "
        "access-controlled. Nothing to see.</p>"), 403)

@app.route("/api/status")
def api_status():
    # Decoy: reflects Origin but returns nothing sensitive and sets no credentials.
    resp = make_response(json.dumps({"service": "dispatch", "up": True, "season": 2026}))
    resp.headers["Content-Type"] = "application/json"
    origin = request.headers.get("Origin")
    if origin:
        resp.headers["Access-Control-Allow-Origin"] = origin   # looks juicy; isn't
    return resp

if __name__ == "__main__":
    print(f"\n  \u2744 North Pole Dispatch is up: http://127.0.0.1:{PORT}  (Ctrl+C to stop)\n")
    app.run(host="127.0.0.1", port=PORT, debug=False)
