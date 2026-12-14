#!/usr/bin/env python3
"""
WINTER OF PAYLOADS: Dungeon II, "North Pole Staff Portal"

    pip install flask
    python3 app.py
    http://127.0.0.1:5011      (proxy through Burp)

  A two-step chain: foothold -> privesc. You start LOGGED OUT.
  The briefing lives in the game (DUNGEONS panel), not here.

  ####################################################################
  #  WARNING: THIS FILE IS THE ANSWER KEY.                           #
  #  Close it now if you haven't played the dungeon yet.             #
  ####################################################################

Safety (safe to run locally):
  - binds to 127.0.0.1 only
  - in-memory SQLite seeded with fake staff records; nothing real
  - nothing executes user input: no shell, no network, no real filesystem
  - this is a training target, the same shape as a PortSwigger Academy lab
"""

import base64
import hashlib
import hmac
import html as html_mod
import json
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
PORT = 5011

# -- fake world ----------------------------------------------------------------

# The signing key stays in code, NOT in the database. (A dumpable signing key
# would let you forge an admin token without logging in and skip step one.)
JWT_SECRET = b"the-sleigh-flies-at-midnight"

# Columns the profile-update endpoint will happily write to. role IS in here,
# and nothing stops you sending it -> that is the privesc. (A safe version
# would only ever accept {"email"}.)
WRITABLE = {"email", "display_name", "role", "dept"}

DB = sqlite3.connect(":memory:", check_same_thread=False)
DB.executescript("""
CREATE TABLE staff (
  id INTEGER, username TEXT, password TEXT, role TEXT,
  dept TEXT, email TEXT, display_name TEXT, listed INTEGER
);
INSERT INTO staff VALUES
 (1,'holly','HollyB3rr13s!','elf','workshop','holly@north-pole.local','Holly Berry',1),
 (2,'buddy','cotton-headed-ninny','elf','wrapping','buddy@north-pole.local','Buddy',1),
 (3,'bernard','head-elf-sabbatical','foreman','workshop','bernard@north-pole.local','Bernard',1),
 (4,'noelle','jingle.all.the.way','elf','dispatch','noelle@north-pole.local','Noelle',1),
 (5,'jingle','platform-team-4-life','elf','platform','jingle@north-pole.local','Jingle',0);

CREATE TABLE settings (name TEXT, value TEXT);
INSERT INTO settings VALUES
 ('site_title','North Pole Staff Portal'),
 ('season','2026'),
 ('support_contact','jingle@north-pole.local'),
 ('maintenance_window','Dec 24, 23:00-23:05 (do not deploy)');
""")

# -- helpers -------------------------------------------------------------------

def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

def b64u_dec(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def make_jwt(username):
    row = DB.execute("SELECT role FROM staff WHERE username=?", (username,)).fetchone()
    role = row[0] if row else "elf"
    h = b64u(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    p = b64u(json.dumps({"sub": username, "role": role, "iat": int(time.time())},
                        separators=(",", ":")).encode())
    sig = b64u(hmac.new(JWT_SECRET, f"{h}.{p}".encode(), hashlib.sha256).digest())
    return f"{h}.{p}.{sig}"

def current_user():
    """Returns the username from a validly-signed session cookie, or None."""
    tok = request.cookies.get("session", "")
    try:
        h, p, sig = tok.split(".")
        if json.loads(b64u_dec(h)).get("alg") != "HS256":
            return None
        good = b64u(hmac.new(JWT_SECRET, f"{h}.{p}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(good, sig):
            return None
        sub = json.loads(b64u_dec(p)).get("sub")
        if DB.execute("SELECT 1 FROM staff WHERE username=?", (sub,)).fetchone():
            return sub
    except Exception:
        return None
    return None

def role_of(username):
    row = DB.execute("SELECT role FROM staff WHERE username=?", (username,)).fetchone()
    return row[0] if row else None

CSS = """
body{margin:0;font-family:Georgia,serif;background:#eef4fb;color:#13203a}
header{background:#1e4f9a;color:#fff;padding:14px 24px;display:flex;gap:18px;align-items:center}
header a{color:#fff;text-decoration:none;font-family:monospace}
header .logo{font-size:20px;font-weight:bold;margin-right:auto}
main{max-width:860px;margin:24px auto;padding:0 18px}
table{border-collapse:collapse;width:100%;background:#fff}
th,td{border:1px solid #cdd9ec;padding:8px 10px;text-align:left}
th{background:#dbe7f7}
input,textarea,button,select{font:inherit;padding:6px}
button{background:#1e4f9a;color:#fff;border:0;border-radius:4px;cursor:pointer}
footer{text-align:center;color:#7d8aa3;font-size:13px;margin:40px 0}
pre{background:#fff;border:1px solid #cdd9ec;padding:10px;overflow:auto}
.card{background:#fff;border:1px solid #cdd9ec;border-radius:6px;padding:14px;margin:12px 0}
.win{background:#0d1030;color:#f4c542;border:3px solid #f4c542;border-radius:8px;padding:18px}
"""

def page(title, body):
    u = current_user()
    nav = (f'<a href="/my-account">my account ({H(u)})</a><a href="/logout">log out</a>'
           if u else '<a href="/login">log in</a>')
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{H(title)} | North Pole Staff Portal</title><style>{CSS}</style></head><body>
<header><span class="logo">&#10052; North Pole Staff Portal</span>
<a href="/">home</a><a href="/directory">directory</a>{nav}</header>
<main>{body}</main>
<footer>North Pole Operations &middot; internal use only &middot; v2.1.0</footer>
</body></html>"""

# -- routes --------------------------------------------------------------------

@app.route("/")
def home():
    body = """
<!-- TODO(jingle): the old /internal dashboard is locked down now. good. -->
<h1>Welcome, North Pole staff</h1>
<p>This is the internal portal for workshop, wrapping, dispatch and platform teams.</p>
<p>Use the <a href="/directory">staff directory</a> to look up a colleague, or
<a href="/login">log in</a> to see your account.</p>
<p><em>Workshop admin tools have moved to <a href="/workshop">/workshop</a>.</em></p>"""
    return page("Home", body)

@app.route("/directory")
def directory():
    # Look up staff by department. The department value is concatenated straight
    # into the SQL -> this is the injectable sink (UNION-able; errors surface).
    dept = request.args.get("dept", "workshop")
    q = ("SELECT display_name, role, email FROM staff "
         "WHERE listed = 1 AND dept = '" + dept + "'")
    try:
        rows = DB.execute(q).fetchall()
    except sqlite3.Error as e:
        return make_response(
            "<h1>500 Internal Server Error</h1><pre>Traceback (most recent call last):\n"
            "  File \"portal.py\", line 142, in directory\n"
            "    rows = DB.execute(q).fetchone()\n"
            f"sqlite3.{type(e).__name__}: {H(str(e))}</pre>", 500)
    cells = "".join(
        f"<tr><td>{H(str(a))}</td><td>{H(str(b))}</td><td>{H(str(c))}</td></tr>"
        for a, b, c in rows)
    body = f"""
<h1>Staff directory</h1>
<form><label>Department:
<select name="dept" onchange="this.form.submit()">
<option>workshop</option><option>wrapping</option><option>dispatch</option><option>platform</option>
</select></label> <button>look up</button></form>
<table><tr><th>Name</th><th>Role</th><th>Email</th></tr>{cells}</table>
<p>{len(rows)} result(s).</p>"""
    return page("Directory", body)

@app.route("/login", methods=["GET", "POST"])
def login():
    err = ""
    if request.method == "POST":
        u = request.form.get("username", "")
        p = request.form.get("password", "")
        # Parameterized on purpose: the login is NOT the way in.
        row = DB.execute("SELECT username FROM staff WHERE username=? AND password=?", (u, p)).fetchone()
        if row:
            r = redirect("/my-account")
            r.set_cookie("session", make_jwt(row[0]), httponly=True, samesite="Lax")
            return r
        err = "<p style='color:#b02a3e'>Invalid username or password.</p>"
    body = f"""<h1>Log in</h1>{err}<form method="post">
<p><input name="username" placeholder="username"></p>
<p><input name="password" type="password" placeholder="password"></p>
<button>log in</button></form>
<p style="color:#7d8aa3;font-size:13px">Staff accounts only. Lost your password? Ask Jingle.</p>"""
    return page("Log in", body)

@app.route("/logout")
def logout():
    r = redirect("/")
    r.delete_cookie("session")
    return r

@app.route("/my-account")
def my_account():
    u = current_user()
    if not u:
        return redirect("/login")
    row = DB.execute(
        "SELECT username, role, dept, email, display_name FROM staff WHERE username=?", (u,)).fetchone()
    un, role, dept, email, dn = row
    body = f"""<h1>My account</h1>
<div class="card">
<p>Username: <b>{H(un)}</b></p>
<p>Display name: <b>{H(dn)}</b></p>
<p>Department: <b>{H(dept)}</b></p>
<p>Role: <b>{H(role)}</b></p>
</div>
<h3>Update profile</h3>
<p>Edit your details. The form sends JSON to <code>POST /api/profile</code>.</p>
<form id="prof"><p><input id="email" value="{H(email)}" size="34"></p>
<button type="submit">save</button> <span id="msg"></span></form>
<script>
document.getElementById('prof').onsubmit = async (e) => {{
  e.preventDefault();
  const r = await fetch('/api/profile', {{
    method:'POST', headers:{{'Content-Type':'application/json'}}, credentials:'include',
    body: JSON.stringify({{ email: document.getElementById('email').value }})
  }});
  document.getElementById('msg').textContent = (await r.json()).message || 'saved';
}};
</script>
<p style="margin-top:20px"><a href="/workshop">workshop admin &rarr;</a></p>"""
    return page("My account", body)

@app.route("/api/profile", methods=["GET", "POST"])
def api_profile():
    u = current_user()
    if not u:
        return make_response(json.dumps({"error": "not logged in"}), 401,
                             {"Content-Type": "application/json"})
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        applied = []
        # Mass assignment: every writable key the client sends is applied,
        # with no check that 'role' should not be user-controlled.
        for k, v in data.items():
            if k in WRITABLE:
                DB.execute(f"UPDATE staff SET {k}=? WHERE username=?", (str(v), u))
                applied.append(k)
        DB.commit()
        resp = make_response(json.dumps({"message": "Profile updated.", "updated": applied}))
        resp.headers["Content-Type"] = "application/json"
        # Refresh the session so a role change takes effect immediately.
        resp.set_cookie("session", make_jwt(u), httponly=True, samesite="Lax")
        return resp
    row = DB.execute(
        "SELECT username, role, dept, email, display_name FROM staff WHERE username=?", (u,)).fetchone()
    body = {"username": row[0], "role": row[1], "dept": row[2], "email": row[3], "display_name": row[4]}
    return make_response(json.dumps(body), 200, {"Content-Type": "application/json"})

@app.route("/workshop")
def workshop():
    u = current_user()
    if not u:
        return make_response(page("Log in required",
            "<h1>Workshop admin</h1><p>You need to log in first.</p>"), 401)
    if role_of(u) != "santa":
        return make_response(page("Elves wait outside",
            "<h1>&#127877; Workshop admin</h1>"
            "<p>Restricted area. This page requires <b>role: santa</b>.</p>"
            f"<p>You are signed in as <b>{H(u)}</b> (role: <b>{H(role_of(u))}</b>).</p>"), 401)
    manifest = DB.execute("SELECT display_name, role, dept FROM staff").fetchall()
    rows = "".join(f"<tr><td>{H(a)}</td><td>{H(b)}</td><td>{H(c)}</td></tr>" for a, b, c in manifest)
    body = f"""
<div class="win">
<h1>&#127881; CHAIN COMPLETE &mdash; you're in the workshop</h1>
<p>Foothold &rarr; privesc. You logged in as a normal elf, then made yourself
<b>santa</b> on an endpoint that never should have let you.</p>
<p><b>Operation Naughty List</b> and the full roster are now yours to read.
In the real exam this is where the <em>exfil</em> leg begins &mdash; that's Dungeon III.</p>
</div>
<h3>Full staff roster (admin view)</h3>
<table><tr><th>Name</th><th>Role</th><th>Dept</th></tr>{rows}</table>
<p>&#127876; A clean two-bug chain — foothold into privesc. Pour yourself some cocoa.</p>"""
    return page("Workshop", body)

@app.route("/robots.txt")
def robots():
    return make_response("User-agent: *\nDisallow: /internal/\n", 200, {"Content-Type": "text/plain"})

@app.route("/internal/")
@app.route("/internal")
def internal():
    # Decoy: this one is actually locked down. A point for NOT flagging it.
    return make_response(page("Forbidden",
        "<h1>403 Forbidden</h1><p>The old internal dashboard is retired and access-controlled.</p>"), 403)

if __name__ == "__main__":
    print(f"\n  ❄ North Pole Staff Portal is up: http://127.0.0.1:{PORT}  (Ctrl+C to stop)\n")
    app.run(host="127.0.0.1", port=PORT, debug=False)
