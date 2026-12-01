# AchillesHub

**AchillesHub** (`achilleshub`) is a fast, zero-dependency, self-hostable GitHub alternative with first-class support for the entire **Achilles** programming language ecosystem and out-of-the-box **Cloudflare Tunnel** deployment.

Built in pure Python 3.10+ stdlib + SQLite3 + system `git` & `git-http-backend` (`dependencies = []`).

---

## Highlights

- **Accurate Achilles Language Detection** — Never mislabels AUPL as `100% Shell`. Byte-weighted language breakdown across your repository tree (automatically ignoring `.git`, `build/`, `dist/`, `node_modules/`, and lockfiles).
- **First-Class Achilles Languages**:
  | Language | Extensions | Color |
  | --- | --- | --- |
  | **AUPL** | `.aupl`, `.bits` | `#FF6B35` |
  | **Kestral** | `.kes` | `#38BDF8` |
  | **SayLang** | `.say`, `.saylang`, `.pl` (heuristic vs Perl) | `#A78BFA` |
  | **ACH-Cpp** | `.ach` | `#F43F5E` |
  | **AchillesPY** | `.apy` | `#FACC15` |
  | **FirePot** | `.fp` | `#FB923C` |
  | **AchillesPseudocode** | `.pseudo`, `.kap` | `#34D399` |
  | **DPL** | `.dpl` | `#C084FC` |
  | **AchSH** | `.ash` | `#2DD4BF` |
  | **KilnSH** | `.ksh` | `#94A3B8` |
- **DPL Licence Sidebar Cards** — Automatically parses `.dpl` files (`LICENSE.dpl`, `dpl-6.7.dpl`, etc.) into crisp **Permits / Requires / Forbids** pills in the repository sidebar.
- **Offline Explain Panel** — Every Achilles language file includes a deterministic offline **Explain** drawer in the code viewer (no external binaries or API keys required).
- **Real Git Smart HTTP** — Full `git clone` and authenticated `git push` over HTTP(S) using `git-http-backend`, with Personal Access Tokens (PATs) and private repository access control.
- **One-Click GitHub Import** — Import any existing repository (e.g. `https://github.com/AchillesOrg/AUPL`) via the Web UI, CLI, or `/api/import`.
- **Cloudflare Tunnel Ready** — Reverse-proxy aware (`X-Forwarded-Proto`, `X-Forwarded-Host`), so clone URLs automatically display `https://git.your-domain.com/<owner>/<repo>.git`.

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

## Cloudflare Tunnel Deployment Guide

AchillesHub automatically inspects `X-Forwarded-Proto` and `X-Forwarded-Host`, so Git clone URLs and links seamlessly use your public `https://` tunnel hostname.

### Option A: Instant Quick Tunnel (No Domain Required)

Great for instant sharing or testing:

```bash
chmod +x scripts/tunnel.sh
./scripts/tunnel.sh
```

`cloudflared` will print a public `https://<random>.trycloudflare.com` URL connected to your local AchillesHub instance.

### Option B: Permanent Custom Domain via Cloudflare Zero Trust Dashboard

1. In the **Cloudflare Zero Trust Dashboard**, go to **Networks → Tunnels → Create a tunnel** (Cloudflared).
2. Name the tunnel (e.g. `achilleshub`) and copy the **Tunnel Token**.
3. Under **Public Hostname**, add your domain (e.g. `git.yourdomain.com`) pointing to:
   - **Type:** `HTTP`
   - **URL:** `127.0.0.1:3000` (or `achilleshub:3000` when using Docker Compose).
4. Run AchillesHub with the tunnel:

```bash
# Directly on your machine:
./scripts/tunnel.sh --token "$CLOUDFLARE_TUNNEL_TOKEN"

# Or with Docker Compose:
export CLOUDFLARE_TUNNEL_TOKEN="your-token-here"
docker compose --profile tunnel up -d
```

### Option C: Named Tunnel via CLI (`cloudflared tunnel create`)

```bash
cloudflared tunnel login
cloudflared tunnel create achilleshub
cloudflared tunnel route dns achilleshub git.yourdomain.com
./scripts/tunnel.sh --tunnel achilleshub
```

---

## CLI Reference

```bash
achilleshub serve [--host 0.0.0.0] [--port 3000] [--data ./data]
achilleshub import <url> --owner AchillesOrg --name AUPL [--data ./data]
achilleshub create-user <username> --password <pw> [--admin] [--data ./data]
achilleshub init-admin <username> --password <pw> [--data ./data]
achilleshub create-token <username> --label <name> [--data ./data]
```

## JSON REST API

- `GET /api/health` — Server health & version
- `GET /api/repos` — List visible repositories with language breakdowns and clone URLs
- `GET /api/repos/<owner>/<repo>/languages` — Byte-weighted Achilles language breakdown
- `POST /api/import` — Import a repository from a Git URL (`{"url": "...", "owner": "AchillesOrg", "name": "AUPL"}`)

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
