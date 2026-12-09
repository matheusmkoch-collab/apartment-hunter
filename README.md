# apartment-hunter

Finds rental listings in Barcelona that match my criteria and sends a Telegram
message as soon as one shows up. Runs for free on GitHub Actions, no computer
needs to stay on.

## How it's built

- **Tier 1** (`main.py` + `sources/`): one file per hand-picked agency, read
  directly. Currently: [Selekta Properties](https://selektaproperties.com) and
  [aProperties](https://www.aproperties.es). Runs every 5 minutes (GitHub
  treats this as "best effort" -- expect it to actually run every 15-20 min).
- **Tier 2, Tier 2 with browser, Discovery**: not built yet. Tier 1 is tested
  end to end first; the rest gets added once this is solid.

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

## Running it manually

Actions tab → "Tier 1 - verified agencies" → Run workflow. Tick "silent" for
the very first run so the existing backlog doesn't arrive as one big burst of
messages.

Locally: `pip install -r requirements.txt`, then
`TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... python main.py`.
