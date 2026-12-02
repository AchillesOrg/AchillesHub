function _copyString(text, onDone) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(onDone).catch(() => {
      _copyFallback(text);
      onDone();
    });
  } else {
    _copyFallback(text);
    onDone();
  }
}
function _copyFallback(text) {
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.setAttribute('readonly', '');
  ta.style.position = 'fixed';
  ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand('copy'); } catch (e) {}
  document.body.removeChild(ta);
}
const _COPY_ICON_SVG = '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="5" width="9" height="9" rx="1.5"/><path d="M11 5V3.5A1.5 1.5 0 0 0 9.5 2h-6A1.5 1.5 0 0 0 2 3.5v6A1.5 1.5 0 0 0 3.5 11H5"/></svg>';
const _CHECK_ICON_SVG = '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8.5l3.2 3.2L13 4.5"/></svg>';
function copyCodeBlock(btn) {
  const wrap = btn.closest('.md-code-wrap');
  const code = wrap && wrap.querySelector('pre code');
  if (!code) return;
  const text = code.innerText.replace(/\n$/, '');
  _copyString(text, () => {
    btn.classList.add('is-copied');
    btn.innerHTML = _CHECK_ICON_SVG;
    btn.setAttribute('title', 'Copied');
    clearTimeout(btn._copyTimer);
    btn._copyTimer = setTimeout(() => {
      btn.classList.remove('is-copied');
      btn.innerHTML = _COPY_ICON_SVG;
      btn.setAttribute('title', 'Copy');
    }, 1600);
  });
}
function copyBlobCode(btn) {
  const card = btn.closest('.card');
  const cells = card ? card.querySelectorAll('.code-table tr td:nth-child(2)') : [];
  if (!cells.length) return;
  const lines = [];
  cells.forEach((td) => { lines.push(td.textContent); });
  _copyString(lines.join('\n'), () => {
    const orig = btn.textContent;
    btn.textContent = 'Copied';
    setTimeout(() => { btn.textContent = orig; }, 1500);
  });
}
function copyCloneUrl(btn) {
  const input = btn.parentElement.querySelector('input');
  if (!input) return;
  const text = input.value;
  const done = () => {
    const orig = btn.textContent;
    btn.textContent = 'Copied';
    btn.classList.add('copied');
    setTimeout(() => {
      btn.textContent = orig;
      btn.classList.remove('copied');
    }, 1500);
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(() => {
      input.select();
      document.execCommand('copy');
      done();
    });
  } else {
    input.select();
    document.execCommand('copy');
    done();
  }
}

function toggleExplain(btn) {
  const drawer = document.getElementById('explain-drawer');
  if (!drawer) return;
  const isOpen = drawer.classList.toggle('open');
  btn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
  btn.textContent = isOpen ? 'Hide Explain' : 'Explain';
}

function toggleAboutEdit() {
  const form = document.getElementById('about-edit-form');
  const txt = document.getElementById('about-desc-text');
  if (!form) return;
  const open = form.style.display === 'none' || !form.style.display;
  form.style.display = open ? 'block' : 'none';
  if (txt) txt.style.display = open ? 'none' : 'block';
  if (open) {
    const inp = form.querySelector('input[name="description"]');
    if (inp) inp.focus();
  }
}

function toggleSidebar() {
  document.body.classList.toggle('sidebar-open');
}

function closeSidebar() {
  document.body.classList.remove('sidebar-open');
}

function toggleAvatarMenu(btn) {
  const menu = btn.closest('.avatar-menu');
  if (!menu) return;
  const isOpen = menu.classList.toggle('open');
  btn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
}

function closeAvatarMenus() {
  document.querySelectorAll('.avatar-menu.open').forEach(function(m) {
    m.classList.remove('open');
    const btn = m.querySelector('.avatar-trigger');
    if (btn) btn.setAttribute('aria-expanded', 'false');
  });
  document.querySelectorAll('details.download-menu[open], details.ref-menu[open]').forEach(function(d) {
    d.removeAttribute('open');
  });
}

function switchRefTab(btn, tab) {
  const pop = btn.closest('.ref-popover');
  if (!pop) return;
  pop.querySelectorAll('.ref-tab').forEach(function(b) {
    b.classList.toggle('active', b.dataset.tab === tab);
  });
  pop.querySelectorAll('.ref-list').forEach(function(list) {
    list.style.display = list.dataset.tab === tab ? 'block' : 'none';
  });
}

function filterRefList(input) {
  const pop = input.closest('.ref-popover');
  if (!pop) return;
  const q = (input.value || '').trim().toLowerCase();
  pop.querySelectorAll('.ref-item').forEach(function(el) {
    const name = (el.dataset.refName || '').toLowerCase();
    el.style.display = !q || name.indexOf(q) >= 0 ? 'flex' : 'none';
  });
}

function toggleInlineCommentForm(btn) {
  const targetId = btn.getAttribute('data-target');
  const form = targetId ? document.getElementById(targetId) : null;
  if (!form) return;
  const show = form.style.display === 'none' || !form.style.display;
  form.style.display = show ? 'block' : 'none';
  if (show) {
    const ta = form.querySelector('textarea');
    if (ta) ta.focus();
  }
}

document.addEventListener('click', function(e) {
  if (!e.target.closest('.avatar-menu')) {
    document.querySelectorAll('.avatar-menu.open').forEach(function(m) {
      m.classList.remove('open');
      const btn = m.querySelector('.avatar-trigger');
      if (btn) btn.setAttribute('aria-expanded', 'false');
    });
  }
  if (!e.target.closest('details.download-menu')) {
    document.querySelectorAll('details.download-menu[open]').forEach(function(d) {
      d.removeAttribute('open');
    });
  }
  if (!e.target.closest('details.ref-menu')) {
    document.querySelectorAll('details.ref-menu[open]').forEach(function(d) {
      d.removeAttribute('open');
    });
  }
});

document.addEventListener('keydown', function(e) {
  if (e.key === 'Escape') {
    closeSidebar();
    closeAvatarMenus();
  }
});
