/*
 * The VCR: a hidden panel for updating the shelf from the browser.
 *
 * Type "vcr" anywhere on the page (or open the page with #vcr on the end, for phones),
 * drop in a PassThePopcorn ratings CSV, and it:
 *   - keeps only films rated in this shelf's year ("year" in the shelf's data file: films.json, or films-2025.json on ?shelf=2025),
 *   - matches them to the shelf by IMDb id (no fuzzy title matching),
 *   - looks up new films on TMDB (poster, runtime, director, genres), with every poster TMDB has to choose from,
 *   - lets you say when each was really watched (a date, a year, or the Vault), which decides its shelf,
 *   - lets you drag a box around the title lettering on each new poster,
 *   - commits films.json + the new posters to GitHub in one commit. Pages redeploys in about a minute.
 *
 * In a browser with the GitHub token saved, a pulled-out tape also gets a "Re-mark spine" button:
 * redraw the title boxes on its poster, watch the spine update, and save. Edits queue up and
 * are saved together in one commit.
 *
 * Needs a GitHub fine-grained token (this repo only, Contents: read and write) and a TMDB key.
 * Both are kept in this browser's localStorage only; nothing is written to the repo.
 */
(() => {
  'use strict';

  const REPO = 'niddy1/viewings', BRANCH = 'main';
  const KEYS = { gh: 'vcr.githubToken', tmdb: 'vcr.tmdbKey' };
  const store = {
    get: (k) => { try { return localStorage.getItem(k) || ''; } catch { return ''; } },
    set: (k, v) => { try { v ? localStorage.setItem(k, v) : localStorage.removeItem(k); } catch {} },
  };

  /* ---------- trigger: type v-c-r, or #vcr in the URL ---------- */
  let typed = '';
  document.addEventListener('keydown', (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey || e.key.length !== 1) return;
    const t = e.target;
    if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) return;
    typed = (typed + e.key.toLowerCase()).slice(-3);
    if (typed === 'vcr') { typed = ''; open(); }
  });
  window.addEventListener('hashchange', () => { if (location.hash === '#vcr') open(); });
  // opened at the end of the file, once everything below is defined

  /* ---------- small helpers ---------- */
  const h = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  const slug = (s) => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const r10Of = (f) => (f.rating10 != null ? f.rating10 : (f.rating || 0) * 2);
  const starsOf = (r10) => Math.round(r10) / 2; // PTP's 10-point scale onto half stars (8.5 -> 4.5, 7.5 -> 4)
  const fmt = (iso) => { const d = new Date(iso + 'T12:00:00'); return isNaN(d) ? iso : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }); };
  const englishTitle = (t) => { const p = t.split(/\s+AKA\s+/); return (p[1] || p[0]).trim(); }; // "Gisaengchung AKA Parasite" -> "Parasite"

  function parseCSV(text) {
    const rows = []; let row = [], cur = '', q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) {
        if (c === '"' && text[i + 1] === '"') { cur += '"'; i++; }
        else if (c === '"') q = false;
        else cur += c;
      } else if (c === '"') q = true;
      else if (c === ',') { row.push(cur); cur = ''; }
      else if (c === '\n' || c === '\r') {
        if (c === '\r' && text[i + 1] === '\n') i++;
        row.push(cur); cur = ''; if (row.some((v) => v.trim())) rows.push(row); row = [];
      } else cur += c;
    }
    if (cur || row.length) { row.push(cur); if (row.some((v) => v.trim())) rows.push(row); }
    return rows.map((r) => r.map((v) => v.trim()));
  }

  /* ---------- APIs ---------- */
  async function gh(path, opts = {}) {
    const token = store.get(KEYS.gh);
    if (!token) throw new Error('Add a GitHub token first.');
    // no-store: GitHub lets browsers reuse an answer for a minute, so a second save within that minute used to be built on
    // the commit before last and refused.
    const res = await fetch(`https://api.github.com/repos/${REPO}${path}`, {
      cache: 'no-store', ...opts,
      headers: { Authorization: `Bearer ${token}`, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28', ...(opts.headers || {}) },
    });
    if (!res.ok) {
      const msg = (await res.json().catch(() => ({}))).message || res.statusText;
      throw new Error(res.status === 401 ? 'GitHub rejected the token (expired or mistyped?).' : `GitHub ${res.status}: ${msg}`);
    }
    return res;
  }
  const ghJSON = (path, body, method = 'POST') => gh(path, { method, body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } }).then((r) => r.json());

  async function tmdb(endpoint, params = {}) {
    const key = store.get(KEYS.tmdb);
    if (!key) throw new Error('Add a TMDB key first.');
    const url = new URL('https://api.themoviedb.org/3' + endpoint);
    const headers = {};
    if (key.length > 40) headers.Authorization = `Bearer ${key}`; else url.searchParams.set('api_key', key);
    for (const [k, v] of Object.entries(params)) if (v != null) url.searchParams.set(k, v);
    const res = await fetch(url, { headers });
    if (!res.ok) throw new Error(res.status === 401 ? 'TMDB rejected the key.' : `TMDB ${res.status}`);
    return res.json();
  }

  // A shelf file straight from GitHub (so a stale Pages deploy can't undo an earlier update).
  // at: the branch, or one commit, so a save edits exactly the version it is built on.
  async function loadShelf(path = DATA(), at = BRANCH) {
    if (store.get(KEYS.gh)) {
      return (await gh(`/contents/${path}?ref=${at}`, { headers: { Accept: 'application/vnd.github.raw+json' } })).json();
    }
    return (await fetch(path, { cache: 'no-cache' })).json();
  }
  const shelfName = (d) => (d.vault ? `Vault ${d.vault}` : String(d.year));

  // One commit on BRANCH. files: [{ path, content }] for text, [{ path, blob }] for binary.
  async function commitFiles(message, files, base, progress = () => {}) {
    const head = await (await gh(`/git/commits/${base}`)).json();
    const tree = [];
    for (let i = 0; i < files.length; i++) {
      const f = files[i];
      if (f.blob) {
        progress(i, files.length);
        const b = await ghJSON('/git/blobs', { content: await toBase64(f.blob), encoding: 'base64' });
        tree.push({ path: f.path, mode: '100644', type: 'blob', sha: b.sha });
      } else tree.push({ path: f.path, mode: '100644', type: 'blob', content: f.content });
    }
    const newTree = await ghJSON('/git/trees', { base_tree: head.tree.sha, tree });
    const commit = await ghJSON('/git/commits', { message, tree: newTree.sha, parents: [base] });
    try { await ghJSON(`/git/refs/heads/${BRANCH}`, { sha: commit.sha }, 'PATCH'); }
    catch (e) {
      const moved = /fast.?forward/i.test(e.message);
      throw Object.assign(new Error(moved ? 'GitHub is busy with another save. Wait a moment and try again.' : e.message), { moved });
    }
    return commit;
  }
  // Every save goes through here. edit(read) reads the files it needs with read(path), at the newest commit, and returns
  // { message, files, progress }. If something else is committed in between (another note, the pages robot), it all runs
  // again on top of that, so nothing is refused and nobody's change is undone.
  async function save(edit) {
    for (let n = 0; ; n++) {
      const base = (await (await gh(`/git/ref/heads/${BRANCH}`)).json()).object.sha;
      const { message, files, progress } = await edit((path) => loadShelf(path, base));
      try { return await commitFiles(message, files, base, progress); }
      catch (e) { if (!e.moved || n >= 5) throw e; await new Promise((r) => setTimeout(r, 400 * 2 ** n)); }
    }
  }
  // The shelf on show (?shelf=2025) has its own data file; app.js says which.
  // The Whole Store (?shelf=all) is built from every shelf file and has none of its own: never read or commit there.
  const DATA = () => {
    if (window.viewings && window.viewings.arrivals) throw new Error('The rec list holds films not seen yet, so nothing is rated or re-marked here. Open a year shelf.');
    if (window.viewings && window.viewings.all) throw new Error('The Whole Store is every shelf at once, so nothing is saved from here. Open a year shelf to add ratings, or the tape\u2019s own shelf to re-mark it.');
    return (window.viewings && window.viewings.dataFile) || 'films.json';
  };
  const filmKey = (f) => f.imdb || `${f.title}|${f.year}`;

  const toBase64 = (blob) => new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(',')[1]);
    r.onerror = reject;
    r.readAsDataURL(blob);
  });

  /* ---------- panel ---------- */
  let root, out, goBtn, state = null;

  function open() {
    if (!root) build();
    root.classList.add('open');
    root.setAttribute('aria-hidden', 'false');
    renderKeys();
  }
  function close() {
    root.classList.remove('open');
    root.setAttribute('aria-hidden', 'true');
    if (location.hash === '#vcr') history.replaceState(null, '', location.pathname + location.search);
  }

  function build() {
    root = h('div', 'vcr'); root.setAttribute('aria-hidden', 'true');
    const backdrop = h('div', 'vcr-backdrop'); backdrop.addEventListener('click', close);
    const box = h('div', 'vcr-box'); box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', 'Update the shelf');

    const top = h('div', 'vcr-top');
    top.append(h('span', 'vcr-led'), h('h2', null, 'VCR'), h('span', 'vcr-mode', 'REC'));
    const x = h('button', 'vcr-x', '×'); x.type = 'button'; x.setAttribute('aria-label', 'Close'); x.addEventListener('click', close);
    top.append(x);

    const keys = h('div', 'vcr-keys');

    const drop = h('label', 'vcr-drop');
    const file = h('input'); file.type = 'file'; file.accept = '.csv,text/csv';
    drop.append(h('strong', null, 'Insert ratings CSV'), h('span', null, 'Your PassThePopcorn ratings export. Click, or drop it here.'), file);
    file.addEventListener('change', () => file.files[0] && readFile(file.files[0]));
    drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('over'); });
    drop.addEventListener('dragleave', () => drop.classList.remove('over'));
    drop.addEventListener('drop', (e) => { e.preventDefault(); drop.classList.remove('over'); if (e.dataTransfer.files[0]) readFile(e.dataTransfer.files[0]); });

    const arr = window.viewings && window.viewings.arrivals ? arrivalAdder() : null; // on Recommendations: add a film to the list
    out = h('div', 'vcr-out');
    const foot = h('div', 'vcr-foot');
    goBtn = h('button', 'vcr-go', '● Record to shelf'); goBtn.type = 'button'; goBtn.disabled = true;
    goBtn.addEventListener('click', record);
    foot.append(goBtn);

    box.append(top, keys, ...(arr ? [arr] : []), drop, out, foot);
    root.append(backdrop, box);
    document.body.append(root);
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && root.classList.contains('open')) { e.stopPropagation(); close(); } }, true);
  }

  function renderKeys() {
    const keys = root.querySelector('.vcr-keys');
    keys.textContent = '';
    const have = store.get(KEYS.gh) && store.get(KEYS.tmdb);
    const det = h('details'); det.open = !have;
    det.append(h('summary', null, have ? 'Keys saved in this browser' : 'Keys (saved in this browser only)'));
    const field = (label, k, help) => {
      const l = h('label', 'vcr-field');
      const i = h('input'); i.type = 'password'; i.autocomplete = 'off'; i.spellcheck = false; i.value = store.get(k); i.placeholder = help;
      i.addEventListener('change', () => { store.set(k, i.value.trim()); syncSpineButton(); syncNoteButtons(); });
      l.append(h('span', null, label), i);
      return l;
    };
    det.append(
      field('GitHub token', KEYS.gh, 'fine-grained, viewings repo, Contents: read & write'),
      field('TMDB key', KEYS.tmdb, 'v3 API key or v4 read token'),
    );
    const forget = h('button', 'vcr-link', 'Forget both'); forget.type = 'button';
    forget.addEventListener('click', () => { store.set(KEYS.gh, ''); store.set(KEYS.tmdb, ''); renderKeys(); syncSpineButton(); syncNoteButtons(); });
    det.append(forget);
    keys.append(det);
  }

  const status = (msg, cls = '') => { const p = h('p', 'vcr-status ' + cls, msg); out.append(p); return p; };

  /* ---------- 1. read the CSV and work out what changes ---------- */
  async function readFile(fileObj) {
    out.textContent = ''; goBtn.disabled = true; state = null;
    try {
      const rows = parseCSV(await fileObj.text());
      const head = (rows.shift() || []).map((v) => v.replace(/^﻿/, ''));
      const col = (n) => head.indexOf(n);
      const iT = col('Title'), iR = col('Rating10'), iW = col('WatchedDate'), iI = col('ImdbID');
      if ([iT, iR, iW, iI].includes(-1)) {
        throw new Error(head.includes('Watched Date')
          ? 'That looks like a Letterboxd export. This wants the PassThePopcorn ratings CSV (Title, Rating10, WatchedDate, ImdbID).'
          : 'Missing columns. Expected Title, Rating10, WatchedDate, ImdbID.');
      }
      // Every shelf is read: a re-rating can be for a film on any of them (the Vault included).
      // New films are only added to the year shelf that's open.
      const V = window.viewings || {};
      const openFile = V.all || V.arrivals ? null : DATA();
      const paths = [...new Set([...(V.shelfFiles || []), ...(openFile ? [openFile] : [])])];
      const loading = status('Reading every shelf…');
      const shelves = new Map(await Promise.all(paths.map(async (p) => [p, await loadShelf(p)])));
      loading.remove();
      const data = openFile ? shelves.get(openFile) : null;
      const year = data && !data.vault ? String(data.year || new Date().getFullYear()) : null;

      // Per film, its latest row in the CSV (the rating to show), and this year's rows (new tapes for this shelf).
      // A re-rating never moves a tape: the watched date it was shelved under stays, whatever date PTP now gives it.
      const latest = new Map(), byId = new Map();
      const excluded = await fetch('data/excluded.json').then((r) => (r.ok ? r.json() : {})).catch(() => ({})); // kept off every shelf
      for (const r of rows) {
        const id = (r[iI] || '').trim(), watched = (r[iW] || '').slice(0, 10);
        if (!/^tt\d+$/.test(id) || excluded[id]) continue;
        const e = { imdb: id, csvTitle: r[iT], r10: Number(r[iR]) || 0, watched };
        const prev = latest.get(id);
        if (!prev || watched > prev.watched) latest.set(id, e);
        if (year && watched.startsWith(year) && (!byId.has(id) || watched > byId.get(id).watched)) byId.set(id, e);
      }

      // a film already on any shelf is never new, even if PTP now dates it this year
      const everywhere = new Set();
      for (const d of shelves.values()) for (const f of d.films || []) if (f.imdb) everywhere.add(f.imdb);
      const adds = [...byId.values()].filter((e) => !everywhere.has(e.imdb));
      const updates = [], missing = [];
      for (const [path, d] of shelves) {
        for (const f of d.films || []) {
          const e = f.imdb && latest.get(f.imdb);
          if (!e) missing.push({ path, f, shelf: shelfName(d) });
          else if (r10Of(f) !== e.r10 || f.rating10 == null) updates.push({ path, f, shelf: shelfName(d), r10: e.r10 });
        }
      }
      adds.sort((a, b) => a.watched.localeCompare(b.watched));
      // In January the front page is still last year's shelf: say so when the CSV has films for a newer one.
      const later = new Map();
      if (year) for (const e of latest.values()) {
        const y = e.watched.slice(0, 4);
        if (y > year && !everywhere.has(e.imdb) && (V.shelfFiles || []).includes(`films-${y}.json`)) later.set(y, (later.get(y) || 0) + 1);
      }

      state = { shelves, openFile, data, year, adds, updates, missing, remove: new Set() };
      renderPlan();
      const st = state;
      if (adds.length) await lookUpNew();
      if (state !== st) return;
      state.looked = true; syncGo();
      if (!adds.length && !updates.length) status(`Nothing to record. Every shelf already matches your ratings${year ? `, and every ${year} film is on this one` : ''}.`, 'ok');
      for (const [y, n] of later) {
        const p = status(`${n} new film${n > 1 ? 's' : ''} from ${y} in this CSV. `, 'ok'), a = h('a', null, `Open the ${y} shelf to record ${n > 1 ? 'them' : 'it'}`);
        a.href = `${y}/#vcr`; p.append(a);
      }
    } catch (e) {
      status(e.message, 'err');
    }
  }

  function renderPlan() {
    const { year, adds, updates, missing } = state;
    out.textContent = '';
    status(year
      ? `Films rated in ${year}: ${adds.length} new. On every shelf: ${updates.length} with a changed rating.`
      : `On every shelf: ${updates.length} with a changed rating. (New films are added from a year shelf.)`);

    if (updates.length) {
      const d = h('details', 'vcr-list');
      d.open = true;
      d.append(h('summary', null, `${updates.length} new rating${updates.length > 1 ? 's' : ''} (watch dates and shelves stay as they are)`));
      const ul = h('ul');
      updates.forEach((u) => ul.append(h('li', null, `${u.f.title}  ·  ${u.f.rating10 == null ? '' : `${r10Of(u.f)} → `}${u.r10}  ·  ${u.shelf}`)));
      d.append(ul);
      out.append(d);
    }

    if (missing.length) {
      const d = h('details', 'vcr-list');
      d.append(h('summary', null, `${missing.length} on a shelf but not in this CSV (kept unless you tick them)`));
      const ul = h('ul');
      missing.forEach((m) => {
        const li = h('li'); const l = h('label');
        const c = h('input'); c.type = 'checkbox';
        c.addEventListener('change', () => { c.checked ? state.remove.add(m.f) : state.remove.delete(m.f); syncGo(); });
        l.append(c, document.createTextNode(` remove ${m.f.title} (${m.shelf})`));
        li.append(l); ul.append(li);
      });
      d.append(ul);
      out.append(d);
    }

    if (adds.length) {
      out.append(h('p', 'vcr-hint', 'New tapes. Drag a box around each line of the title lettering on the poster, top line first. Skip it and the spine prints the title in a typeface instead.'));
      state.cards = h('div', 'vcr-cards');
      out.append(state.cards);
    }
  }

  /* ---------- 2. look up new films on TMDB ---------- */
  // The first YouTube trailer on TMDB's list (official ones first) that still exists. YouTube's
  // thumbnail answers for "exists" (a removed video's is 120px wide), as its oEmbed can't be read from another site.
  async function trailerOf(d) {
    const list = ((d.videos || {}).results || []).filter((v) => v.site === 'YouTube' && v.type === 'Trailer')
      .sort((a, b) => !!b.official - !!a.official);
    for (const v of list) {
      const there = await new Promise((done) => {
        const im = new Image(), t = setTimeout(() => done(true), 4000); // no answer: take TMDB's word for it
        im.onload = () => { clearTimeout(t); done(im.naturalWidth > 120); };
        im.onerror = () => { clearTimeout(t); done(false); };
        im.src = `https://i.ytimg.com/vi/${v.key}/mqdefault.jpg`;
      });
      if (there) return v.key;
    }
    return undefined;
  }
  /* When it was watched, and so which shelf it goes on. The CSV only knows the day it was rated; each new tape's card can
     say otherwise: another date, just a year, or "years ago" (the Vault, shelved by decade of release, no date). */
  const today = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
  function placeOf(e) { // -> { path, label, watched } or { problem }
    const find = (test) => [...state.shelves].find(([, d]) => test(d));
    if (e.when === 'vault') {
      const y = e.film && e.film.year, hit = y && find((d) => d.vault && d.decade === Math.floor(y / 10) * 10);
      return hit ? { path: hit[0], label: shelfName(hit[1]), watched: '' } : { problem: y ? `The Vault has no shelf for a film from ${y}.` : 'No release year on file, so the Vault can’t shelve it.' };
    }
    const v = e.when === 'year' ? e.seenYear : e.seenDate, y = String(v || '').slice(0, 4);
    if (!(e.when === 'year' ? /^\d{4}$/ : /^\d{4}-\d\d-\d\d$/).test(v || '')) return { problem: e.when === 'year' ? 'Which year?' : 'Which day?' };
    if (v > (e.when === 'year' ? today().slice(0, 4) : today())) return { problem: 'That hasn’t happened yet.' };
    const hit = find((d) => !d.vault && String(d.year) === y);
    return hit ? { path: hit[0], label: y, watched: v } : { problem: y < '2016' ? 'The year shelves start at 2016. Anything before goes in the Vault.' : `There’s no ${y} shelf.` };
  }
  const syncGo = () => {
    const s = state;
    goBtn.disabled = !s || !s.looked || !(s.adds.length || s.updates.length || s.remove.size) || s.adds.some((e) => e.film && placeOf(e).problem);
  };
  function whenPicker(e) {
    const wrap = h('div', 'vcr-when'), chips = h('div', 'vcr-chips'), says = h('span', 'vcr-dim');
    const date = h('input'), year = h('input');
    date.type = 'date'; date.min = '2016-01-01'; date.max = today(); date.value = e.seenDate; date.setAttribute('aria-label', 'Date watched');
    year.type = 'number'; year.min = 2016; year.max = today().slice(0, 4); year.value = e.seenYear; year.setAttribute('aria-label', 'Year watched');
    const draw = () => {
      [...chips.children].forEach((c) => { const on = c.dataset.when === e.when; c.classList.toggle('on', on); c.setAttribute('aria-pressed', on); });
      date.hidden = e.when !== 'date'; year.hidden = e.when !== 'year';
      const p = placeOf(e);
      says.className = p.problem ? 'vcr-warn' : 'vcr-dim';
      says.textContent = p.problem || `Goes on the ${p.label} shelf${e.when === 'date' && e.seenDate === e.watched ? ' (the day you rated it)' : ''}`;
      syncGo();
    };
    [['date', 'On a date'], ['year', 'Just the year'], ['vault', 'Years ago: the Vault']].forEach(([k, label]) => {
      const c = h('button', 'vcr-chip', label); c.type = 'button'; c.dataset.when = k;
      c.addEventListener('click', () => { e.when = k; draw(); }); chips.append(c);
    });
    date.addEventListener('input', () => { e.seenDate = date.value; draw(); });
    year.addEventListener('input', () => { e.seenYear = year.value; draw(); });
    wrap.append(h('span', 'vcr-label', 'Watched'), chips, date, year, says);
    draw();
    return wrap;
  }

  /* Every poster TMDB has for a film: its own choice first, then English, the film's own language, the rest, and the ones
     with no lettering last (nothing on them to make a spine title from). Picking one swaps it in on the card. */
  const POSTERS_SHOWN = 12;
  function postersOf(d) {
    const own = d.original_language, seen = new Set();
    const rank = (p) => (p.file_path === d.poster_path ? 0 : p.iso_639_1 === 'en' ? 1 : !p.iso_639_1 || p.iso_639_1 === 'xx' ? 4 : p.iso_639_1 === own ? 2 : 3);
    return [...(d.poster_path ? [{ file_path: d.poster_path, first: true }] : []), ...((d.images || {}).posters || [])]
      .filter((p) => p.file_path && !seen.has(p.file_path) && seen.add(p.file_path))
      .map((p) => ({ ...p, r: rank(p) })).sort((a, b) => a.r - b.r || (b.vote_average || 0) - (a.vote_average || 0) || (b.vote_count || 0) - (a.vote_count || 0));
  }
  async function getPoster(path) {
    const img = await fetch(`https://image.tmdb.org/t/p/w780${path}`);
    if (!img.ok) throw new Error(img.status);
    return img.blob();
  }
  // use(path, blob): what to do with the one picked. now: the path on the card already.
  function posterPicker(list, now, use) {
    const wrap = h('div', 'vcr-posters'), btn = h('button', 'vcr-link'), grid = h('div', 'vcr-poster-grid'), more = h('button', 'vcr-link'), says = h('span', 'vcr-warn');
    const label = () => { btn.textContent = grid.hidden ? `Choose from ${list.length} posters` : 'Close the posters'; };
    let shown = 0, asked = 0;
    const names = (() => { try { return new Intl.DisplayNames(['en'], { type: 'language' }); } catch { return null; } })();
    const lang = (c) => { if (!c || c === 'xx') return 'no lettering'; try { return names ? names.of(c) : c; } catch { return c; } };
    const mark = () => grid.querySelectorAll('button').forEach((b) => { const on = b.dataset.path === now; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); });
    const add = (n) => {
      list.slice(shown, shown + n).forEach((p) => {
        const b = h('button', 'vcr-poster-pick'), im = h('img'), what = p.first && !p.iso_639_1 ? 'TMDB’s pick' : lang(p.iso_639_1);
        b.type = 'button'; b.dataset.path = p.file_path; im.loading = 'lazy'; im.alt = ''; im.src = `https://image.tmdb.org/t/p/w185${p.file_path}`;
        b.append(im, h('span', null, what));
        b.addEventListener('click', async () => {
          const n = ++asked; says.textContent = ''; b.classList.add('busy');
          try { const blob = await getPoster(p.file_path); if (n === asked) { now = p.file_path; use(p.file_path, blob); } }
          catch { if (n === asked) says.textContent = 'Couldn’t download that one. Try again, or another.'; }
          b.classList.remove('busy'); mark();
        });
        grid.append(b);
      });
      shown = Math.min(list.length, shown + n);
      more.hidden = grid.hidden || shown >= list.length; more.textContent = `Show more (${list.length - shown} left)`;
      mark();
    };
    btn.type = more.type = 'button'; grid.hidden = more.hidden = true; label();
    btn.addEventListener('click', () => { grid.hidden = !grid.hidden; if (!shown) add(POSTERS_SHOWN); more.hidden = grid.hidden || shown >= list.length; label(); });
    more.addEventListener('click', () => add(POSTERS_SHOWN * 2));
    wrap.append(btn, grid, more, says);
    return wrap;
  }

  async function lookUpNew() {
    // a film from the Rec List keeps the poster its spine was made from (see record()), so there is nothing to choose
    const list = await loadShelf(ARRIVALS()).catch(() => null);
    const spined = new Set(((list && list.films) || []).filter((f) => f.poster && !/^https:/.test(f.poster)).map((f) => f.imdb));
    const st = state; // another CSV may go in while this one is being looked up
    for (const e of st.adds) {
      if (state !== st) return;
      e.when = 'date'; e.seenDate = e.watched; e.seenYear = e.watched.slice(0, 4);
      const card = h('div', 'vcr-card');
      const info = h('div', 'vcr-info');
      info.append(h('strong', null, englishTitle(e.csvTitle)), h('span', null, `${e.r10} / 10 · ${fmt(e.watched)} · looking up…`));
      card.append(info);
      state.cards.append(card);
      try {
        const found = await tmdb(`/find/${e.imdb}`, { external_source: 'imdb_id' });
        let kind = 'movie', hit = (found.movie_results || [])[0];
        if (!hit) { hit = (found.tv_results || [])[0]; kind = 'tv'; }
        if (!hit) throw new Error('not on TMDB');
        const d = await tmdb(`/${kind}/${hit.id}`, { append_to_response: 'credits,videos,images' });
        const title = d.title || d.name || englishTitle(e.csvTitle);
        const year = Number((d.release_date || d.first_air_date || '').slice(0, 4)) || undefined;
        const director = kind === 'tv' ? (d.created_by || [])[0] : (d.credits?.crew || []).find((c) => c.job === 'Director');
        e.film = {
          title, year,
          rating: starsOf(e.r10), rating10: e.r10, watched: e.watched,
          tmdb: d.id, tmdbKind: kind,
          runtime: (kind === 'tv' ? (d.episode_run_time || [])[0] : d.runtime) || undefined,
          director: director ? director.name : undefined,
          genres: (d.genres || []).map((g) => g.name),
          imdb: e.imdb,
          poster: '',
          trailer: await trailerOf(d),
        };
        if (d.poster_path) {
          try {
            e.posterBlob = await getPoster(d.poster_path);
            e.film.poster = `posters/${slug(title)}-${year || 'x'}.jpg`;
          } catch { e.note = 'couldn’t download the poster'; }
        } else e.note = 'no poster on TMDB';

        info.textContent = '';
        info.append(
          h('strong', null, title),
          h('span', null, [year, e.film.director && `dir. ${e.film.director}`].filter(Boolean).join(' · ')),
          h('span', null, `${e.r10} / 10 · rated ${fmt(e.watched)}`),
        );
        if (title.toLowerCase() !== englishTitle(e.csvTitle).toLowerCase()) info.append(h('span', 'vcr-dim', `CSV calls it “${e.csvTitle}”`));
        if (e.note) info.append(h('span', 'vcr-warn', e.note));
        let shownPoster = null;
        const showPoster = () => { // a new poster starts with no title boxes: the old ones were drawn on another picture
          if (shownPoster) { URL.revokeObjectURL(shownPoster.url); shownPoster.el.remove(); }
          const url = URL.createObjectURL(e.posterBlob); e.film.titleBox = [];
          shownPoster = { url, el: boxEditor(e.film, url) }; card.prepend(shownPoster.el);
        };
        if (e.posterBlob) showPoster();
        const choices = postersOf(d);
        if (spined.has(e.imdb)) info.append(h('span', 'vcr-dim', 'Keeps the poster and spine it had on the Rec List'));
        else if (choices.length > (e.posterBlob ? 1 : 0)) {
          info.append(posterPicker(choices, e.posterBlob ? d.poster_path : null, (path, blob) => {
            e.posterBlob = blob; e.film.poster = `posters/${slug(title)}-${year || 'x'}.jpg`;
            const w = [...info.querySelectorAll(':scope > .vcr-warn')].find((n) => n.textContent === e.note); if (w) w.remove();
            showPoster();
          }));
        }
      } catch (err) {
        // still shelve it, with a plain typeface spine
        e.film = { title: englishTitle(e.csvTitle), rating: starsOf(e.r10), rating10: e.r10, watched: e.watched, genres: [], imdb: e.imdb, poster: '' };
        info.querySelector('span').textContent = `${e.r10} / 10 · ${fmt(e.watched)}`;
        info.append(h('span', 'vcr-warn', `${err.message}. It’ll go on the shelf without a poster.`));
      }
      if (state !== st) return;
      info.append(whenPicker(e));
      if (e.watched >= NOTES_FROM) { // "Some things I remember", while it's fresh; blank is fine, and it can be added later from the tape
        const t = noteBox(''); t.addEventListener('input', () => { e.noteText = t.value; });
        info.append(t);
      }
    }
    if (state === st) { state.looked = true; syncGo(); }
  }

  // Drag boxes over an image. Boxes are [x0,y0,x1,y1] fractions of the image, kept in target[key].
  // Default: several boxes (title lines, top first). single: one box (a new drag replaces it).
  // square: the box is square in image pixels (the framed picture on the spine).
  function boxEditor(target, url, onChange = () => {}, { key = 'titleBox', single = false, square = false, noun = 'line', empty = 'no title marked', cls = '' } = {}) {
    const get = () => (single ? (Array.isArray(target[key]) ? [target[key]] : []) : (Array.isArray(target[key]) ? target[key] : (target[key] = [])));
    const set = (list) => { if (single) { if (list.length) target[key] = list[0]; else delete target[key]; } else target[key] = list; };
    get();
    const wrap = h('div', 'vcr-edit ' + cls);
    const pic = h('div', 'vcr-poster');
    const img = new Image(); img.src = url; img.alt = ''; img.draggable = false;
    const layer = h('div', 'vcr-boxes');
    pic.append(img, layer);
    const tools = h('div', 'vcr-tools');
    const undo = h('button', 'vcr-link', single ? 'clear' : 'undo box'); undo.type = 'button';
    const count = h('span', 'vcr-dim');
    tools.append(count, undo);
    wrap.append(pic, tools);

    const pct = (b, [x0, y0, x1, y1]) => Object.assign(b.style, { left: x0 * 100 + '%', top: y0 * 100 + '%', width: (x1 - x0) * 100 + '%', height: (y1 - y0) * 100 + '%' });
    const draw = () => {
      layer.textContent = '';
      const list = get();
      list.forEach((bx, i) => { const n = h('i', square ? 'sq' : null, single ? '' : String(i + 1)); pct(n, bx); layer.append(n); });
      count.textContent = list.length ? (single ? `${noun} picked` : `${list.length} ${noun}${list.length > 1 ? 's' : ''} marked`) : empty;
      undo.hidden = !list.length;
    };
    wrap.redraw = draw;
    undo.addEventListener('click', () => { const l = get().slice(0, -1); set(single ? [] : l); draw(); onChange(); });

    let start = null, live = null;
    const at = (e) => { const r = pic.getBoundingClientRect(); return [Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)), Math.min(1, Math.max(0, (e.clientY - r.top) / r.height))]; };
    const rect = (a, b) => {
      if (square) { // same size in pixels both ways, kept inside the image
        const r = pic.getBoundingClientRect(), W = r.width, H = r.height;
        const sx = b[0] >= a[0] ? 1 : -1, sy = b[1] >= a[1] ? 1 : -1;
        let side = Math.max(Math.abs(b[0] - a[0]) * W, Math.abs(b[1] - a[1]) * H);
        side = Math.min(side, (sx > 0 ? 1 - a[0] : a[0]) * W, (sy > 0 ? 1 - a[1] : a[1]) * H);
        b = [a[0] + sx * side / W, a[1] + sy * side / H];
      }
      return [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])];
    };
    pic.addEventListener('pointerdown', (e) => {
      e.preventDefault(); pic.setPointerCapture(e.pointerId);
      start = at(e); live = h('i', 'live' + (square ? ' sq' : '')); layer.append(live);
    });
    pic.addEventListener('pointermove', (e) => { if (start) pct(live, rect(start, at(e))); });
    const end = (e) => {
      if (!start) return;
      const b = rect(start, at(e)); start = null;
      if (b[2] - b[0] > 0.03 && b[3] - b[1] > 0.01) {
        const bx = b.map((v) => Math.round(v * 10000) / 10000);
        set(single ? [bx] : [...get(), bx].sort((p, q) => p[1] - q[1])); // title lines: top first
        onChange();
      }
      draw();
    };
    pic.addEventListener('pointerup', end);
    pic.addEventListener('pointercancel', end);
    draw();
    return wrap;
  }

  /* ---------- 3. one commit: films.json + new posters ---------- */
  async function record() {
    if (!state) return;
    goBtn.disabled = true;
    const busy = status('Recording…');
    try {
      const { shelves, adds, updates, remove } = state;
      const commit = await save(async (read) => {
      // the shelves as they are now, not as they were when the CSV went in: notes may have been saved since
      const fresh = new Map(await Promise.all([...shelves.keys()].map(async (p) => [p, await read(p)])));
      const upd = new Map(updates.map((u) => [filmKey(u.f), u])), gone = new Set([...remove].map(filmKey));
      const here = new Set([...fresh.values()].flatMap((d) => (d.films || []).map(filmKey)));
      // A recommended film brings its tape along: the title, year, poster and designed spine it had on that list.
      const list = await read(ARRIVALS()).catch(() => null);
      const listed = new Map(((list && list.films) || []).map((f) => [f.imdb, f]));
      const goesTo = new Map(); // new film -> its shelf's file
      const added = adds.filter((e) => e.film && !here.has(e.imdb)).map((e) => {
        const f = { ...e.film }, was = listed.get(e.imdb), at = placeOf(e);
        if (at.problem) throw new Error(`${f.title}: ${at.problem}`);
        f.watched = at.watched;
        if (at.watched !== e.watched) f.handDated = true; // his word over PTP's: no CSV moves or re-dates it
        goesTo.set(f, at.path);
        if (was && was.poster && !/^https:/.test(was.poster)) {
          Object.assign(f, { title: was.title, year: was.year, poster: was.poster });
          if (!f.runtime && was.runtime) f.runtime = was.runtime;
          e.posterBlob = null;
        }
        if (was && was.trailer) f.trailer = was.trailer;
        if (!f.titleBox || !f.titleBox.length) delete f.titleBox;
        if ((e.noteText || '').trim()) f.note = e.noteText.trim();
        return f;
      });
      const files = [], taken = new Set([...fresh.values()].flatMap((d) => (d.films || []).map((f) => f.poster)));
      for (const [path, data] of fresh) {
        const old = data.films || [];
        // rating only: the watched date (so the tape's shelf and its place on it) never changes here
        let films = old.filter((f) => !gone.has(filmKey(f))).map((f) => {
          const u = upd.get(filmKey(f));
          return u ? { ...f, rating: starsOf(u.r10), rating10: u.r10 } : f;
        });
        const mine = added.filter((f) => goesTo.get(f) === path);
        if (!mine.length && films.length === old.length && films.every((f, i) => f === old[i])) continue;
        if (mine.length) {
          for (const f of mine) {
            if (f.poster && !listed.has(f.imdb) && taken.has(f.poster)) f.poster = f.poster.replace(/\.jpg$/, `-${f.imdb}.jpg`);
            taken.add(f.poster);
          }
          films = [...films, ...mine].sort(data.vault ? (a, b) => (a.year || 0) - (b.year || 0) : (a, b) => (a.watched || '').localeCompare(b.watched || ''));
        }
        files.push({ path, content: JSON.stringify({ ...data, films }, null, 2) + '\n' });
      }
      for (const e of adds) {
        const f = added.find((a) => a.imdb === e.imdb);
        if (e.posterBlob && f && f.poster) files.push({ path: f.poster, blob: e.posterBlob });
      }

      // a film that was waiting on Recommendations has been seen: take it off that list in the same commit
      if (added.length) {
        const path = ARRIVALS(), arr = list;
        const ids = new Set(added.map((f) => f.imdb)), left = arr && (arr.films || []).filter((f) => !ids.has(f.imdb));
        if (arr && left.length !== arr.films.length) files.push({ path, content: JSON.stringify({ ...arr, films: left }, null, 2) + '\n' });
      }

      const parts = [];
      if (added.length) parts.push(`+${added.length} (${added.slice(0, 3).map((f) => f.title).join(', ')}${added.length > 3 ? '…' : ''})`);
      if (updates.length) parts.push(`${updates.length} rating${updates.length > 1 ? 's' : ''} synced`);
      if (remove.size) parts.push(`-${remove.size}`);
      const posters = files.filter((f) => f.blob).length; let sent = 0;
      return { message: `Shelf: ${parts.join(', ')} from PTP ratings`, files, progress: () => { busy.textContent = `Recording… poster ${++sent} of ${posters}`; } };
      });

      busy.remove();
      const done = status('Recorded. GitHub Pages redeploys in about a minute, then reload. ', 'ok');
      const a = h('a', null, 'See the commit'); a.href = commit.html_url; a.target = '_blank'; a.rel = 'noopener';
      done.append(a);
      state = null;
    } catch (e) {
      busy.remove();
      status(e.message, 'err');
      goBtn.disabled = false;
    }
  }

  /* ---------- notes: "Some things I remember" (a scene, a line, an actor...) ---------- */
  // Asked for as new films come in from 2027 on (Ian, 25 Dec 2026). The pencil under a tape works on any shelf,
  // so an old film watched again can have one too. Saved straight away, one commit per note.
  const NOTES_FROM = '2027', NOTE_LABEL = '✎ Some things I remember';
  function noteBox(v) {
    const t = h('textarea', 'vcr-note'); t.value = v; t.maxLength = 1000; t.rows = 3;
    t.placeholder = 'Some things I remember: a scene, a line, an actor… (*asterisks* hide a spoiler)'; t.setAttribute('aria-label', 'Some things I remember');
    return t;
  }
  let noteBtn, dropBtn;
  function syncNoteButtons() {
    const info = document.querySelector('.info'), V = window.viewings || {};
    if (!info) return;
    if (!noteBtn) {
      noteBtn = h('button', 'vcr-respine vcr-keep', NOTE_LABEL); noteBtn.type = 'button';
      noteBtn.addEventListener('click', () => { if (V.current) openNote(V.current); });
      dropBtn = h('button', 'vcr-respine vcr-keep', 'Take it off the list'); dropBtn.type = 'button';
      dropBtn.addEventListener('click', () => { if (V.current) dropArrival(V.current); });
      info.append(noteBtn, dropBtn);
    }
    noteBtn.hidden = !store.get(KEYS.gh) || !!(V.all || V.arrivals);
    dropBtn.hidden = !store.get(KEYS.gh) || !V.arrivals;
  }
  function openNote(film) {
    ed = h('div', 'vcr open'); ed.setAttribute('aria-hidden', 'false');
    const backdrop = h('div', 'vcr-backdrop'), box = h('div', 'vcr-box');
    box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', `Some things I remember: ${film.title}`);
    const top = h('div', 'vcr-top');
    const x = h('button', 'vcr-x', '×'); x.type = 'button'; x.setAttribute('aria-label', 'Close');
    top.append(h('span', 'vcr-led'), h('h2', null, 'Note'), h('span', 'vcr-mode', film.title.toUpperCase().slice(0, 24)), x);
    const t = noteBox(film.note || ''), msg = h('p', 'vcr-status'), foot = h('div', 'vcr-foot');
    const go = h('button', 'vcr-go', '● Save note'); go.type = 'button'; foot.append(go);
    const shut = () => { if (ed) { ed.remove(); ed = null; } };
    x.addEventListener('click', shut); backdrop.addEventListener('click', () => { if (t.value === (film.note || '')) shut(); }); // a stray tap can't lose what was typed
    go.addEventListener('click', async () => {
      go.disabled = true; msg.className = 'vcr-status'; msg.textContent = 'Saving…';
      try {
        const v = t.value.trim();
        await save(async (read) => {
          const data = await read(DATA()), f = (data.films || []).find((g) => filmKey(g) === filmKey(film));
          if (!f) throw new Error(`Couldn’t find this tape in ${DATA()} on GitHub.`);
          if (v) f.note = v; else delete f.note;
          return { message: `Note: ${film.title}`, files: [{ path: DATA(), content: JSON.stringify(data, null, 2) + '\n' }] };
        });
        if (v) film.note = v; else delete film.note;
        window.viewings.note(film, true); shut();
        noteBtn.textContent = '✓ Saved. Everyone sees it in a minute or two';
        clearTimeout(noteBtn._t); noteBtn._t = setTimeout(() => { noteBtn.textContent = NOTE_LABEL; }, 5000);
      } catch (e) { msg.className = 'vcr-status err'; msg.textContent = e.message; go.disabled = false; }
    });
    box.append(top, t, h('p', 'vcr-hint', 'Put *asterisks* round a spoiler and it stays hidden until a reader clicks it.'), msg, foot); ed.append(backdrop, box); document.body.append(ed);
    t.focus();
  }

  /* ---------- Recommendations: add a film to the list, or take one off ---------- */
  const ARRIVALS = () => (window.viewings && window.viewings.arrivalsFile) || 'recommendations.json';
  // Look a film up on TMDB and commit it to the Rec List, unless it already has a tape. Used by the adder below and by
  // "Something like this". "like" is the IMDb id of the tape it was found from, so it's offered with that tape afterwards.
  async function putOnList(id, kind, { imdb: known, why, like } = {}) {
    const d = await tmdb(`/${kind}/${id}`, { append_to_response: 'credits,external_ids,videos' });
    const imdb = known || d.imdb_id || (d.external_ids || {}).imdb_id || undefined;
    const file = ARRIVALS(), V = window.viewings || {};
    const [data, ...rest] = await Promise.all([file, ...(V.shelfFiles || [])].map((p) => loadShelf(p)));
    if (imdb && rest.some((s) => (s.films || []).some((f) => f.imdb === imdb))) throw new Error('You’ve already rated that one. It has a tape on a shelf.');
    const listed = (l) => (l || []).some((f) => f.tmdb === d.id && f.tmdbKind === kind);
    if (listed(data.films)) throw new Error('It’s already on this list.');
    const dir = kind === 'tv' ? (d.created_by || [])[0] : ((d.credits || {}).crew || []).find((c) => c.job === 'Director');
    const trailer = await trailerOf(d);
    const film = {
      title: d.title || d.name, year: Number((d.release_date || d.first_air_date || '').slice(0, 4)) || undefined,
      runtime: (kind === 'tv' ? (d.episode_run_time || [])[0] : d.runtime) || undefined, director: dir ? dir.name : undefined,
      genres: (d.genres || []).map((g) => g.name), imdb, tmdb: d.id, tmdbKind: kind,
      poster: d.poster_path ? `https://image.tmdb.org/t/p/w780${d.poster_path}` : '', trailer,
      aisle: 0, why: why || undefined, like: like ? [like] : undefined,
    };
    await save(async (read) => {
      const now = await read(file);
      if (listed(now.films)) throw new Error('It’s already on this list.');
      now.aisles = now.aisles || [];
      film.aisle = now.aisles.indexOf('My own picks'); if (film.aisle < 0) film.aisle = now.aisles.push('My own picks') - 1;
      now.films = [...(now.films || []), film];
      return { message: `Rec list: +${film.title}`, files: [{ path: file, content: JSON.stringify(now, null, 2) + '\n' }] };
    });
    return film;
  }

  /* ---------- "Something like this": films from outside the shelves, for the tape that's out ----------
     app.js draws the button and the cards; this finds the films. TMDB's own suggestions are uneven, so they're only one
     source: the director's other films, TMDB's suggestions for the director's tapes he liked best, and well-regarded films of the same kind, language and period are thrown in, everything
     already on a shelf or on the Rec List is taken out, and the rest is ranked by kinship with the tape, by how well it's
     thought of, and by how Ian has rated its director before. */
  const DULL = /^(based on|woman director|black and white|aftercreditsstinger|duringcreditsstinger|sequel|remake|independent film|(romance|love|friendship|family|murder|death|comedy|drama|crime|thriller|suspense|amused|hilarious|intense|dramatic|romantic|playful|anxious|admiring)$|.*, (england|france|italy|japan|california|usa|united kingdom)$|new york city$)/i;
  const likeCache = new Map();
  async function filmsLike(f, all, recs) {
    const kind = f.tmdbKind || 'movie', tv = kind === 'tv', key = kind + f.tmdb;
    if (likeCache.has(key)) return likeCache.get(key).filter((p) => !recs.some((r) => r.tmdb === p.tmdb && r.tmdbKind === p.kind));
    const have = new Set([...all, ...recs].flatMap((x) => [`${x.tmdbKind || 'movie'}${x.tmdb}`, x.imdb])), today = new Date().toISOString().slice(0, 10);
    const me = await tmdb(`/${kind}/${f.tmdb}`, { append_to_response: 'credits,keywords,recommendations' });
    const words = (d) => new Set((((d.keywords || {}).keywords || (d.keywords || {}).results) || []).filter((k) => !DULL.test(k.name)).map((k) => k.id));
    const directing = (d) => (tv ? d.created_by || [] : ((d.credits || {}).crew || []).filter((c) => c.job === 'Director'));
    const cast = (d) => ((d.credits || {}).cast || []).slice(0, 6);
    const genres = new Set((me.genres || []).map((g) => g.id)), lang = me.original_language, foreign = lang !== 'en';
    const date = (d) => d.release_date || d.first_air_date || '', year = f.year || Number(date(me).slice(0, 4));
    const myWords = words(me), myDirs = new Map(directing(me).map((p) => [p.id, p.name])), myCast = new Map(cast(me).map((p) => [p.id, p.name]));
    const by = tv ? 'first_air_date' : 'primary_release_date', quiet = (p) => p.catch(() => ({}));
    const kin = { with_original_language: lang, 'vote_count.gte': foreign ? 60 : 300, sort_by: 'vote_average.desc', [`${by}.gte`]: `${year - 9}-01-01`, [`${by}.lte`]: `${year + 9}-12-31` };
    const main = [...genres].slice(0, 2).join(','), strong = [...myWords].slice(0, 8);
    // The same director's other tapes, best liked first: TMDB's suggestions for those count too.
    const names = new Set(myDirs.values()), kinTapes = [...new Map(all.filter((x) => x.tmdb && x.tmdb !== f.tmdb && (x.tmdbKind || 'movie') === kind
      && String(x.director || '').split(/,\s*/).some((d) => names.has(d))).map((x) => [x.tmdb, x])).values()].sort((a, b) => r10Of(b) - r10Of(a)).slice(0, 4);
    const near = { [`${by}.gte`]: `${year - 20}-01-01`, [`${by}.lte`]: `${year + 20}-12-31` };
    const [more, same, themed, kinLists, acting, ...lives] = await Promise.all([
      quiet(tmdb(`/${kind}/${f.tmdb}/recommendations`, { page: 2 })),
      main ? quiet(tmdb(`/discover/${kind}`, { ...kin, with_genres: main })) : {},
      strong.length ? quiet(tmdb(`/discover/${kind}`, { ...near, with_keywords: strong.join('|'), with_genres: main || null, 'vote_count.gte': 150, sort_by: 'vote_average.desc' })) : {},
      Promise.all(kinTapes.map((x) => quiet(tmdb(`/${kind}/${x.tmdb}/recommendations`)))),
      // The two leads' other films from the same years.
      Promise.all((tv || genres.has(99) || genres.has(16) ? [] : [...myCast.keys()].slice(0, 2)).map((id) => quiet(tmdb(`/person/${id}/movie_credits`)))),
      ...(tv ? [] : [...myDirs.keys()].slice(0, 2)).map((id) => quiet(tmdb(`/person/${id}/movie_credits`))),
    ]);
    const pool = new Map();
    const put = (list, pts, again = .6) => (list || []).forEach((m, i) => {
      if (have.has(kind + m.id) || !date(m) || date(m) > today || m.adult) return;
      const g = new Set(m.genre_ids || []);
      if (genres.has(99) !== g.has(99) || genres.has(16) !== g.has(16)) return; // documentaries go with documentaries, animation with animation
      const n = m.vote_count || 0, apart = Math.abs(Number(date(m).slice(0, 4)) - year);
      // A high mark from few voters counts for less, and TMDB is generous to recent films, so those need more voters behind them.
      const doubt = date(m) >= '2000' ? 1200 : 200, good = (m.vote_average * n + 6.3 * doubt) / (n + doubt);
      if (n < 25) return;
      const was = pool.get(m.id);
      if (was) { was.s += pts(i) * again; was.hits++; return; }
      const shared = [...g].filter((x) => genres.has(x)).length / (new Set([...g, ...genres]).size || 1);
      pool.set(m.id, { m, good, hits: 1, s: pts(i) + (good - 6.5) * 2 + shared * 2 + (foreign && m.original_language === lang ? 1 : 0) + Math.max(-3, 1 - apart / 20) });
    });
    const theirs = lives.flatMap((l) => (l.crew || []).filter((c) => c.job === 'Director'));
    put(theirs, () => 3);
    acting.forEach((l) => put((l.cast || []).filter((m) => (m.order == null || m.order < 5) && Math.abs(Number(date(m).slice(0, 4)) - year) <= 12), () => 1, 1));
    // Each film once: being named twice counts as kinship, and TMDB repeating itself is not a second opinion.
    put([...new Map([...((me.recommendations || {}).results || []), ...(more.results || [])].map((m) => [m.id, m])).values()], (i) => 2 * (1 - i / 40));
    kinLists.forEach((l) => put(l.results, (i) => 1.8 * (1 - i / 40), 1));
    put(same.results, () => .5); put(themed.results, () => .5);
    // The likeliest get a closer look: who made them, who's in them, and what they're about.
    const taste = new Map(); // director -> [films rated, sum of ratings]
    const once = new Set();
    all.forEach((x) => { if (once.has(x.imdb)) return; once.add(x.imdb); String(x.director || '').split(/,\s*/).filter(Boolean).forEach((d) => { const t = taste.get(d) || [0, 0]; t[0]++; t[1] += r10Of(x); taste.set(d, t); }); });
    const ranked = [...pool.values()].sort((a, b) => b.s - a.s), byThem = new Set(theirs.map((m) => m.id));
    const short = [...new Set([...ranked.slice(0, 30), ...ranked.filter((c) => byThem.has(c.m.id)).slice(0, 8)])];
    const looked = (await Promise.all(short.map(async (c) => {
      const d = await tmdb(`/${kind}/${c.m.id}`, { append_to_response: 'credits,keywords,external_ids' }).catch(() => null);
      if (!d) return null;
      const imdb = d.imdb_id || (d.external_ids || {}).imdb_id;
      if (!imdb || have.has(imdb) || (!tv && (d.runtime || 0) < 45 && (f.runtime || 90) > 45)) return null;
      const w = words(d), common = [...w].filter((k) => myWords.has(k)).length;
      const dirs = directing(d), own = dirs.find((p) => myDirs.has(p.id)), stars = cast(d).filter((p) => myCast.has(p.id)), star = stars[0];
      const known = dirs.map((p) => ({ name: p.name, t: taste.get(p.name) })).filter((x) => x.t).sort((a, b) => b.t[0] - a.t[0])[0];
      const avg = known ? known.t[1] / known.t[0] : 0;
      let s = c.s + (common > 1 ? Math.min(3, 8 * common / Math.sqrt(Math.max(8, w.size) * Math.max(8, myWords.size))) : common * .6) // one word in common proves little
        + Math.min(3, stars.length * 1.2);
      if (known) s += (avg - 7.2) * 1.2 * known.t[0] / (known.t[0] + 1.5);
      if (!own && !star && common < 2 && c.hits < 2) s -= 2.5; // no visible kinship
      if (c.good < 6.3 && !own) s -= 2;
      const tally = known && (known.t[0] > 1 ? `${known.t[0]} on your shelves, averaging ${Math.round(avg * 10) / 10}` : `the one on your shelves got ${avg}`);
      const why = own ? `Also by ${own.name}${tally ? `: ${tally}` : ''}.`
        : known && avg >= 7.5 ? `From ${known.name}: ${tally}.`
        : star ? `${stars.slice(0, 2).map((p) => p.name).join(' and ')} again.`
        : `${(d.genres || []).slice(0, 2).map((g) => g.name).join(' and ') || 'Close kin'}. ${d.vote_average.toFixed(1)} on TMDB.`;
      const title = d.title || d.name, y = Number(date(d).slice(0, 4));
      return {
        s, own: own ? own.id : (dirs[0] || {}).id, tmdb: d.id, kind, title, year: y, director: dirs.map((p) => p.name).slice(0, 2).join(', '), why,
        poster: d.poster_path ? `https://image.tmdb.org/t/p/w185${d.poster_path}` : '', href: `https://www.imdb.com/title/${imdb}/`,
        add: store.get(KEYS.gh) ? async () => { recs.push(await putOnList(d.id, kind, { imdb, why: `For ${f.title}.`, like: f.imdb })); } : null,
      };
    }))).filter(Boolean).sort((a, b) => b.s - a.s);
    // Each further one by the same director waits its turn.
    const times = new Map();
    looked.forEach((p) => { const n = times.get(p.own) || 0; times.set(p.own, n + 1); p.s -= n * .8; });
    looked.sort((a, b) => b.s - a.s);
    // Two good ones beat a dozen indifferent ones.
    const good = looked.filter((p) => p.s >= 3), picks = (good.length ? good : looked.filter((p) => p.s >= 1.5).slice(0, 2)).slice(0, 12);
    likeCache.set(key, picks);
    return picks.slice();
  }
  if (store.get(KEYS.tmdb) && window.viewings) window.viewings.likeFrom(filmsLike);

  function arrivalAdder() {
    const wrap = h('div', 'vcr-arrive'), l = h('label', 'vcr-field'), q = h('input'), why = h('input'), l2 = h('label', 'vcr-field');
    q.type = 'search'; q.placeholder = 'Title (add the year to narrow it), or an IMDb link'; q.autocomplete = 'off';
    why.type = 'text'; why.placeholder = 'Who told you about it, what caught your eye… (optional)'; why.maxLength = 300;
    l.append(h('span', null, 'Add a film I want to see'), q); l2.append(h('span', null, 'Why'), why);
    const go = h('button', 'vcr-link', 'Look it up'), hits = h('div'); go.type = 'button';
    const say = (m, c = '') => { hits.textContent = ''; hits.append(h('p', 'vcr-status ' + c, m)); };
    const find = async () => {
      const v = q.value.trim(); if (!v) return;
      say('Looking…');
      try {
        const tt = (v.match(/tt\d{6,}/) || [])[0], y = !tt && (v.match(/^(.+?)\s*\(?((?:19|20)\d\d)\)?$/) || []);
        const r = tt ? await tmdb(`/find/${tt}`, { external_source: 'imdb_id' })
          : await tmdb('/search/movie', { query: y[1] || v, year: y[2] });
        const list = tt ? [...(r.movie_results || []), ...(r.tv_results || []).map((m) => ({ ...m, tv: true }))] : (r.results || []).slice(0, 5);
        if (!list.length) return say('Nothing found on TMDB.', 'err');
        hits.textContent = '';
        list.forEach((m) => {
          const b = h('button', 'vcr-pick'); b.type = 'button';
          if (m.poster_path) { const im = h('img'); im.src = `https://image.tmdb.org/t/p/w92${m.poster_path}`; im.alt = ''; b.append(im); }
          b.append(h('span', null, `${m.title || m.name} (${(m.release_date || m.first_air_date || '').slice(0, 4) || '?'})`));
          b.addEventListener('click', () => add(m, tt)); hits.append(b);
        });
      } catch (e) { say(e.message, 'err'); }
    };
    const add = async (m, tt) => {
      say('Adding…');
      try {
        const film = await putOnList(m.id, m.tv ? 'tv' : 'movie', { imdb: tt, why: why.value.trim() });
        q.value = why.value = ''; say(`${film.title} is on the list. Live in about a minute.`, 'ok');
      } catch (e) { say(e.message, 'err'); }
    };
    go.addEventListener('click', find);
    q.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); find(); } });
    wrap.append(l, l2, go, hits);
    return wrap;
  }
  async function dropArrival(film) {
    if (!confirm(`Take ${film.title} off the rec list?`)) return;
    dropBtn.disabled = true; dropBtn.textContent = 'Taking it off…';
    try {
      await save(async (read) => {
        const data = await read(ARRIVALS());
        data.films = (data.films || []).filter((f) => filmKey(f) !== filmKey(film));
        return { message: `Rec list: took off ${film.title}`, files: [{ path: ARRIVALS(), content: JSON.stringify(data, null, 2) + '\n' }] };
      });
      window.viewings.drop(film);
    } catch (e) { alert(e.message); }
    dropBtn.disabled = false; dropBtn.textContent = 'Take it off the list';
  }

  /* ---------- re-mark a spine (only where the GitHub token is saved) ---------- */
  // Everything the editor can change on a film. Missing/empty means "let app.js decide".
  const SPINE_FIELDS = ['titleBox', 'top', 'photoBox', 'logoBox', 'logoStyle', 'logo', 'studio'];
  const TOPS = [['', 'Auto'], ['logo', 'Studio logo'], ['photo', 'Picture'], ['tag', 'Director credit'], ['sticker', 'Sticker'], ['none', 'Nothing']];
  const pending = new Map(); // filmKey -> { title, patch: { field: value | undefined }, blobs: [{ path, blob }] }
  let spineBtn, saveBtn, ed;

  function syncSpineButton() {
    const info = document.querySelector('.info');
    if (!info) return;
    if (!spineBtn) {
      spineBtn = h('button', 'vcr-respine', '✎ Re-mark spine'); spineBtn.type = 'button';
      spineBtn.addEventListener('click', () => { const f = window.viewings && window.viewings.current; if (f) openSpineEditor(f); });
      info.append(spineBtn);
    }
    spineBtn.hidden = !store.get(KEYS.gh) || !!(window.viewings && (window.viewings.all || window.viewings.arrivals)); // nothing to commit to on the Whole Store
  }
  syncSpineButton(); syncNoteButtons();

  const copy = (v) => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));
  const same = (a, b) => JSON.stringify(a === undefined || (Array.isArray(a) && !a.length) ? null : a) === JSON.stringify(b === undefined || (Array.isArray(b) && !b.length) ? null : b);

  async function openSpineEditor(film) {
    if (!film.poster) { alert('This tape has no poster to take the title from.'); return; }
    const draft = { ...film };
    SPINE_FIELDS.forEach((k) => { draft[k] = copy(film[k]); });
    if (!Array.isArray(draft.titleBox)) draft.titleBox = [];
    const blobs = []; // a newly picked studio logo
    let newLogoPath = null;

    ed = h('div', 'vcr open vcr-spine'); ed.setAttribute('aria-hidden', 'false');
    const backdrop = h('div', 'vcr-backdrop');
    const box = h('div', 'vcr-box'); box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', `Re-mark the spine for ${film.title}`);
    const top = h('div', 'vcr-top');
    top.append(h('span', 'vcr-led'), h('h2', null, 'Spine'), h('span', 'vcr-mode', film.title.toUpperCase().slice(0, 24)));
    const x = h('button', 'vcr-x', '×'); x.type = 'button'; x.setAttribute('aria-label', 'Close'); top.append(x);

    const tabs = h('div', 'vcr-tabs');
    const tabBtns = [['title', 'Title lettering'], ['top', 'Top of spine']].map(([id, label]) => {
      const b = h('button', 'vcr-tab', label); b.type = 'button'; b.dataset.tab = id;
      b.addEventListener('click', () => show(id)); tabs.append(b); return b;
    });

    const body = h('div', 'vcr-spine-body');
    const pane = h('div', 'vcr-pane');
    const preview = h('div', 'vcr-preview');
    const shelfBit = h('div', 'vcr-preview-shelf');
    preview.append(shelfBit, h('span', 'vcr-dim', 'preview'));
    body.append(pane, preview);

    let seq = 0;
    const update = async () => {
      const n = ++seq;
      const g = { ...draft };
      SPINE_FIELDS.forEach((k) => { g[k] = copy(draft[k]); });
      if (!g.titleBox || !g.titleBox.length) delete g.titleBox;
      if (!g.top) delete g.top;
      const el = await window.viewings.preview(g);
      if (n === seq) { shelfBit.textContent = ''; shelfBit.append(el); }
    };

    // --- title tab
    const titlePane = h('div');
    const titleEd = boxEditor(draft, film.poster, update, { cls: 'vcr-edit-big' });
    const tTools = h('div', 'vcr-row');
    const clear = h('button', 'vcr-link', 'clear: use a typeface instead'); clear.type = 'button';
    clear.addEventListener('click', () => { draft.titleBox = []; titleEd.redraw(); update(); });
    tTools.append(clear);
    titlePane.append(h('p', 'vcr-hint', 'Drag a box around each line of the title, top line first. Tight boxes look best.'), titleEd, tTools);

    // --- top-of-spine tab
    const topPane = h('div');
    const chips = h('div', 'vcr-chips');
    const topBody = h('div');
    topPane.append(h('p', 'vcr-hint', 'What sits above the title. Auto lets the shelf choose, so it stays varied.'), chips, topBody);
    const renderChips = () => {
      chips.textContent = '';
      TOPS.forEach(([val, label]) => {
        const c = h('button', 'vcr-chip' + ((draft.top || '') === val ? ' on' : ''), label); c.type = 'button';
        if ((val === 'tag' && !draft.director)) { c.disabled = true; c.title = 'No director on file'; }
        c.addEventListener('click', () => { draft.top = val || undefined; renderChips(); renderTop(); update(); });
        chips.append(c);
      });
    };
    const renderTop = () => {
      topBody.textContent = '';
      if (draft.top === 'photo') {
        const pe = boxEditor(draft, film.poster, update, { key: 'photoBox', single: true, square: true, noun: 'picture', empty: 'auto crop (drag a square to pick one)', cls: 'vcr-edit-big' });
        topBody.append(h('p', 'vcr-hint', 'Drag a square over the face or detail you want in the little frame.'), pe);
      } else if (draft.top === 'logo') {
        const wrap = h('div');
        if (draft.logo) {
          const le = boxEditor(draft, draft.logo, update, { key: 'logoBox', single: true, noun: 'crop', empty: 'whole logo (drag to crop it)', cls: 'vcr-edit-logo' });
          wrap.append(h('p', 'vcr-hint', draft.studio ? `${draft.studio}. Drag a box to use just part of the logo.` : 'Drag a box to use just part of the logo.'), le);
          const styles = h('div', 'vcr-chips vcr-chips-sm');
          styles.append(h('span', 'vcr-dim', 'Print it'));
          [['', 'Auto'], ['color', 'In colour'], ['white', 'White']].forEach(([val, label]) => {
            const c = h('button', 'vcr-chip' + ((draft.logoStyle || '') === val ? ' on' : ''), label); c.type = 'button';
            c.addEventListener('click', () => { draft.logoStyle = val || undefined; styles.querySelectorAll('.vcr-chip').forEach((n) => n.classList.toggle('on', n === c)); update(); });
            styles.append(c);
          });
          wrap.append(styles);
        } else wrap.append(h('p', 'vcr-hint', 'This film has no studio logo yet. Pick one below.'));
        const change = h('button', 'vcr-link', draft.logo ? 'pick a different studio…' : 'pick a studio…'); change.type = 'button';
        const choices = h('div', 'vcr-logos');
        change.addEventListener('click', () => loadLogos(choices));
        wrap.append(h('div', 'vcr-row', null), choices);
        wrap.querySelector('.vcr-row').append(change);
        topBody.append(wrap);
      }
    };
    async function loadLogos(into) {
      into.textContent = 'Asking TMDB…';
      try {
        if (!film.tmdb) throw new Error('No TMDB id for this film.');
        const kind = film.tmdbKind === 'tv' ? 'tv' : 'movie';
        const d = await tmdb(`/${kind}/${film.tmdb}`);
        const seen = new Set();
        const cos = [...(d.production_companies || []), ...(d.networks || [])].filter((c) => c.logo_path && !seen.has(c.id) && seen.add(c.id));
        into.textContent = '';
        if (!cos.length) { into.textContent = 'TMDB has no studio logos for this one.'; return; }
        cos.forEach((c) => {
          const b = h('button', 'vcr-logo-pick'); b.type = 'button'; b.title = c.name;
          const im = new Image(); im.src = `https://image.tmdb.org/t/p/w185${c.logo_path}`; im.alt = c.name;
          b.append(im, h('span', null, c.name));
          b.addEventListener('click', async () => {
            b.disabled = true;
            try {
              const res = await fetch(`https://image.tmdb.org/t/p/w185${c.logo_path}`);
              if (!res.ok) throw new Error(`couldn't download it (${res.status})`);
              const blob = await res.blob();
              newLogoPath = `logos/${c.id}${(c.logo_path.match(/\.\w+$/) || ['.png'])[0]}`;
              blobs.length = 0; blobs.push({ path: newLogoPath, blob });
              draft.logo = URL.createObjectURL(blob); draft.studio = c.name; delete draft.logoBox; draft.top = 'logo';
              renderChips(); renderTop(); update();
            } catch (e) { b.disabled = false; alert(e.message); }
          });
          into.append(b);
        });
      } catch (e) { into.textContent = e.message; }
    }

    const show = (id) => {
      tabBtns.forEach((b) => b.classList.toggle('on', b.dataset.tab === id));
      pane.textContent = ''; pane.append(id === 'title' ? titlePane : topPane);
    };

    const foot = h('div', 'vcr-foot');
    const reset = h('button', 'vcr-link', 'reset all'); reset.type = 'button';
    const keep = h('button', 'vcr-go', 'Keep'); keep.type = 'button';
    foot.append(reset, keep);
    box.append(top, tabs, body, foot);
    ed.append(backdrop, box);
    document.body.append(ed);

    const closeEd = () => { if (ed) { ed.remove(); ed = null; } };
    reset.addEventListener('click', () => { closeEd(); openSpineEditor(film); });
    backdrop.addEventListener('click', closeEd);
    x.addEventListener('click', closeEd);
    keep.addEventListener('click', async () => {
      closeEd();
      const patch = {};
      for (const k of SPINE_FIELDS) {
        let v = copy(draft[k]);
        if ((Array.isArray(v) && !v.length) || v === '' || v === null) v = undefined;
        if (k === 'logo' && newLogoPath) { patch.logo = newLogoPath; film.logo = draft.logo; continue; } // blob URL on screen, real path saved
        if (same(v, film[k])) continue;
        patch[k] = v;
        if (v === undefined) delete film[k]; else film[k] = v;
      }
      if (!Object.keys(patch).length) return;
      const prev = pending.get(filmKey(film));
      pending.set(filmKey(film), {
        title: film.title,
        patch: { ...(prev ? prev.patch : {}), ...patch },
        blobs: [...(prev ? prev.blobs.filter((b) => !blobs.some((n) => n.path === b.path)) : []), ...blobs],
      });
      await window.viewings.refresh(film);
      syncSave();
    });
    renderChips(); renderTop(); show('title'); update();
  }

  // While the editor is open, keys belong to it (Esc closes it, arrows don't flip tapes underneath).
  document.addEventListener('keydown', (e) => {
    if (!ed) return;
    if (e.key === 'Escape') { ed.remove(); ed = null; }
    if (['Escape', 'ArrowLeft', 'ArrowRight'].includes(e.key)) e.stopPropagation();
  }, true);

  function syncSave() {
    if (!saveBtn) {
      saveBtn = h('button', 'vcr-go vcr-save'); saveBtn.type = 'button';
      saveBtn.addEventListener('click', saveSpines);
      document.body.append(saveBtn);
    }
    saveBtn.hidden = !pending.size;
    saveBtn.disabled = false;
    saveBtn.textContent = `● Save ${pending.size} spine${pending.size === 1 ? '' : 's'}`;
  }

  async function saveSpines() {
    saveBtn.disabled = true; saveBtn.textContent = 'Saving…';
    try {
      await save(async (read) => {
      const data = await read(DATA()); // latest from GitHub, so nothing else gets undone
      const byKey = new Map((data.films || []).map((f) => [filmKey(f), f]));
      const names = [], files = [];
      for (const [k, p] of pending) {
        const f = byKey.get(k);
        if (!f) continue;
        for (const [field, v] of Object.entries(p.patch)) { if (v === undefined) delete f[field]; else f[field] = v; }
        p.blobs.forEach((b) => files.push(b));
        names.push(p.title);
      }
      if (!names.length) throw new Error(`Couldn’t find those tapes in ${DATA()} on GitHub.`);
      files.unshift({ path: DATA(), content: JSON.stringify(data, null, 2) + '\n' });
      return { message: `Spines: re-marked ${names.slice(0, 3).join(', ')}${names.length > 3 ? ` +${names.length - 3}` : ''}`, files };
      });
      pending.clear();
      saveBtn.hidden = false; saveBtn.textContent = '✓ Saved. Live in about a minute';
      setTimeout(syncSave, 4000);
    } catch (e) {
      saveBtn.disabled = false;
      saveBtn.textContent = `● Save ${pending.size} spine${pending.size === 1 ? '' : 's'} (retry)`;
      alert(e.message);
    }
  }
  window.addEventListener('beforeunload', (e) => { if (pending.size) { e.preventDefault(); e.returnValue = ''; } });
  if (location.hash === '#vcr') open();
})();
