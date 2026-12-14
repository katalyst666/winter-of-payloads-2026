<div align="center">

# ❄️ Winter of Payloads ❄️

**a cosy lil' advent calendar that teaches you to break websites** 🎀🔪

*24 doors · 24 bugs · one extremely grumpy boss named **NULLBYTE***

### ✨ [ ▶ play it live ](https://katalyst666.github.io/winter-of-payloads-2026/) ✨

<sub>no install · no account · no server · no take-backs</sub>

</div>

---

Behind every door: a tiny web-security puzzle you solve *right in your browser*. no setup, no
homework, no sign-up wall demanding your soul. it's web hacking, but make it ~soft~. mittens on. 🧤

*(or crack open `index.html` yourself — it's one self-contained file. no wires, no cloud, no gremlins.)*

## 🎁 what's behind the doors

- **24 doors**, one bite-sized appsec class each — SSRF, XXE, CORS, CSRF, cache deception, OAuth,
  SSTI, path traversal… basically the whole naughty list. the cold ones won't *tell* you the bug —
  **you** spot the class first, then make the move. (yes, like the real exam. suffer, but cutely. 🫠)
- **side quests** — 📜 *lore scrolls* (fix the broken payload) and 🧰 *treasure chests* (little
  3-step breaches for when you're feeling brave / unhinged).
- **a boss, a couple of secrets, and a plot** that is, frankly, more lore than a December hobby
  project has any business having. ✨ you're welcome. ✨

soft enough for your very first bug, spiky enough to keep a pentester nibbling. the topics shadow the
[PortSwigger Web Security Academy](https://portswigger.net/web-security), so it moonlights as sneaky
revision. 🤫 don't tell anyone it's educational.

## 🔒 safe by design (we're *security* people, c'mon)

pure client-side HTML/CSS/JS. **no backend, no database, no cookies.** your progress curls up in
*your own* browser's `localStorage` and never once leaves your machine.

the *one* thing that phones home is a **privacy-respecting visit counter**
([GoatCounter](https://www.goatcounter.com/)) — aggregate hits only (page, referrer, rough region),
**no cookies, no personal data, no creepy cross-site stalking, and it obeys Do Not Track.** that's
the entire list. pinky promise. 🤙

<sub>(and yes — we read the page before trusting it. so should you. that's literally the whole bit.)</sub>

## 🏰 dungeons (for when clicking just isn't violent enough)

some doors swing open into **dungeons** — teeny *intentionally broken* Flask apps you run locally and
maul through Burp, exactly like a real Academy lab. they live in [`dungeons/`](dungeons/).

```bash
cd dungeons/dungeon-1-toy-emporium
pip install flask
python3 app.py          # then aim Burp at http://127.0.0.1:5010 and go feral 🐉
```

> ⚠️ these are **built to be hacked.** run them on your *own machine only* — never deploy them, never
> stick them on a network, never let them make eye contact with the internet. (in-memory DB, fake
> filesystem, nothing executes your input… but still. behave.)

full setup + which-bug-lurks-where in [`dungeons/README.md`](dungeons/README.md).

## 🧹 start over

wanna wipe the slate? clear the page's `localStorage` (DevTools → Application → Local Storage), or
just yell `wop.reset()` into the console and pretend none of it happened.

## 📜 licence

MIT — see [`LICENSE`](LICENSE). take it, remix it, teach a friend, be a menace (responsibly). ❤️

---

<div align="center"><sub>made with ❄️, too much cocoa, and a <strong>deep</strong> and <strong>abiding</strong> contempt for input validation</sub></div>
