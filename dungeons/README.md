# 🏰 Winter of Payloads — Dungeons

The advent calendar runs entirely in your browser. These **dungeons** are the optional
hands-on half: small web apps you run on your own machine and attack through
[Burp Suite](https://portswigger.net/burp), exactly like a PortSwigger Academy lab.

> ### ⚠️ These are *intentionally vulnerable* training targets
> They are built to be hacked. **Run them only on your own machine, and never deploy them
> or expose them to a network or the internet.** Each app binds to `127.0.0.1` (localhost)
> on purpose — keep it that way.
>
> They are also deliberately *safe to run*: in-memory SQLite (no real database), a fake
> in-memory filesystem (they never touch your real disk), no shell, and no outbound network
> calls. Nothing you send gets executed as code.

## Run one

You need Python 3 and Flask.

```bash
cd dungeon-1-toy-emporium        # or dungeon-2-staff-portal, or dungeon-3-dispatch
pip install flask                # or: pip install -r ../requirements.txt
python3 app.py
```

Then point your browser — proxied through Burp — at the address it prints:

| Dungeon | URL | Shape | Login |
|---|---|---|---|
| **I · Pip's Toy Emporium** | `http://127.0.0.1:5010` | Recon — map every bug | `wiener:peter` |
| **II · North Pole Staff Portal** | `http://127.0.0.1:5011` | A 2-step chain: foothold → privesc | *start logged out* |
| **III · North Pole Dispatch** | `http://127.0.0.1:5012` | A 3-step chain: foothold → privesc → **exfil** | *start logged out* |

A virtual environment keeps things tidy if you prefer:

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install flask
```

## Playing fair

The challenge briefings live **in the game** (the 🏰 DUNGEONS panel), not here.

Each `app.py` is the **answer key** — it's commented with every planted bug. Don't open it
until you've worked the dungeon, or you'll spoil it for yourself.

Dungeon I is pure recon: find and classify everything, write your list *before* you reach
for any notes. Dungeon II is a real chain — get in as a normal user, then escalate. Dungeon III
is the full exam shape — foothold, then privilege escalation, then exfiltrate the data off an
internal box the app can reach and you can't.
