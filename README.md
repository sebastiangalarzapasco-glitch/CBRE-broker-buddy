# Broker Buddy

AI co-pilot for a CBRE Capital Markets broker's meeting cycle: talk through a debrief, get the deal terms, tasks and stakeholder emails, review, then send.

Built by QuadFrog Consulting (TCU BIS Capstone, Team 1). All data is synthetic.

## How it is built

| Layer | What it does | Technology |
|---|---|---|
| 1 Capture | Voice to text | Browser dictation (Web Speech API), typed notes |
| 2 Intelligence | Reads the debrief, returns facts with exact quotes | Claude Sonnet 5.5 (most careful) or Claude Haiku 5.5 (fastest), forced structured output |
| 3 Checks and data | Verifies quotes, names and numbers; one record per deal; change log; dates and cap rates calculated in code | Python, SQLite |
| 4 Experience | Today view, deal brief, email review queue, team board, share link | Flask, HTML/CSS |

The rule: **the model proposes, code checks, a broker approves.**

## Run it on your laptop (Windows PowerShell)

```
git clone <repo-url>
cd broker-buddy
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```
Open http://localhost:8080. Without an API key it runs in **Sample mode**: the four sample debriefs work with recorded answers, clearly labelled.

Notes for Windows:
- Use `python -m pip`, not `pip`. Some TCU laptops block `pip.exe` (Application Control policy).
- Run each command on its own line.
- Mac: `source .venv/bin/activate` instead of the Activate.ps1 line, and `export NAME=value` instead of `$env:NAME="value"`.

For live mode, set your own key in your terminal before `python app.py` (never commit it, paste it into a chat or show it in a screenshot):
```
$env:ANTHROPIC_API_KEY="your-key"
```

### Demo mode (same setup as Client Update #2)

`run_demo.ps1` starts the app on Nov 4 at 1:40 PM with clean sample data, so the "In 20 min" reminder for the 2:00 PM PSA call appears:
```
.\run_demo.ps1
```
Or by hand:
```
$env:BB_TODAY="2026-11-04"; $env:BB_NOW="2026-11-04T13:40"; $env:BB_RESET_ON_START="1"
python app.py
```

## Dictation (the mic button)

The mic records on the phone, then turns the recording into text. It works the same in **Safari, Chrome and the iPhone home-screen app**. In order of preference:

1. **On-device (default, free, no key):** a small Whisper model (`Xenova/whisper-tiny.en`, via transformers.js) runs inside the browser in a background worker (`static/stt-worker.js`). It downloads once, about 40 MB, when the debrief page first opens, and the browser caches it. Audio never leaves the phone.
2. **Server (optional, more accurate):** set `OPENAI_API_KEY` (model `gpt-4o-mini-transcribe`) or `DEEPGRAM_API_KEY` (model `nova-3`) on Render, and the recording is sent to `/transcribe` instead (`transcribe.py`). Deal and contact names are sent as spelling hints. Claude reads text but does not transcribe audio, so this needs its own key.
3. **Fallbacks:** if neither works, the browser's own speech recognition (Safari, Chrome, Edge), and finally the phone keyboard's dictation key.

Recordings stop at 5 minutes. Blocked microphones and errors show a clear message.

## Use it on a phone

Open the hosted link on your phone. Below 820 px wide, the app switches to a phone layout: a bottom tab bar with a big mic button in the middle, larger tap targets, and screens that stack.

To install it like an app:
- **iPhone (Safari):** Share button, then **Add to Home Screen**.
- **Android (Chrome):** menu (⋮), then **Install app** or **Add to Home screen**.

It opens full screen with its own icon. Files: `static/manifest.webmanifest`, `static/sw.js` (served at `/sw.js`) and `static/icons/`.

## Goals (income goal, worked backwards)

The **Goals** page (sidebar, or the target icon on a phone) turns an income goal into the activity it takes:
income goal → deals to close → listings to win → BOVs / pitches → client meetings → people to contact, plus weekly and monthly targets. Each step rounds up; the math is in `goals.py`.

The default assumptions ($25M average deal, 1% fee, 40% share, 70% / 30% / 25% / 10% conversion, 48 weeks) are **examples**, labelled in the app, until the broker enters their own or CBRE shares real figures.

**Actual pace** comes from what the app already records, with no extra typing: debriefs in the last 4 weeks count as meetings and BOVs count as pitches. Contacts will come from the CRM once connected.

Tests: `tests/test_goals.py` checks the worked example ($500K → 5 → 8 → 27 → 108 → 1,080).

## Look and feel

CBRE-style theme: deep green `#003F2D` with a bright green accent `#17E88F`, Figtree for text and Source Serif 4 for headings and key figures (free Google Fonts that are close to CBRE's licensed typefaces). The colors are set as variables at the top of `static/style.css`.

Every screen says "Prototype by QuadFrog Consulting for CBRE". The CBRE logo is **not** included. Once CBRE approves its use, put the file at `static/brand/client-logo.svg` (or `.png`) and it appears in the sidebar and on the BOV automatically.

## BOV (Broker Opinion of Value)

On any deal page, **Create BOV** builds a draft BOV:
- Value range: T-12 NOI ÷ three cap rates, rounded to the nearest $100,000, plus value per SF or unit. All math is in `bov.py`, not the AI.
- Midpoint cap rate: the cap rate on the agreed price if the deal has one; otherwise a placeholder by asset type, labelled "confirm with CBRE research". The broker can change all three cap rates on the page.
- Rent roll or unit mix metrics (occupancy, base rent, average rent, rent-weighted lease term), seller notes from the debriefs, and risks.
- Claude writes only the summary and highlights (live mode). Any dollar figure that isn't in the calculated set, or that matches a confidential internal estimate, rejects the text and the template is used instead.
- Comparable sales stay empty until CBRE provides comps. Broker Buddy does not invent them.
- **Download PDF** uses the browser's print, with a clean print layout.

Tests: `tests/test_bov.py` checks the Northpoint values ($31.1M / $29.7M / $28.4M at 5.25% / 5.50% / 5.75%), the rent roll math and the confidential-figure guard.

## Put it on a public link (Render)

1. Push this folder to a GitHub repository.
2. On render.com: New → Blueprint → pick the repository. Render reads `render.yaml`.
3. When asked, paste your `ANTHROPIC_API_KEY`.
4. Render gives you a link like `https://broker-buddy.onrender.com`.

The free plan sleeps after 15 minutes idle (the first visit takes about 30 seconds) and resets the demo data on each restart. Open the link a minute before presenting.

## Tests

```
python -m pytest -q          # 45 tests against the answer key, no API key needed
python eval_golden.py        # scores the LIVE model against the answer key (needs a key)
python eval_golden.py turbo  # same, fastest model
```

The answer key is `docs/Broker_Buddy_Answer_Key.xlsx` (same data as `data/golden_set.json`).

## Settings (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | none | Turns on live mode |
| `BB_MODEL` / `BB_MODEL_TURBO` | `claude-sonnet-5-5` / `claude-haiku-5-5` | Models for each speed |
| `BB_TODAY` | real date | Pin "today" for the demo (e.g. `2026-11-04`) |
| `BB_NOW` | real time | Pin the clock for meeting reminders (e.g. `2026-11-04T13:40`) |
| `BB_REMIND_MINUTES` | 30 | How early the meeting reminder banner appears |
| `BB_ALERT_LEAD_DAYS` | 3 | How early deadline alerts appear |
| `BB_DB_PATH` | `broker_buddy.db` | Where the SQLite file lives |
| `BB_BROKER_NAME`, `BB_BROKER_TITLE` | Alex Moreno, Senior Vice President, Capital Markets | Email signature |
| `RESEND_API_KEY`, `BB_FROM_EMAIL` | none | Real sending. Without them, approved emails are marked "Approved, not sent" |
| `BB_RESET_ON_START` | off | `1` clears demo data on every start |

## Demo script (3 minutes)

1. **New debrief** → Buyer tour, Northpoint → Process. Point at "Caught for you": the $500K correction to $750K.
2. **Review emails**: Marco's escrow email carries the wire fraud warning. Change $750,000 to $500,000, Save edits and recheck: it is blocked.
3. **Team** → assign the unowned task → open the read-only share link.
4. Click the yellow **In 20 min** banner → prep brief for the PSA call with Priya.
5. Optional: run the **Retrade call** sample → the change log shows $29.7M → $29.3M.

## Project structure

| File | What it is |
|---|---|
| `app.py` | Flask routes for every page |
| `engine.py` | Processes a debrief: extraction, checks, who gets an email, alerts |
| `ai.py` | Claude calls (extraction and email drafts) and Sample mode |
| `guards.py` | Code checks: quotes, names, money figures, wire warnings |
| `meetings.py` | Sample calendar, reminders, prep briefs (no AI) |
| `bov.py` | Broker Opinion of Value: valuation math, rent roll metrics, narrative check |
| `goals.py` | Income goal worked backwards into weekly activity, and actual pace |
| `transcribe.py` | Speech to text for the mic button (OpenAI or Deepgram) |
| `db.py` | SQLite schema and seed data |
| `fixtures.py` | Recorded answers for Sample mode and tests |
| `data/golden_set.json` | Answer key (synthetic deals, contacts, debriefs, expected results) |
| `templates/`, `static/` | HTML pages and styles |
| `tests/` | Automated tests against the answer key |

## Working as a team

1. Pull before you start: `git pull`
2. Make a branch for your change: `git checkout -b your-name/short-description`
3. Run the tests before you push: `python -m pytest -q`
4. Push and open a pull request: `git push -u origin your-name/short-description`
5. Someone else reviews and merges it into `main`.

Never commit API keys, `.env` files or `broker_buddy.db`. The `.gitignore` already skips them.

## Limitations

- Synthetic data until CBRE provides masked deal documents.
- No live CRM, calendar or market data feed yet.
- Sample mode only knows the four sample debriefs.
