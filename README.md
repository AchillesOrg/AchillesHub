# AchillesHub

**AchillesHub** (`achilleshub`) is a fast, zero-dependency, self-hostable Git forge with accurate Achilles language detection, Git Smart HTTP, a terminal CLI/TUI (`ah` / `achhub`), and Cloudflare Tunnel support.

Built in pure Python 3.10+ stdlib + SQLite3 + system `git` & `git-http-backend` (`dependencies = []`).

---

## Highlights

- **Accurate Language Detection** — Byte-weighted language breakdown across your repository tree (automatically ignoring `.git`, `build/`, `dist/`, `node_modules/`, and lockfiles). Recognizes standard languages alongside the Achilles ecosystem (`AUPL`, `Kestral`, `SayLang`, `ACH-Cpp`, `AchillesPY`, `FirePot`, `AchillesPseudocode`, `DPL`, `AchSH`, `KilnSH`).
- **Optional Language Highlighting (`/settings`)** — Achilles languages are displayed identically to every other language by default. Enable **Highlight Achilles languages** in `/settings` if you want subtle badges on AchillesOrg languages.
- **DPL Licence Sidebar Cards** — Parses `.dpl` files (`LICENSE.dpl`, `dpl-6.7.dpl`, etc.) into **Permits / Requires / Forbids** summaries in the repository sidebar.
- **Offline Explain Panel** — Deterministic offline **Explain** drawer in the code viewer for supported Achilles language files (no external binaries or API keys required).
- **Real Git Smart HTTP** — Full `git clone` and authenticated `git push` over HTTP(S) using `git-http-backend`, with Personal Access Tokens (PATs) and private repository access control.
- **Terminal CLI & TUI (`ah` / `achhub`)** — Zero-dependency GitHub-CLI-style terminal client and interactive `curses` TUI for browsing repositories, viewing language bars, cloning, and managing issues.
- **Cloudflare Tunnel Ready** — Reverse-proxy aware (`X-Forwarded-Proto`, `X-Forwarded-Host`), so clone URLs automatically display `https://hub.mandrusia.tech/<owner>/<repo>.git`.

---

## Quick Start

```bash
# Install in editable mode (zero third-party dependencies)
pip install --no-deps -e .

# Create an admin user and Personal Access Token
achilleshub init-admin admin --password "your-strong-password" --data ./data
achilleshub create-token admin --label laptop --data ./data

# (Optional) Import an existing GitHub repository straight into AchillesOrg
achilleshub import https://github.com/AchillesOrg/AUPL --owner AchillesOrg --name AUPL --data ./data

# Start AchillesHub
achilleshub serve --host 0.0.0.0 --port 3000 --data ./data
```

Open `http://localhost:3000` in your browser.

---

## Git Clone & Push

### Clone a public repository

```bash
git clone https://hub.mandrusia.tech/AchillesOrg/AUPL.git
```

### Push changes (using a Personal Access Token)

Generate a token at `/settings/tokens` (or via `achilleshub create-token <user> --label laptop`), then use it as your HTTP password:

```bash
git remote set-url origin https://hub.mandrusia.tech/AchillesOrg/AUPL.git
git push -u origin main
# Username: <your-username>
# Password: <your-ach_...-token>
```

Or clone/push a private repository non-interactively with a Bearer header:

```bash
git -c "http.extraheader=Authorization: Bearer $ACHILLESHUB_TOKEN" clone https://hub.mandrusia.tech/AchillesOrg/PrivateRepo.git
```

---

## Terminal CLI & TUI (`ah` / `achhub`)

Installing the package registers both `ah` and `achhub` as terminal commands. Configuration is stored in `~/.config/achilleshub/cli.json` (`chmod 600`) and defaults to `https://hub.mandrusia.tech`. You can override settings with `ACHILLESHUB_HOST` and `ACHILLESHUB_TOKEN`.

### Interactive TUI

Run `ah` (or `achhub`) with no arguments in an interactive terminal to launch the minimalist `curses` TUI:

```bash
ah
```

Keybindings inside the TUI:
- `j` / `k` or `Up` / `Down` — Navigate repositories
- `/` — Filter/search repositories (`Enter` to keep filter, `Esc` to clear)
- `i` — Toggle issues view for the selected repository
- `c` — Clone the selected repository into the current directory
- `o` — Open the selected repository in your browser
- `r` — Refresh repository list
- `q` — Quit

### CLI Commands

```bash
# Authenticate (interactive if flags are omitted)
ah auth login --host https://hub.mandrusia.tech --username alice --token ach_...
ah auth status

# Repositories
ah repo list
ah repo clone AchillesOrg/AUPL [dest]
ah repo create AchillesOrg/MyProject --desc "New project" [--private]
ah repo import https://github.com/AchillesOrg/AUPL --owner AchillesOrg --name AUPL
ah repo langs AchillesOrg/AUPL

# Issues
ah issue list AchillesOrg/AUPL [--state open|closed|all]
ah issue create AchillesOrg/AUPL --title "Fix parser edge case" --body "Details..."

# Open in browser
ah open [AchillesOrg/AUPL]
```

---

## Cloudflare Tunnel Deployment Guide

AchillesHub automatically inspects `X-Forwarded-Proto` and `X-Forwarded-Host`, so Git clone URLs and links seamlessly use your public `https://` tunnel hostname.

### Option A: Instant Quick Tunnel (No Domain Required)

```bash
chmod +x scripts/tunnel.sh
./scripts/tunnel.sh
```

### Option B: Permanent Custom Domain via Cloudflare Zero Trust Dashboard

1. In the **Cloudflare Zero Trust Dashboard**, go to **Networks → Tunnels → Create a tunnel** (Cloudflared).
2. Name the tunnel (e.g. `achilleshub`) and copy the **Tunnel Token**.
3. Under **Public Hostname**, add your domain (e.g. `hub.mandrusia.tech`) pointing to `http://127.0.0.1:3000` (or `http://achilleshub:3000` in Docker Compose).
4. Run AchillesHub with the tunnel:

```bash
./scripts/tunnel.sh --token "$CLOUDFLARE_TUNNEL_TOKEN"

# Or with Docker Compose:
export CLOUDFLARE_TUNNEL_TOKEN="your-token-here"
docker compose --profile tunnel up -d
```

---

## Server CLI Reference

```bash
achilleshub serve [--host 0.0.0.0] [--port 3000] [--data ./data]
achilleshub import <url> --owner AchillesOrg --name AUPL [--data ./data]
achilleshub create-user <username> --password <pw> [--admin] [--data ./data]
achilleshub init-admin <username> --password <pw> [--data ./data]
achilleshub create-token <username> --label <name> [--data ./data]
```

## JSON REST API

- `GET /api/health` — Server health & version
- `GET /api/me` — Authenticated user profile (Bearer / Basic / session)
- `GET /api/repos` — List visible repositories with language breakdowns and clone URLs
- `POST /api/repos` — Create a new repository (requires auth)
- `GET /api/repos/<owner>/<repo>/languages` — Byte-weighted language breakdown
- `GET /api/repos/<owner>/<repo>/issues` — List repository issues (`?state=open|closed|all`)
- `POST /api/repos/<owner>/<repo>/issues` — Create a repository issue (requires auth)
- `POST /api/import` — Import a repository from a Git URL (`{"url": "...", "owner": "AchillesOrg", "name": "AUPL"}`)

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
