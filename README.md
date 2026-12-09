# apartment-hunter

Finds rental listings in Barcelona that match my criteria and sends a Telegram
message as soon as one shows up. Runs for free on GitHub Actions, no computer
needs to stay on.

## How it's built

- **Tier 1** (`main.py` + `sources/`): one file per hand-picked agency, read
  directly. Currently: [Selekta Properties](https://selektaproperties.com) and
  [aProperties](https://www.aproperties.es). Runs every 5 minutes (GitHub
  treats this as "best effort" -- expect it to actually run every 15-20 min).
- **Tier 2** (`main_tier2.py` + `agencies.json`): any agency listed in the
  registry, read with a generic scraper -- no new code needed per agency.
  `scraper_type: "generic"` follows an `href_pattern` on the agency's own
  listing page; `scraper_type: "sitemap"` reads property URLs straight from
  the site's XML sitemap (`agencies_registry.py` has the full schema). `agencies.json` is empty right now: hand-checked roughly a dozen
  Barcelona agencies and none had a server-rendered rental catalog we could
  read without a browser (most load listings via a JS widget). Runs every 15
  minutes. Add an entry by hand, or wait for Discovery.
- **Tier 2 with browser, Discovery**: not built yet.

Both tiers only run between 06:00 and 23:59 Europe/Madrid (checked inside the
workflow, so it survives the DST switch) -- outside that window the scheduled
run exits immediately without touching any site or sending any alert. Manual
runs from the Actions tab always run regardless of time.

Criteria (see `config.py` to change them): Barcelona, Eixample / Gràcia /
Sant Martí (Poblenou, El Clot) / Sarrià-Sant Gervasi / Les Corts /
Horta-Guinardó / Ciutat Vella except El Raval; 2+ bedrooms; max 1250€; always
through an agency, never a private owner; long-term only.

## Required repository secrets

Settings → Secrets and variables → Actions:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`
- `BRAVE_API_KEY` (only needed once the Discovery piece is built)

Also: Settings → Actions → General → Workflow permissions → **Read and write
permissions** (so the bot can save what it has already seen).

## State files (the bot writes these itself -- never overwrite them by hand)

- `seen_<source>.json` -- listings already alerted on, and their last known price
- `health.json` -- per-source success/error tracking, used to alert if a source breaks
- `sitemap_seen.json` -- Tier 2 sitemap agencies only: URLs already checked at all,
  so we don't keep re-fetching and re-judging the same listing forever

## Running it manually

Actions tab → pick "Tier 1 - verified agencies" or "Tier 2 - agency registry"
→ Run workflow. Tick "silent" for the very first run on a tier so the
existing backlog doesn't arrive as one big burst of messages.

Locally: `pip install -r requirements.txt`, then
`TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... python main.py` (or
`python main_tier2.py`).
