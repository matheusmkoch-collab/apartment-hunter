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
  the site's XML sitemap (`agencies_registry.py` has the full schema). Runs
  every 15 minutes.
- **Discovery** (`main_discovery.py` + `discovery_queries.py` +
  `discovery_probe.py`): searches Google Custom Search (24 rotating queries
  per run, twice a day, ~1,440/month -- under the free ~3,000/month cap) for
  Barcelona rental agencies, skips known portals/marketplaces
  (`config.BLOCKED_DOMAINS`)
  and anything already in the registry, and tests each new domain: plain
  HTML first (auto-derives an `href_pattern` from matching listing cards),
  then its XML sitemap (auto-derives a rental-keyword `url_pattern`). What
  works gets appended to `agencies.json`; what doesn't is remembered in
  `discovery_state.json` so it isn't retested forever. Sends one Telegram
  summary per run of what it added and discarded. `agencies.json` starts
  empty: hand-checked roughly a dozen Barcelona agencies before building
  Discovery and none had a server-rendered rental catalog reachable without
  a browser (most load listings via a JS widget) -- that's exactly the
  problem Discovery is meant to chip away at over time, automatically.
- **Tier 2 with browser**: not built yet -- a site Discovery can't read with
  plain HTTP is discarded with that reason today, not silently dropped, so
  it's visible in the Telegram summary for a future revisit.

Tier 1 and Tier 2 only run between 06:00 and 23:59 Europe/Madrid (checked
inside the workflow, so it survives the DST switch) -- outside that window
the scheduled run exits immediately without touching any site or sending any
alert. Discovery runs twice a day at fixed UTC times that always land inside
that window either way. Manual runs from the Actions tab always run
regardless of time.

Criteria (see `config.py` to change them): Barcelona, Eixample / Gràcia /
Sant Martí (Poblenou, El Clot) / Sarrià-Sant Gervasi / Les Corts /
Horta-Guinardó / Ciutat Vella except El Raval; 2+ bedrooms; max 1250€; always
through an agency, never a private owner; long-term only.

## Required repository secrets

Settings → Secrets and variables → Actions:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`
- `GOOGLE_SEARCH_API_KEY` and `GOOGLE_SEARCH_ENGINE_ID` (both needed for
  Discovery; without them that workflow logs a message and exits -- Tier 1
  and Tier 2 work fine without it). Free: create a Programmable Search
  Engine at programmablesearchengine.google.com configured to search the
  whole web (not one site) for the engine ID, and enable the "Custom Search
  API" in a Google Cloud project for the key.

Also: Settings → Actions → General → Workflow permissions → **Read and write
permissions** (so the bot can save what it has already seen).

## State files (the bot writes these itself -- never overwrite them by hand)

- `seen_<source>.json` -- listings already alerted on, and their last known price
- `health.json` -- per-source success/error tracking, used to alert if a source breaks
- `sitemap_seen.json` -- Tier 2 sitemap agencies only: URLs already checked at all,
  so we don't keep re-fetching and re-judging the same listing forever
- `discovery_state.json` -- the query rotation pointer, and every domain
  Discovery has ever judged (added or rejected, with why), so it never
  retests the same site on repeat. Delete a domain's entry here to force a
  recheck.

## Running it manually

Actions tab → pick a workflow → Run workflow. Tick "silent" for the very
first run on a tier so the existing backlog doesn't arrive as one big burst
of messages (for Discovery, "silent" just means no Telegram summary -- the
registry/state still update).

Locally: `pip install -r requirements.txt`, then
`TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... python main.py` (or
`python main_tier2.py`, or
`GOOGLE_SEARCH_API_KEY=... GOOGLE_SEARCH_ENGINE_ID=... python main_discovery.py`).
