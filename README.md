# AchillesHub

A small self-hosted Git forge, it runs [hub.mandrusia.tech](https://hub.mandrusia.tech). Pure Python 3.10+ standard library, SQLite and system `git`, no pip dependencies at all.

It does what I needed and not much more: real `git clone` and `git push` over HTTP, issues, language bars that actually know the Achilles languages (AUPL, Kestral, SayLang, ACH-Cpp, AchillesPY, FirePot, AchillesPseudocode, DPL, AchSH, KilnSH), DPL licence summaries in the sidebar, an offline Explain panel for Achilles code, and a terminal client. Achilles languages look like any other language unless you turn on the badges in `/settings`.

## Run it

```bash
pip install --no-deps -e .
achilleshub init-admin admin --password "your-strong-password" --data ./data
achilleshub create-token admin --label laptop --data ./data
achilleshub serve --host 0.0.0.0 --port 3000 --data ./data
```

Then open `http://localhost:3000`. More users with `achilleshub create-user <name> --password <pw> [--admin]`. To pull a repo over from GitHub:

```bash
achilleshub import https://github.com/AchillesOrg/AUPL --owner AchillesOrg --name AUPL --data ./data
```

## Clone and push

```bash
git clone https://hub.mandrusia.tech/AchillesOrg/AUPL.git
```

To push, make a token at `/settings/tokens` and use it as your password. For private repos in scripts, send it as a header:

```bash
git -c "http.extraheader=Authorization: Bearer $ACHILLESHUB_TOKEN" clone https://hub.mandrusia.tech/AchillesOrg/PrivateRepo.git
```

## Terminal client

Installing it also gives you `ah` (same as `achhub`). Run it with no arguments for the TUI, `j`/`k` to move, `/` to filter, `i` for issues, `c` to clone, `o` to open in the browser, `q` to quit.

```bash
ah auth login --host https://hub.mandrusia.tech --username alice --token ach_...
ah repo list
ah repo clone AchillesOrg/AUPL
ah repo create AchillesOrg/MyProject --desc "New project" --private
ah issue list AchillesOrg/AUPL --state open
ah issue create AchillesOrg/AUPL --title "Fix parser edge case" --body "Details..."
```

Config lives in `~/.config/achilleshub/cli.json`, or set `ACHILLESHUB_HOST` and `ACHILLESHUB_TOKEN`.

## Cloudflare Tunnel

It reads `X-Forwarded-Proto` and `X-Forwarded-Host`, so clone URLs come out as your public `https://` address. `./scripts/tunnel.sh` gives you a quick throwaway tunnel, or for your own domain make a tunnel in the Zero Trust dashboard pointing at `http://127.0.0.1:3000` and run:

```bash
./scripts/tunnel.sh --token "$CLOUDFLARE_TUNNEL_TOKEN"
# or: CLOUDFLARE_TUNNEL_TOKEN=... docker compose --profile tunnel up -d
```

## API

`GET /api/health`, `GET /api/me`, `GET|POST /api/repos`, `GET /api/repos/<owner>/<repo>/languages`, `GET|POST /api/repos/<owner>/<repo>/issues` (`?state=open|closed|all`), `POST /api/import` with `{"url", "owner", "name"}`. Auth is a Bearer token, Basic, or the browser session.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

MIT licensed, see [LICENSE](LICENSE).
