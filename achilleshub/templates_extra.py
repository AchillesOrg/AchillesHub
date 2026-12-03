"""Extended HTML templates for AchillesHub: Orgs, GitHub Sync, Repo Settings, Releases, Search, Monthly Voting, and Live .md Builder."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

from .markdown_render import render_markdown
from .templates import (
    ICON_AWARD,
    ICON_DOWNLOAD,
    ICON_EDIT,
    ICON_FORK,
    ICON_ORG,
    ICON_PIN,
    ICON_PLUS,
    ICON_REPO,
    ICON_SEARCH,
    ICON_SETTINGS,
    ICON_STAR,
    ICON_SYNC,
    ICON_TAG,
    ICON_USER,
    _render_repo_row,
    esc,
    normalize_prefs,
    render_page,
    render_repo_header,
    render_settings_tabs,
)


def render_orgs_list(
    orgs: list[dict[str, Any]],
    user: dict[str, Any] | None,
    prefs: dict[str, Any] | None = None,
) -> str:
    rows = []
    for o in orgs:
        gh_pill = f'<span class="pill">{ICON_SYNC} GitHub: {esc(o["github_org"])}</span>' if o.get("github_org") else ""
        sync_pill = f'<span class="pill">{esc(o["sync_mode"])}</span>' if o.get("sync_mode") and o["sync_mode"] != "off" else ""
        synced_txt = (
            f'Synced <span class="num">{esc(o["last_synced_at"][:16].replace("T", " "))}</span>'
            if o.get("last_synced_at")
            else "Not synced yet"
        )
        rc = int(o.get("repo_count", 0))
        rc_lbl = f"{rc} repo" if rc == 1 else f"{rc} repos"
        rows.append(
            f"""
            <div class="repo-row">
              <div class="repo-row-main">
                <div class="repo-row-head">
                  <a class="repo-row-title" href="/{quote(o['name'])}">{esc(o.get('display_name') or o['name'])}</a>
                  {f'<span class="pill">{esc(o["name"])}</span>' if (o.get('display_name') and o.get('display_name') != o['name']) else ''}
                  {gh_pill}
                  {sync_pill}
                </div>
                {f'<p class="repo-row-desc">{esc(o["description"])}</p>' if o.get("description") else ''}
              </div>
              <div class="repo-row-meta">
                <span class="num">{rc_lbl}</span>
                <span style="color:var(--text-muted);">{synced_txt}</span>
                {f'<a class="btn btn-sm" href="/{quote(o["name"])}/settings">Settings</a>' if (user and user.get("is_admin")) else ''}
              </div>
            </div>
            """
        )

    new_org_btn = f'<a class="btn btn-sm btn-primary" href="/orgs/new">{ICON_PLUS} New Organization</a>' if user else ""
    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row">
        {ICON_ORG}
        <h1>Organizations</h1>
        <span class="count-badge">{len(orgs)}</span>
      </div>
      {new_org_btn}
    </div>
    <div class="repo-list">
      {"".join(rows) if rows else '<div class="empty-state">No organizations yet.</div>'}
    </div>
    """
    return render_page("Organizations", body, user=user, prefs=prefs, active_nav="orgs")


def render_new_org_page(
    user: dict[str, Any] | None,
    error: str = "",
    prefs: dict[str, Any] | None = None,
) -> str:
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""
    body = f"""
    <div class="card form-card">
      <h2 style="margin:0 0 4px;font-size:16px;">New Organization</h2>
      <p style="margin:0 0 16px;color:var(--text-secondary);font-size:13px;">Group repositories under a shared namespace and optionally mirror a GitHub organization.</p>
      {err_html}
      <form method="post" action="/orgs/new">
        <div class="field"><label>Organization slug</label><input type="text" name="name" required placeholder="my-org"></div>
        <div class="field"><label>Display name</label><input type="text" name="display_name" placeholder="My Organization"></div>
        <div class="field"><label>Description</label><textarea name="description" style="min-height:72px;" placeholder="Short bio for this organization"></textarea></div>
        <div class="field"><label>Website (optional)</label><input type="url" name="website" placeholder="https://example.org"></div>
        <div class="field"><label>Linked GitHub organization (optional)</label><input type="text" name="github_org" placeholder="e.g. AchillesOrg or kilnorg"></div>
        <div class="field">
          <label>Initial GitHub sync mode</label>
          <select name="sync_mode">
            <option value="off">Off</option>
            <option value="pull">Pull only (mirror from GitHub)</option>
            <option value="bidirectional">Bidirectional (pull &amp; push back to GitHub)</option>
          </select>
        </div>
        <button class="btn btn-primary" type="submit">Create organization</button>
      </form>
    </div>
    """
    return render_page("New Organization", body, user=user, prefs=prefs, active_nav="orgs_new")


def render_org_settings_page(
    org: dict[str, Any],
    user: dict[str, Any] | None,
    flash: str = "",
    error: str = "",
    prefs: dict[str, Any] | None = None,
    redirects: list[dict[str, Any]] | None = None,
) -> str:
    name = org["name"]
    mode = org.get("sync_mode") or "off"

    def _sel(v: str) -> str:
        return "selected" if mode == v else ""

    flash_html = f'<div class="alert alert-ok">{esc(flash)}</div>' if flash else ""
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""
    last_sync = org.get("last_synced_at") or "Never"

    body = f"""
    <div style="max-width:680px;margin:0 auto;">
      <div class="page-toolbar">
        <div class="page-title-row">
          {ICON_SETTINGS}
          <h1>{esc(name)} · Settings</h1>
        </div>
        <a class="btn btn-sm" href="/{quote(name)}">Back to organization</a>
      </div>
      {flash_html}
      {err_html}
      <div class="card" style="padding:18px 20px;margin-bottom:16px;">
        <h2 style="margin:0 0 12px;font-size:14.5px;">Organization Profile &amp; GitHub Link</h2>
        <form method="post" action="/{quote(name)}/settings">
          <div class="field"><label>Display name</label><input type="text" name="display_name" value="{esc(org.get('display_name') or name)}"></div>
          <div class="field"><label>Description</label><textarea name="description" style="min-height:72px;">{esc(org.get('description') or '')}</textarea></div>
          <div class="field"><label>Website</label><input type="url" name="website" value="{esc(org.get('website') or '')}" placeholder="https://example.org"></div>
          <div class="field"><label>Linked GitHub organization</label><input type="text" name="github_org" value="{esc(org.get('github_org') or '')}" placeholder="e.g. AchillesOrg"></div>
          <div class="field">
            <label>Default GitHub sync mode</label>
            <select name="sync_mode">
              <option value="off" {_sel('off')}>Off</option>
              <option value="pull" {_sel('pull')}>Pull only</option>
              <option value="bidirectional" {_sel('bidirectional')}>Bidirectional</option>
            </select>
          </div>
          <button class="btn btn-primary" type="submit">Save organization settings</button>
        </form>
      </div>

      <div class="card" style="padding:18px 20px;margin-bottom:16px;">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;">
          <div>
            <h2 style="margin:0 0 4px;font-size:14.5px;">Sync repositories from GitHub</h2>
            <p style="margin:0;font-size:12.5px;color:var(--text-secondary);">
              Linked org: <code>{esc(org.get('github_org') or 'Not set')}</code> · Last synced: <span class="num">{esc(last_sync)}</span>
            </p>
          </div>
          <form method="post" action="/{quote(name)}/sync" style="margin:0;">
            <input type="hidden" name="return_to" value="/{quote(name)}/settings">
            <button class="btn btn-sm btn-primary" type="submit">{ICON_SYNC} Sync Org Now</button>
          </form>
        </div>
      </div>

      <div class="card" style="padding:18px 20px;">
        <h2 style="margin:0 0 6px;font-size:14.5px;">Rename Organization</h2>
        <p style="margin:0 0 12px;font-size:12.5px;color:var(--text-secondary);">
          Moves all repositories on disk and in the database to the new name. Previous URLs and <code>git clone</code> / <code>git fetch</code> remotes automatically redirect (HTTP 301) to the new name.
        </p>
        <form method="post" action="/{quote(name)}/rename" style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
          <input type="text" name="new_name" required value="{esc(name)}" placeholder="new-org-name" style="max-width:260px;">
          <button class="btn btn-sm" type="submit">Rename organization</button>
        </form>
        {"".join([
            '<div style="margin-top:12px;padding-top:12px;border-top:1px solid var(--border);font-size:12px;color:var(--text-muted);">',
            'Active redirects: ',
            ', '.join(f'<code>/{esc(r["old_name"])}</code>' for r in (redirects or [])),
            ' &rarr; <code>/' + esc(name) + '</code></div>',
        ]) if redirects else ''}
      </div>
    </div>
    """
    return render_page(f"{name} Settings", body, user=user, prefs=prefs, active_nav="orgs")


def render_github_settings_page(
    user: dict[str, Any] | None,
    *,
    token_configured: bool,
    token_source: str,
    token_user: str,
    webhook_secret_set: bool,
    sync_interval: str,
    webhook_url: str,
    orgs: list[dict[str, Any]],
    synced_count: int,
    oauth_client_id: str = "",
    oauth_secret_set: bool = False,
    oauth_callback_url: str = "",
    flash: str = "",
    error: str = "",
    prefs: dict[str, Any] | None = None,
) -> str:
    flash_html = f'<div class="alert alert-ok">{esc(flash)}</div>' if flash else ""
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""

    if token_configured:
        who = f"Connected as <strong>@{esc(token_user)}</strong>" if token_user else "Token configured"
        tok_status = f'<span class="pill pill-open">Configured</span> <span style="font-size:12.5px;color:var(--text-secondary);">{who} · via {esc(token_source)}</span>'
    else:
        tok_status = '<span class="pill">Not configured</span> <span style="font-size:12.5px;color:var(--text-secondary);">Public repos can still be pulled; add a token for private repos &amp; push-back.</span>'

    wh_status = '<span class="pill pill-open">Secret set</span>' if webhook_secret_set else '<span class="pill">No secret</span>'
    oauth_status = '<span class="pill pill-open">Secret set</span>' if oauth_secret_set else '<span class="pill">Not set</span>'

    org_buttons = []
    for o in orgs:
        if o.get("github_org"):
            org_buttons.append(
                f"""
                <form method="post" action="/{quote(o['name'])}/sync" style="margin:0;display:inline;">
                  <input type="hidden" name="return_to" value="/settings/github">
                  <button class="btn btn-sm" type="submit">{ICON_SYNC} Sync {esc(o['name'])}</button>
                </form>
                """
            )

    body = f"""
    <div style="max-width:680px;margin:0 auto;">
      <div class="page-toolbar">
        <div class="page-title-row">
          {ICON_SETTINGS}
          <h1>Settings</h1>
        </div>
      </div>
      {render_settings_tabs("github", user)}
      {flash_html}
      {err_html}

      <div class="card" style="padding:18px 20px;margin-bottom:16px;">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:14px;">
          <h2 style="margin:0;font-size:14.5px;">GitHub Sync Configuration</h2>
          <div style="display:flex;align-items:center;gap:8px;">{tok_status}</div>
        </div>
        <form method="post" action="/settings/github">
          <div class="field">
            <label>GitHub Personal Access Token</label>
            <input type="password" name="github_token" value="" autocomplete="new-password" placeholder="Leave blank to keep existing token (ghp_... or github_pat_...)">
            <label style="display:flex;align-items:center;gap:6px;margin-top:6px;font-weight:400;font-size:12px;color:var(--text-secondary);cursor:pointer;">
              <input type="checkbox" name="clear_github_token" value="1"> Clear stored database token
            </label>
          </div>
          <div class="field">
            <label>Webhook Secret {wh_status}</label>
            <input type="password" name="github_webhook_secret" value="" autocomplete="new-password" placeholder="Leave blank to keep existing secret">
            <label style="display:flex;align-items:center;gap:6px;margin-top:6px;font-weight:400;font-size:12px;color:var(--text-secondary);cursor:pointer;">
              <input type="checkbox" name="clear_webhook_secret" value="1"> Clear stored webhook secret
            </label>
          </div>
          <div class="field">
            <label>Periodic sync interval (minutes, 0 to disable)</label>
            <input type="text" name="sync_interval_minutes" value="{esc(sync_interval)}" placeholder="5">
          </div>
          <div style="height:1px;background:var(--border);margin:16px 0;"></div>
          <h3 style="margin:0 0 6px;font-size:13.5px;">GitHub OAuth Sign-In (Optional)</h3>
          <p style="margin:0 0 12px;font-size:12px;color:var(--text-secondary);">
            Enable one-click &ldquo;Continue with GitHub&rdquo; on <code>/login</code>. Callback URL: <code>{esc(oauth_callback_url or '/auth/github/callback')}</code>
          </p>
          <div class="field">
            <label>OAuth App Client ID</label>
            <input type="text" name="github_oauth_client_id" value="{esc(oauth_client_id)}" placeholder="Ov23li... (or set ACHILLESHUB_GH_CLIENT_ID)">
          </div>
          <div class="field">
            <label>OAuth App Client Secret {oauth_status}</label>
            <input type="password" name="github_oauth_client_secret" value="" autocomplete="new-password" placeholder="Leave blank to keep existing secret">
            <label style="display:flex;align-items:center;gap:6px;margin-top:6px;font-weight:400;font-size:12px;color:var(--text-secondary);cursor:pointer;">
              <input type="checkbox" name="clear_oauth_secret" value="1"> Clear stored OAuth client secret
            </label>
          </div>
          <div style="display:flex;gap:8px;align-items:center;">
            <button class="btn btn-primary" type="submit">Save GitHub settings</button>
            <button class="btn" type="submit" name="test_token" value="1">Test token</button>
          </div>
        </form>
      </div>

      <div class="card" style="padding:18px 20px;margin-bottom:16px;">
        <h2 style="margin:0 0 6px;font-size:14.5px;">GitHub Webhook URL</h2>
        <p style="margin:0 0 10px;font-size:12.5px;color:var(--text-secondary);">Point GitHub organization or repository webhooks (push events, <code>application/json</code>) here for instant pull sync:</p>
        <div class="clone-box" style="width:100%;">
          <input type="text" readonly value="{esc(webhook_url)}" style="width:100%;" aria-label="Webhook URL">
          <button type="button" onclick="copyCloneUrl(this)">Copy</button>
        </div>
      </div>

      <div class="card" style="padding:18px 20px;">
        <h2 style="margin:0 0 6px;font-size:14.5px;">Manual Sync</h2>
        <p style="margin:0 0 12px;font-size:12.5px;color:var(--text-secondary);">Currently tracking <strong class="num">{synced_count}</strong> linked repositories.</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          {"".join(org_buttons)}
          <form method="post" action="/settings/github/sync-all" style="margin:0;display:inline;">
            <button class="btn btn-sm btn-primary" type="submit">{ICON_SYNC} Sync All Linked Repos</button>
          </form>
        </div>
      </div>
    </div>
    """
    return render_page("GitHub Sync Settings", body, user=user, prefs=prefs, active_nav="github")


def render_repo_settings_page(
    repo: dict[str, Any],
    branches: list[str],
    ref: str,
    issue_count: int,
    pr_count: int,
    tag_count: int,
    star_count: int,
    is_starred: bool,
    user: dict[str, Any] | None,
    flash: str = "",
    error: str = "",
    prefs: dict[str, Any] | None = None,
) -> str:
    owner = repo["owner"]
    name = repo["name"]
    base = f"/{quote(owner)}/{quote(name)}"
    sub_header = render_repo_header(
        repo,
        "settings",
        ref,
        issue_count=issue_count,
        pr_count=pr_count,
        tag_count=tag_count,
        star_count=star_count,
        is_starred=is_starred,
    )
    flash_html = f'<div class="alert alert-ok">{esc(flash)}</div>' if flash else ""
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""

    br_choices = list(dict.fromkeys(([repo["default_branch"]] if repo.get("default_branch") else []) + branches)) or ["main"]
    br_opts = "".join(
        f'<option value="{esc(b)}" {"selected" if b == repo["default_branch"] else ""}>{esc(b)}</option>'
        for b in br_choices
    )
    mode = repo.get("sync_mode") or "off"

    def _sel(v: str) -> str:
        return "selected" if mode == v else ""

    sync_status = repo.get("last_sync_status") or "never"
    status_cls = "pill-open" if sync_status == "ok" else ("pill-closed" if sync_status == "error" else "")
    sync_err = (
        f'<div class="alert alert-error" style="margin-top:10px;margin-bottom:0;font-family:var(--font-mono);font-size:12px;">{esc(repo["last_sync_error"])}</div>'
        if repo.get("last_sync_error")
        else ""
    )

    body = f"""
    <div style="max-width:680px;margin:0 auto;">
      {flash_html}
      {err_html}

      <div class="card" style="padding:18px 20px;margin-bottom:16px;">
        <h2 style="margin:0 0 12px;font-size:14.5px;">General</h2>
        <form method="post" action="{base}/settings">
          <div class="field"><label>Description</label><input type="text" name="description" value="{esc(repo.get('description') or '')}"></div>
          <div class="field">
            <label>Visibility</label>
            <select name="visibility">
              <option value="public" {"selected" if not repo["is_private"] else ""}>Public</option>
              <option value="private" {"selected" if repo["is_private"] else ""}>Private</option>
            </select>
          </div>
          <div class="field">
            <label>Default branch</label>
            <select name="default_branch">{br_opts}</select>
          </div>

          <div style="height:1px;background:var(--border);margin:16px 0;"></div>
          <h3 style="margin:0 0 10px;font-size:14px;">Bidirectional GitHub Sync</h3>
          <div class="field">
            <label>GitHub Repository URL</label>
            <input type="text" name="github_url" value="{esc(repo.get('github_url') or '')}" placeholder="https://github.com/owner/repo.git">
          </div>
          <div class="field">
            <label>Sync mode</label>
            <select name="sync_mode">
              <option value="off" {_sel('off')}>Off</option>
              <option value="pull" {_sel('pull')}>Pull only (mirror from GitHub)</option>
              <option value="bidirectional" {_sel('bidirectional')}>Bidirectional (pull &amp; auto-push on git push)</option>
            </select>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-top:12px;">
            <button class="btn btn-primary" type="submit">Save repository settings</button>
            <div style="display:flex;align-items:center;gap:8px;font-size:12px;color:var(--text-secondary);">
              <span>Status: <span class="pill {status_cls}">{esc(sync_status)}</span></span>
              {f'<span class="num">{esc(repo["last_synced_at"][:16].replace("T", " "))}</span>' if repo.get("last_synced_at") else ''}
            </div>
          </div>
          {sync_err}
        </form>
        {f'''
        <div style="margin-top:12px;padding-top:12px;border-top:1px solid var(--border);display:flex;justify-content:flex-end;">
          <form method="post" action="{base}/sync" style="margin:0;">
            <button class="btn btn-sm" type="submit">{ICON_SYNC} Sync Now</button>
          </form>
        </div>
        ''' if repo.get("github_url") else ''}
      </div>

      <div class="card" style="padding:18px 20px;border-color:rgba(239, 68, 68, 0.35);">
        <h2 style="margin:0 0 6px;font-size:14.5px;color:var(--danger-text);">Danger Zone</h2>
        <p style="margin:0 0 12px;font-size:12.5px;color:var(--text-secondary);">
          Permanently delete <strong>{esc(owner)}/{esc(name)}</strong>, its Git repository on disk, issues, and pull requests.
        </p>
        <form method="post" action="{base}/delete">
          <div class="field">
            <label>Type <code>{esc(name)}</code> to confirm deletion</label>
            <input type="text" name="confirm_name" required placeholder="{esc(name)}">
          </div>
          <button class="btn btn-danger" type="submit">Delete repository</button>
        </form>
      </div>
    </div>
    """
    return render_page(f"Settings · {owner}/{name}", body, user=user, sub_header=sub_header, prefs=prefs)


def render_releases_page(
    repo: dict[str, Any],
    tags: list[dict[str, Any]],
    ref: str,
    issue_count: int,
    pr_count: int,
    star_count: int,
    is_starred: bool,
    user: dict[str, Any] | None,
    prefs: dict[str, Any] | None = None,
) -> str:
    owner = repo["owner"]
    name = repo["name"]
    base = f"/{quote(owner)}/{quote(name)}"
    sub_header = render_repo_header(
        repo,
        "releases",
        ref,
        issue_count=issue_count,
        pr_count=pr_count,
        tag_count=len(tags),
        star_count=star_count,
        is_starred=is_starred,
    )
    rows = []
    for t in tags:
        tq = quote(t["name"], safe="")
        rows.append(
            f"""
            <div class="list-row">
              <div>
                <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                  <a class="list-title" href="{base}/tree/{tq}" style="font-family:var(--font-mono);">{esc(t['name'])}</a>
                  {f'<a class="sha-pill" href="{base}/commit/{esc(t["sha"])}">{esc(t["short_sha"])}</a>' if t.get("sha") else ''}
                </div>
                <div class="list-sub">
                  {esc(t['subject'] or 'Tagged release')} · <span class="num">{esc((t.get('date') or '')[:10])}</span>
                </div>
              </div>
              <div style="display:flex;gap:6px;flex-shrink:0;">
                <a class="btn btn-sm" href="{base}/archive/{tq}.tar.gz">{ICON_DOWNLOAD} .tar.gz</a>
                <a class="btn btn-sm" href="{base}/archive/{tq}.zip">{ICON_DOWNLOAD} .zip</a>
              </div>
            </div>
            """
        )

    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row">
        {ICON_TAG}
        <h1>Releases &amp; Tags</h1>
        <span class="count-badge">{len(tags)}</span>
      </div>
    </div>
    <div class="card">
      {"".join(rows) if rows else '<div class="empty-state">No tags or releases in this repository yet.</div>'}
    </div>
    """
    return render_page(f"Releases · {owner}/{name}", body, user=user, sub_header=sub_header, prefs=prefs)


def render_search_page(
    query: str,
    repos: list[dict[str, Any]],
    code_matches: list[dict[str, Any]],
    user: dict[str, Any] | None,
    highlight_achilles: bool = False,
    prefs: dict[str, Any] | None = None,
) -> str:
    search_form = f"""
    <form method="get" action="/search" style="display:flex;gap:8px;margin-bottom:16px;">
      <input type="text" name="q" value="{esc(query)}" placeholder="Search repositories and source code..." style="flex:1;background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:8px 12px;color:var(--text);font-size:13.5px;">
      <button class="btn btn-primary" type="submit">{ICON_SEARCH} Search</button>
    </form>
    """

    if not query.strip():
        results_html = '<div class="card empty-state">Enter a keyword to search repository names, descriptions, and source code across AchillesHub.</div>'
    else:
        repo_section = ""
        if repos:
            r_rows = "".join(_render_repo_row(r, show_owner=True, highlight_achilles=highlight_achilles) for r in repos)
            repo_section = f"""
            <div style="margin-bottom:18px;">
              <h2 class="section-label">Repositories ({len(repos)})</h2>
              <div class="repo-list">{r_rows}</div>
            </div>
            """

        code_section = ""
        if code_matches:
            # Group by (owner, repo, branch, path)
            grouped: dict[tuple[str, str, str, str], list[dict[str, Any]]] = {}
            for m in code_matches:
                key = (m["owner"], m["repo"], m["branch"], m["path"])
                grouped.setdefault(key, []).append(m)
            blocks = []
            for (owner, rname, branch, fpath), items in grouped.items():
                base = f"/{quote(owner)}/{quote(rname)}"
                blob_href = f"{base}/blob/{quote(branch, safe='')}/{quote(fpath, safe='/')}"
                m_rows = "".join(
                    f'<a class="search-match" href="{blob_href}#L{it["line"]}" style="text-decoration:none;">'
                    f'<span class="search-match-ln">L{it["line"]}</span>'
                    f'<span class="search-match-code">{esc(it["text"])}</span>'
                    f"</a>"
                    for it in items
                )
                blocks.append(
                    f"""
                    <div class="card" style="margin-bottom:10px;">
                      <div class="blob-header">
                        <span class="blob-meta">
                          <a href="{base}" style="font-weight:600;">{esc(owner)}/{esc(rname)}</a>
                          <span>/</span>
                          <a href="{blob_href}">{esc(fpath)}</a>
                        </span>
                        <span class="pill" style="font-family:var(--font-mono);">{esc(branch)}</span>
                      </div>
                      {m_rows}
                    </div>
                    """
                )
            code_section = f"""
            <div>
              <h2 class="section-label">Code Matches ({len(code_matches)})</h2>
              {"".join(blocks)}
            </div>
            """

        if not repos and not code_matches:
            results_html = f'<div class="card empty-state">No repositories or code matched <strong>{esc(query)}</strong>.</div>'
        else:
            results_html = repo_section + code_section

    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row">
        {ICON_SEARCH}
        <h1>Code Search</h1>
      </div>
    </div>
    {search_form}
    {results_html}
    """
    return render_page(f"Search: {query}" if query else "Code Search", body, user=user, query=query, prefs=prefs, active_nav="search")


def render_monthly_page(
    month: str,
    repos: list[dict[str, Any]],
    total_votes: int,
    user_vote_repo_id: int | None,
    past_winners: list[dict[str, Any]],
    user: dict[str, Any] | None,
    flash: str = "",
    prefs: dict[str, Any] | None = None,
) -> str:
    flash_html = f'<div class="alert alert-ok">{esc(flash)}</div>' if flash else ""
    leader = repos[0] if repos and int(repos[0].get("votes") or 0) > 0 else None

    if leader:
        l_href = f"/{quote(leader['owner'])}/{quote(leader['name'])}"
        lv = int(leader.get("votes") or 0)
        lv_lbl = f"{lv} vote" if lv == 1 else f"{lv} votes"
        leader_card = f"""
        <div class="card" style="padding:16px 18px;margin-bottom:16px;border-left:3px solid var(--text);">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;">
            <div>
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:4px;">
                <span class="pill">{ICON_AWARD} Current Leader · {esc(month)}</span>
                <a href="{l_href}" style="font-weight:600;font-size:15px;">{esc(leader['owner'])} / {esc(leader['name'])}</a>
              </div>
              <div style="font-size:13px;color:var(--text-secondary);">{esc(leader.get('description') or 'No description provided.')}</div>
            </div>
            <div style="display:flex;align-items:center;gap:12px;">
              <span class="count-badge">{lv_lbl}</span>
              <a class="btn btn-sm btn-primary" href="{l_href}">View repo</a>
            </div>
          </div>
        </div>
        """
    else:
        leader_card = f"""
        <div class="card" style="padding:16px 18px;margin-bottom:16px;">
          <div style="display:flex;align-items:center;gap:8px;">
            <span class="pill">{ICON_AWARD} {esc(month)}</span>
            <span style="font-size:13px;color:var(--text-secondary);">No votes yet — cast the first vote!</span>
          </div>
        </div>
        """

    rows = []
    for idx, r in enumerate(repos, start=1):
        votes = int(r.get("votes") or 0)
        pct = round((votes / total_votes) * 100) if total_votes > 0 else 0
        voted = user_vote_repo_id == r["id"]
        href = f"/{quote(r['owner'])}/{quote(r['name'])}"
        langs = r.get("languages") or []
        lang_chip = ""
        if langs:
            p0 = langs[0]
            lang_chip = (
                f'<span class="lang-item" style="font-size:12px;">'
                f'<span class="lang-dot" style="background:{esc(p0["color"])};"></span>'
                f'<span>{esc(p0["name"])}</span></span>'
            )
        btn_cls = "btn btn-sm btn-primary" if voted else "btn btn-sm"
        btn_txt = "Voted" if voted else "Vote"
        rows.append(
            f"""
            <div class="repo-row">
              <div class="repo-row-main">
                <div class="repo-row-head">
                  <span class="num" style="color:var(--text-muted);font-family:var(--font-mono);font-size:12px;min-width:22px;">#{idx}</span>
                  <a class="repo-row-title" href="{href}">{esc(r['owner'])} / {esc(r['name'])}</a>
                  {lang_chip}
                </div>
                {f'<p class="repo-row-desc" style="padding-left:30px;">{esc(r["description"])}</p>' if r.get("description") else ''}
              </div>
              <div class="repo-row-meta">
                <span class="stat-chip">{ICON_STAR}{int(r.get('star_count') or 0)}</span>
                <span class="stat-chip">{ICON_FORK}{int(r.get('fork_count') or 0)}</span>
                <div style="display:flex;align-items:center;gap:8px;">
                  <div class="vote-bar-track" title="{pct}% of votes"><div class="vote-bar-fill" style="width:{pct}%;"></div></div>
                  <span class="num" style="min-width:52px;text-align:right;font-size:12px;">{votes} ({pct}%)</span>
                </div>
                <form method="post" action="/monthly/vote" style="margin:0;">
                  <input type="hidden" name="repo_id" value="{r['id']}">
                  <button class="{btn_cls}" type="submit">{btn_txt}</button>
                </form>
              </div>
            </div>
            """
        )

    past_html = ""
    if past_winners:
        p_rows = "".join(
            f"""
            <div class="list-row">
              <div>
                <span class="pill" style="font-family:var(--font-mono);margin-right:8px;">{esc(w['month'])}</span>
                <a class="list-title" href="/{quote(w['owner'])}/{quote(w['name'])}">{esc(w['owner'])} / {esc(w['name'])}</a>
              </div>
              <span class="count-badge">{int(w['votes'])} votes</span>
            </div>
            """
            for w in past_winners
        )
        past_html = f"""
        <div style="margin-top:20px;">
          <h2 class="section-label">Past Winners</h2>
          <div class="card">{p_rows}</div>
        </div>
        """

    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row">
        {ICON_AWARD}
        <h1>Repo of the Month</h1>
        <span class="pill" style="font-family:var(--font-mono);">{esc(month)}</span>
        <span class="count-badge">{total_votes} total</span>
      </div>
      <span style="font-size:12.5px;color:var(--text-secondary);">1 vote per user per month · changeable anytime</span>
    </div>
    {flash_html}
    {leader_card}
    <div class="repo-list">
      {"".join(rows) if rows else '<div class="empty-state">No public repositories available to vote on yet.</div>'}
    </div>
    {past_html}
    """
    return render_page("Repo of the Month", body, user=user, prefs=prefs, active_nav="monthly")


MD_TEMPLATES: dict[str, str] = {
    "README.md": """# Project Name

Short, clear description of what this project does.

## Installation

```bash
git clone https://hub.mandrusia.tech/owner/project.git
cd project
```

## Usage

```bash
./run
```

## License

See `LICENSE` for details.
""",
    "CHANGELOG.md": """# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added
- Initial release

### Changed
- 

### Fixed
- 
""",
    "CONTRIBUTING.md": """# Contributing

Thanks for considering contributing to this project.

## Development Workflow

1. Fork or branch from `main`
2. Make focused, well-tested changes
3. Run the test suite before opening a Pull Request

## Pull Request Checklist

- [ ] Tests pass locally
- [ ] Documentation updated where needed
- [ ] Commit messages are clear and concise
""",
}


def render_file_editor_page(
    repo: dict[str, Any],
    ref: str,
    filepath: str,
    content: str,
    is_new: bool,
    issue_count: int,
    pr_count: int,
    tag_count: int,
    star_count: int,
    is_starred: bool,
    user: dict[str, Any] | None,
    error: str = "",
    prefs: dict[str, Any] | None = None,
    force_md: bool = False,
    template_mode: str = "",
    license_templates: dict[str, dict[str, str]] | None = None,
) -> str:
    p = normalize_prefs(prefs)
    owner = repo["owner"]
    name = repo["name"]
    base = f"/{quote(owner)}/{quote(name)}"
    sub_header = render_repo_header(
        repo,
        "code",
        ref,
        issue_count=issue_count,
        pr_count=pr_count,
        tag_count=tag_count,
        star_count=star_count,
        is_starred=is_starred,
    )

    is_md = force_md or filepath.lower().endswith((".md", ".markdown"))
    initial_mode = "split" if is_md else "write"
    initial_preview = render_markdown(content) if is_md else f"<pre>{esc(content)}</pre>"
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""
    default_msg = f"Create {filepath}" if is_new and filepath else (f"Update {filepath}" if filepath else "Create file")
    templates_json = json.dumps(MD_TEMPLATES)
    lic_templates_json = json.dumps(license_templates or {})

    lic_selector_html = ""
    if is_new and license_templates:
        lic_opts = "".join(
            f'<option value="{esc(k)}" {"selected" if (template_mode == "license" and k == "dpl-0.6") else ""}>{esc(v["label"])}</option>'
            for k, v in license_templates.items()
        )
        lic_selector_html = f"""
        <div class="card" style="padding:12px 16px;margin-bottom:12px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;">
          <div style="font-size:12.5px;color:var(--text-secondary);">Choose a license template to pre-fill filename and text:</div>
          <select id="license-template-select" onchange="applyLicenseTemplate(this.value)" aria-label="License template" style="background:var(--bg);border:1px solid var(--border);border-radius:var(--radius-sm);padding:5px 10px;color:var(--text);font-size:12.5px;">
            <option value="">Select license…</option>
            {lic_opts}
          </select>
        </div>
        """

    editor_js = f"""
    <script>
    (function() {{
      const MD_TEMPLATES = {templates_json};
      const LIC_TEMPLATES = {lic_templates_json};
      const ta = document.getElementById('editor-textarea');
      const preview = document.getElementById('editor-preview');
      const bodyEl = document.getElementById('editor-body');
      const pathInput = document.getElementById('editor-filepath');
      const mdToolbar = document.getElementById('editor-md-toolbar');
      const paneSwitcher = document.getElementById('editor-pane-switcher');
      const msgInput = document.getElementById('editor-commit-msg');
      let timer = null;

      function isMarkdownPath(p) {{
        const low = (p || '').trim().toLowerCase();
        return low.endsWith('.md') || low.endsWith('.markdown');
      }}

      function syncMarkdownChrome() {{
        const md = isMarkdownPath(pathInput ? pathInput.value : '');
        if (mdToolbar) mdToolbar.style.display = md ? 'flex' : 'none';
        if (paneSwitcher) paneSwitcher.style.display = md ? 'inline-flex' : 'none';
        if (!md && bodyEl && !bodyEl.classList.contains('mode-write')) {{
          setEditorMode('write');
        }}
      }}

      window.setEditorMode = function(mode) {{
        bodyEl.classList.remove('mode-write', 'mode-split', 'mode-preview');
        bodyEl.classList.add('mode-' + mode);
        document.querySelectorAll('.pane-btn').forEach(b => {{
          b.classList.toggle('active', b.dataset.mode === mode);
        }});
        if (mode !== 'write') renderPreviewNow();
      }};

      function renderPreviewNow() {{
        if (!ta || !preview) return;
        fetch('/api/markdown/preview', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ markdown: ta.value }})
        }})
        .then(r => r.json())
        .then(d => {{ if (d && typeof d.html === 'string') preview.innerHTML = d.html; }})
        .catch(() => {{}});
      }}

      if (pathInput) {{
        pathInput.addEventListener('input', () => {{
          const wasHidden = paneSwitcher && paneSwitcher.style.display === 'none';
          syncMarkdownChrome();
          if (wasHidden && isMarkdownPath(pathInput.value)) {{
            setEditorMode('split');
          }}
        }});
      }}

      if (ta) {{
        ta.addEventListener('input', () => {{
          clearTimeout(timer);
          timer = setTimeout(renderPreviewNow, 180);
        }});
        ta.addEventListener('keydown', (e) => {{
          if (e.key === 'Tab') {{
            e.preventDefault();
            const s = ta.selectionStart, end = ta.selectionEnd;
            const spaces = ' '.repeat({p['tab_width']});
            ta.value = ta.value.substring(0, s) + spaces + ta.value.substring(end);
            ta.selectionStart = ta.selectionEnd = s + spaces.length;
            ta.dispatchEvent(new Event('input'));
          }}
        }});
      }}

      window.mdWrap = function(before, after, placeholder) {{
        if (!ta) return;
        const s = ta.selectionStart, e = ta.selectionEnd;
        const sel = ta.value.substring(s, e) || placeholder;
        ta.value = ta.value.substring(0, s) + before + sel + after + ta.value.substring(e);
        ta.focus();
        ta.selectionStart = s + before.length;
        ta.selectionEnd = s + before.length + sel.length;
        ta.dispatchEvent(new Event('input'));
      }};

      window.mdLinePrefix = function(prefix, placeholder) {{
        if (!ta) return;
        const s = ta.selectionStart, e = ta.selectionEnd;
        const sel = ta.value.substring(s, e) || placeholder;
        const prefixed = sel.split('\\n').map(l => prefix + l).join('\\n');
        ta.value = ta.value.substring(0, s) + prefixed + ta.value.substring(e);
        ta.focus();
        ta.dispatchEvent(new Event('input'));
      }};

      window.mdInsertBlock = function(block) {{
        if (!ta) return;
        const s = ta.selectionStart;
        const lead = (s > 0 && ta.value[s - 1] !== '\\n') ? '\\n\\n' : '';
        ta.value = ta.value.substring(0, s) + lead + block + ta.value.substring(ta.selectionEnd);
        ta.focus();
        ta.dispatchEvent(new Event('input'));
      }};

      window.insertMdTemplate = function(sel) {{
        const key = sel.value;
        if (!key || !MD_TEMPLATES[key]) return;
        if (ta) {{
          ta.value = MD_TEMPLATES[key];
          if (pathInput && (!pathInput.value.trim() || pathInput.value === 'README.md')) {{
            pathInput.value = key;
          }}
          syncMarkdownChrome();
          setEditorMode('split');
          ta.dispatchEvent(new Event('input'));
        }}
        sel.value = '';
      }};

      window.applyLicenseTemplate = function(key) {{
        const tpl = LIC_TEMPLATES[key];
        if (!tpl) return;
        if (pathInput) pathInput.value = tpl.filename || 'LICENSE';
        if (ta) ta.value = tpl.body || '';
        if (msgInput) msgInput.value = 'Add ' + (tpl.filename || 'LICENSE');
        syncMarkdownChrome();
      }};
    }})();
    </script>
    """

    md_display = "flex" if is_md else "none"
    switcher_display = "inline-flex" if is_md else "none"
    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row">
        {ICON_EDIT}
        <h1>{"Add file" if is_new else f"Editing {esc(filepath)}"}</h1>
        <span class="pill" style="font-family:var(--font-mono);">{esc(ref)}</span>
      </div>
      <a class="btn btn-sm" href="{base}">Cancel</a>
    </div>
    {err_html}
    {lic_selector_html}
    <form method="post" action="{base}/commit-file/{quote(ref, safe='')}">
      <div class="editor-shell">
        <div class="editor-topbar">
          <div style="display:flex;align-items:center;gap:8px;flex:1;min-width:220px;">
            <span style="font-family:var(--font-mono);font-size:12px;color:var(--text-muted);">{esc(name)} /</span>
            <input id="editor-filepath" type="text" name="filepath" value="{esc(filepath)}" required placeholder="path/to/file.ext" style="flex:1;max-width:340px;background:var(--bg);border:1px solid var(--border);border-radius:var(--radius-sm);padding:4px 8px;color:var(--text);font-family:var(--font-mono);font-size:12.5px;">
          </div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <select onchange="insertMdTemplate(this)" aria-label="Insert Markdown template" style="background:var(--bg);border:1px solid var(--border);border-radius:var(--radius-sm);padding:4px 8px;color:var(--text);font-size:12px;">
              <option value="">Insert template...</option>
              <option value="README.md">README.md</option>
              <option value="CHANGELOG.md">CHANGELOG.md</option>
              <option value="CONTRIBUTING.md">CONTRIBUTING.md</option>
            </select>
            <div id="editor-pane-switcher" class="pane-switcher" role="group" aria-label="Editor view mode" style="display:{switcher_display};">
              <button type="button" class="pane-btn {'active' if initial_mode == 'write' else ''}" data-mode="write" onclick="setEditorMode('write')">Write</button>
              <button type="button" class="pane-btn {'active' if initial_mode == 'split' else ''}" data-mode="split" onclick="setEditorMode('split')">Split</button>
              <button type="button" class="pane-btn {'active' if initial_mode == 'preview' else ''}" data-mode="preview" onclick="setEditorMode('preview')">Preview</button>
            </div>
          </div>
        </div>

        <div id="editor-md-toolbar" class="editor-md-toolbar" role="toolbar" aria-label="Markdown formatting" style="display:{md_display};">
          <button type="button" class="md-tool-btn" title="Heading 1" onclick="mdLinePrefix('# ', 'Heading')">H1</button>
          <button type="button" class="md-tool-btn" title="Heading 2" onclick="mdLinePrefix('## ', 'Subheading')">H2</button>
          <button type="button" class="md-tool-btn" title="Bold" onclick="mdWrap('**', '**', 'bold')"><strong>B</strong></button>
          <button type="button" class="md-tool-btn" title="Italic" onclick="mdWrap('*', '*', 'italic')"><em>I</em></button>
          <button type="button" class="md-tool-btn" title="Inline Code" onclick="mdWrap('`', '`', 'code')">&lt;/&gt;</button>
          <button type="button" class="md-tool-btn" title="Code Block" onclick="mdInsertBlock('```\\ncode here\\n```\\n')">Block</button>
          <button type="button" class="md-tool-btn" title="Link" onclick="mdWrap('[', '](https://)', 'link text')">Link</button>
          <button type="button" class="md-tool-btn" title="Blockquote" onclick="mdLinePrefix('> ', 'Quote')">Quote</button>
          <button type="button" class="md-tool-btn" title="Bullet List" onclick="mdLinePrefix('- ', 'List item')">List</button>
          <button type="button" class="md-tool-btn" title="Checklist" onclick="mdLinePrefix('- [ ] ', 'Task')">Checklist</button>
          <button type="button" class="md-tool-btn" title="Table" onclick="mdInsertBlock('| Column 1 | Column 2 |\\n| --- | --- |\\n| Value 1 | Value 2 |\\n')">Table</button>
        </div>

        <div id="editor-body" class="editor-body mode-{initial_mode}">
          <div class="editor-write-pane">
            <textarea id="editor-textarea" class="editor-textarea" name="content" spellcheck="false" placeholder="Write code, Markdown, or license text...">{esc(content)}</textarea>
          </div>
          <div class="editor-preview-pane">
            <div id="editor-preview" class="markdown-body">{initial_preview}</div>
          </div>
        </div>
      </div>

      <div class="card" style="padding:16px 18px;margin-top:14px;">
        <div style="display:flex;gap:10px;align-items:flex-end;flex-wrap:wrap;">
          <div class="field" style="flex:1;min-width:240px;margin:0;">
            <label>Commit message</label>
            <input id="editor-commit-msg" type="text" name="message" value="{esc(default_msg)}" required placeholder="Update README.md">
          </div>
          <button class="btn btn-primary" type="submit">Commit changes to {esc(ref)}</button>
        </div>
      </div>
    </form>
    {editor_js}
    """
    return render_page(f"Edit {filepath or 'Add file'} · {owner}/{name}", body, user=user, sub_header=sub_header, prefs=prefs)


def render_profile_settings_page(
    user: dict[str, Any],
    flash: str = "",
    error: str = "",
    prefs: dict[str, Any] | None = None,
) -> str:
    flash_html = f'<div class="alert alert-ok">{esc(flash)}</div>' if flash else ""
    err_html = f'<div class="alert alert-err">{esc(error)}</div>' if error else ""

    uname = user["username"]
    disp = (user.get("display_name") or "").strip()
    bio = (user.get("bio") or "").strip()
    avatar_url = (user.get("avatar_url") or "").strip()
    pronouns = (user.get("pronouns") or "").strip()
    status_text = (user.get("status_text") or "").strip()
    website = (user.get("website") or "").strip()
    company = (user.get("company") or "").strip()
    location = (user.get("location") or "").strip()
    social_links = (user.get("social_links") or "").strip()

    initial = esc((uname[:1] or "U").upper())
    preview_inner = (
        f'<img id="avatar-preview-img" src="{esc(avatar_url)}" alt="{esc(uname)}">'
        if avatar_url
        else f'<span id="avatar-preview-initial">{initial}</span>'
    )

    body = f"""
    <div style="max-width:780px;margin:0 auto;">
      <div class="page-toolbar">
        <div class="page-title-row">
          {ICON_USER}
          <h1>Public Profile</h1>
        </div>
        <a class="btn btn-sm" href="/{quote(uname)}">View profile</a>
      </div>
      {render_settings_tabs("profile", user)}
      {flash_html}
      {err_html}
      <form method="post" action="/settings/profile">
        <div class="profile-settings-grid">
          <div class="card" style="padding:18px 20px;">
            <div class="field">
              <label for="display_name">Name</label>
              <input id="display_name" type="text" name="display_name" value="{esc(disp)}" placeholder="{esc(uname)}" maxlength="120">
            </div>
            <div class="field">
              <label for="bio">Bio</label>
              <textarea id="bio" name="bio" rows="3" placeholder="Tell others a little about yourself" maxlength="500">{esc(bio)}</textarea>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
              <div class="field">
                <label for="pronouns">Pronouns</label>
                <input id="pronouns" type="text" name="pronouns" value="{esc(pronouns)}" placeholder="e.g. he/him, she/her, they/them" maxlength="40">
              </div>
              <div class="field">
                <label for="status_text">Status</label>
                <input id="status_text" type="text" name="status_text" value="{esc(status_text)}" placeholder="e.g. Building Achilles" maxlength="100">
              </div>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
              <div class="field">
                <label for="company">Company</label>
                <input id="company" type="text" name="company" value="{esc(company)}" placeholder="Organization or company" maxlength="100">
              </div>
              <div class="field">
                <label for="location">Location</label>
                <input id="location" type="text" name="location" value="{esc(location)}" placeholder="City, Country" maxlength="100">
              </div>
            </div>
            <div class="field">
              <label for="website">Website URL</label>
              <input id="website" type="text" name="website" value="{esc(website)}" placeholder="https://example.com" maxlength="240">
            </div>
            <div class="field">
              <label for="social_links">Social links</label>
              <textarea id="social_links" name="social_links" rows="3" placeholder="One URL per line&#10;https://github.com/username">{esc(social_links)}</textarea>
              <p class="setting-desc" style="margin-top:4px;">One URL per line. Displayed on your public profile sidebar.</p>
            </div>
            <div class="field">
              <label for="avatar_url">Avatar URL</label>
              <input id="avatar_url" type="text" name="avatar_url" value="{esc(avatar_url)}" placeholder="https://avatars.githubusercontent.com/..." maxlength="500" oninput="updateAvatarPreview(this.value)">
            </div>
            <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:6px;">
              <button class="btn btn-primary" type="submit">Update profile</button>
              <a class="btn btn-ghost btn-sm" href="/{quote(uname)}">Cancel</a>
            </div>
          </div>

          <div class="profile-preview-card">
            <div id="avatar-preview-box" class="profile-preview-avatar">{preview_inner}</div>
            <div>
              <div style="font-size:15px;font-weight:600;color:var(--text);">{esc(disp or uname)}</div>
              <div style="font-size:12.5px;color:var(--text-muted);">@{esc(uname)}{f' &middot; {esc(pronouns)}' if pronouns else ''}</div>
            </div>
            <div style="font-size:11.5px;color:var(--text-muted);line-height:1.45;">
              Circular avatar preview. Paste any image URL to update your profile picture.
            </div>
          </div>
        </div>
      </form>
    </div>
    <script>
    function updateAvatarPreview(val) {{
      const box = document.getElementById('avatar-preview-box');
      if (!box) return;
      const trimmed = (val || '').trim();
      if (trimmed && /^https?:\\/\\//i.test(trimmed)) {{
        box.innerHTML = '';
        const img = document.createElement('img');
        img.src = trimmed;
        img.alt = {json.dumps(uname)};
        box.appendChild(img);
      }} else {{
        box.textContent = {json.dumps((uname[:1] or "U").upper())};
      }}
    }}
    </script>
    """
    return render_page("Edit Profile · Settings", body, user=user, prefs=prefs, active_nav="settings")


def render_pins_settings_page(
    user: dict[str, Any],
    candidate_repos: list[dict[str, Any]],
    pinned_ids: list[int],
    flash: str = "",
    error: str = "",
    prefs: dict[str, Any] | None = None,
) -> str:
    flash_html = f'<div class="alert alert-ok">{esc(flash)}</div>' if flash else ""
    err_html = f'<div class="alert alert-err">{esc(error)}</div>' if error else ""
    uname = user["username"]
    pinned_set = set(pinned_ids)

    if candidate_repos:
        rows: list[str] = []
        for r in candidate_repos:
            rid = int(r["id"])
            checked = "checked" if rid in pinned_set else ""
            vis = '<span class="pill">Private</span>' if r["is_private"] else '<span class="pill">Public</span>'
            desc = (r.get("description") or "").strip()
            desc_html = f'<div class="org-desc-clamp" style="margin-top:2px;">{esc(desc)}</div>' if desc else ""
            rows.append(
                f"""
                <label class="pin-check-item">
                  <input type="checkbox" name="repo_id" value="{rid}" {checked} onchange="enforcePinLimit(this)">
                  <div style="flex:1;min-width:0;">
                    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
                      <span style="display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:600;color:var(--text);">
                        {ICON_REPO}
                        <span><span style="color:var(--text-muted);font-weight:400;">{esc(r['owner'])}/</span>{esc(r['name'])}</span>
                      </span>
                      {vis}
                    </div>
                    {desc_html}
                  </div>
                </label>
                """
            )
        list_html = f'<div class="card pin-check-list">{"".join(rows)}</div>'
    else:
        list_html = '<div class="card empty-state">No repositories available to pin yet.</div>'

    body = f"""
    <div style="max-width:720px;margin:0 auto;">
      <div class="page-toolbar">
        <div class="page-title-row">
          {ICON_PIN}
          <h1>Customize Pinned Repositories</h1>
        </div>
        <a class="btn btn-sm" href="/{quote(uname)}">Back to profile</a>
      </div>
      {render_settings_tabs("pins", user)}
      {flash_html}
      {err_html}
      <form method="post" action="/settings/pins">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px;">
          <span style="font-size:12.5px;color:var(--text-secondary);">Select up to 6 repositories from your account or organizations to showcase on your profile.</span>
          <span id="pin-counter" class="pill num" style="flex-shrink:0;">{len(pinned_set)} / 6 selected</span>
        </div>
        {list_html}
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:14px;">
          <button class="btn btn-primary" type="submit">Save pins</button>
          <a class="btn btn-ghost btn-sm" href="/{quote(uname)}">Cancel</a>
        </div>
      </form>
    </div>
    <script>
    function enforcePinLimit(changed) {{
      const boxes = Array.from(document.querySelectorAll('input[name="repo_id"]'));
      const checked = boxes.filter(b => b.checked);
      if (checked.length > 6 && changed) {{
        changed.checked = false;
      }}
      const finalCount = boxes.filter(b => b.checked).length;
      const counter = document.getElementById('pin-counter');
      if (counter) counter.textContent = finalCount + ' / 6 selected';
      boxes.forEach(b => {{
        if (!b.checked) b.disabled = (finalCount >= 6);
        else b.disabled = false;
      }});
    }}
    enforcePinLimit(null);
    </script>
    """
    return render_page("Customize Pins · Settings", body, user=user, prefs=prefs, active_nav="settings")
