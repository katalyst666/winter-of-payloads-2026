# ❄️ Winter of Payloads

A cosy **web-security advent calendar** — 24 doors, one bite-sized appsec lesson behind each,
plus side-quest puzzles, a little plot, and a boss called NULLBYTE. Runs entirely in your
browser. Nothing to install, no account, no server.

**▶️ Play it live:** <https://katalyst666.github.io/winter-of-payloads-2026/>
(or just open `index.html` in any modern browser — it's one self-contained file).

## What's inside

- **24 doors** — each a short, self-contained puzzle on a real web-security class
  (SSRF, XXE, CORS, CSRF, cache deception, OAuth, SSTI, path traversal, and more).
  Cold doors name no technique up front — you recognise the class first, then make the move.
- **Side quests** — lore scrolls (fix-the-broken-payload) and treasure chests (3-step breaches).
- **A boss fight, a secret or two, and a Christmas-morning send-off.**

It's pitched at people learning web application security — friendly for beginners, with enough
teeth to be fun for practitioners. The security topics mirror the kind of material covered by the
[PortSwigger Web Security Academy](https://portswigger.net/web-security).

## Safe by design

Pure client-side HTML/CSS/JS. **No backend, no database, no cookies.** Your game progress is saved
only in your own browser's `localStorage` and never leaves your device.

The one exception is a **privacy-respecting visit counter**
([GoatCounter](https://www.goatcounter.com/)): aggregate page hits only (path, referrer, rough
region) — **no cookies, no personal data, no cross-site tracking, and it honours Do Not Track.**
Nothing else phones home.

## Companion labs (optional, not bundled)

A few doors reference local "dungeon" labs — small Flask apps you run yourself and probe through
Burp Suite. Those apps aren't included in this hosted calendar; the in-game briefings are the
challenge if you'd like to build or self-host your own.

## Reset your progress

Clear the page's `localStorage` (DevTools → Application → Local Storage), or run `wop.reset()` in
the console if available.

## Licence

See `LICENSE`.
