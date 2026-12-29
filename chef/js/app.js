// App-Hülle: Navigation, Kopfzeile (Apotheke/Jahr), Router, Tastenkürzel, Start.
import * as store from './core/store.js';
import * as D from './core/dates.js';
import { h, clear, toast, $, modal } from './ui/dom.js';
import { THEME_PRESETS, isImportCode, importCodeFix, importTitleFix } from './core/model.js';

// Ansichten (jede Datei exportiert default {id, title, icon, render(root, ctx)})
import dashboard from './views/dashboard.js';
import planner from './views/planner.js';
import calendar from './views/calendar.js';
import staffing from './views/staffing.js';
import staff from './views/staff.js';
import accounts from './views/accounts.js';
import duties from './views/duties.js';
import events from './views/events.js';
import settings from './views/settings.js';
import instr from './views/instr.js';
import onboarding from './views/onboarding.js';
import folderView from './views/folder.js';
import lockScreen from './views/lock.js';
import { recoveryDialog, pwInput, strengthMeter } from './views/settings.js';
import './core/bridge.js';
import { EMBED } from './core/embed.js';
import * as SH from './core/shared.js';
import * as E from './core/engine.js';

// Reihenfolge ab 7.52 (Wunsch des Nutzers): Übersicht, Arbeitsplaner, Chefkalender, Überstunden & Urlaube,
// Besetzungsschnellübersicht, Notdienstplaner, Geburtstage, Mitarbeiter, Einstellungen. „Werkzeuge“ gibt es nicht mehr.
// ab 7.63: „📘 Arbeitsanweisungen Chef“ direkt über den Einstellungen (Wunsch des Nutzers)
export const VIEWS = [dashboard, planner, calendar, accounts, staffing, duties, events, staff, instr, settings];
// ab 7.54 (Schritt 3, Wunsch des Nutzers): „Mitarbeiter“ und „Geburtstage“ stehen nicht mehr im Menü. Die Seiten gibt es weiter,
// aber nur eingebettet im gemeinsamen Einstellungsmenü (⚙️ → 👔 Chef · Personal → 👥); Links dorthin leitet routeGuard um.
const NAV_HIDDEN = new Set(['personal', 'termine']);
const UI_KEY = store.STORAGE_PREFIX + 'ui_v1';
// Eingebaut in „Kalender Apotheke“ (Reiter 👔 Chefkalender im Chef-Büro): Daten über das Hauptprogramm auf X:
const host = store.hostApi();
if (!EMBED) window.chefApi = {
  lock: () => store.security.lock(),
  flush: () => store.flushPending(),
  isLocked: () => store.needsUnlock() || !store.get(),
  refresh: () => store.poll(),   // ab 7.47: eine Einstellungsseite im Menü des Kalender Apotheke hat gespeichert → gleich neu lesen
  // ab 7.46: Termine aus dem Personalkalender kopieren/verschieben (mit Verknüpfung mainCopy)
  putEvent: (x) => evFromMain(x),
  updateEvent: (id, x) => evFromMain(x, id),
  deleteEvent: (id) => { if (!canEdit() || !store.get().events.some((e) => e.id === id)) return false; store.update((d) => { d.events = d.events.filter((e) => e.id !== id); }, 'Termin aus dem Personalkalender gelöscht'); return true; },
  hasEvent: (id) => !!(store.get() && !store.needsUnlock() && (store.get().events || []).some((e) => e.id === id)),
  canEdit: () => canEdit(),
  // ab 7.55: Abgleich der Über-/Minusstunden, die Mitarbeiter im Personalkalender eintragen (nur auf Knopfdruck im Chef-Büro)
  hoursOf: (name, from, to) => hoursOf(name, from, to),
  setDayHours: (name, iso, hours, note) => setDayHours(name, iso, hours, note),
  // ab 7.60: Resturlaub für die E-Mail im Urlaubskalender – strikt aus dem Urlaubskonto des Chefkalenders (inkl. gerade genehmigter Tage)
  vacRest: (name, years) => vacRest(name, years),
  // ab 7.62: Kürzel einzelner Tage (eigene Einträge vor Urlaub aus dem Urlaubskalender) – z. B. „ul“ = Urlaub ohne Berechnung für die E-Mail
  codesOf: (name, days) => codesOf(name, days),
  // ab 7.65: Eine Urlaubsanfrage („?“) aus dem Planer wurde im Urlaubskalender entschieden oder gelöscht → hier die „?“ dieser Tage entfernen
  // (danach zeigt der Planer, was im Urlaubskalender steht: genehmigt = Urlaub, abgelehnt = Wochenplan). Terminname/Notiz bleiben.
  clearReq: (name, days) => clearReq(name, days),
  // Für das stille Update des Hauptprogramms: nicht neu laden, solange gespeichert wird oder ein Fenster/Eingabefeld offen ist
  busy: () => store.hasPendingWrites() || !!document.querySelector('.modal-backdrop') || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '') || !!document.activeElement?.isContentEditable,
};
/* Welche Buchungen zählen beim Abgleich je Tag? Über-/Minusstunden des Arbeitsplaners, Notdienst-Gutschrift und Korrekturen –
   nicht Auszahlung, Freizeitausgleich, Übertrag und Tausch (das sind keine gearbeiteten Stunden eines Tages). */
const DAY_KINDS = new Set(['plus', 'minus', 'notdienst', 'korrektur']);
const ISO = /^\d{4}-\d{2}-\d{2}$/;
function staffByName(s, name) { return s.staff.find((x) => x.shared === name) || null; }
function hoursOf(name, from, to) {
  const s = store.get();
  if (!s || store.needsUnlock() || !ISO.test(from || '') || !ISO.test(to || '') || from > to) return null;
  const st = staffByName(s, String(name || ''));
  if (!st) return { found: false, days: {} };
  const days = {};
  for (let y = Number(from.slice(0, 4)); y <= Number(to.slice(0, 4)); y++) {
    let L; try { L = E.ledger(s, st, y); } catch { continue; }
    for (const r of L.rows || []) {
      if (!DAY_KINDS.has(r.kind) || r.iso < from || r.iso > to || !r.hours) continue;
      const d = (days[r.iso] ||= { h: 0, parts: [] });
      d.h = Math.round((d.h + r.hours) * 100) / 100;
      d.parts.push({ kind: r.kind, label: r.label, hours: r.hours, note: String(r.note || '').slice(0, 200) });
    }
  }
  return { found: true, days };
}
function codesOf(name, days) {
  const s = store.get();
  if (!s || store.needsUnlock() || !Array.isArray(days)) return null;
  const st = staffByName(s, String(name || ''));
  if (!st) return null;
  const out = {};
  for (const d of days.slice(0, 800)) if (ISO.test(d || '')) { const e = E.entryFor(s, st.id, d); if (e && e.code) out[d] = e.code; }
  return out;
}
function vacRest(name, years) {
  const s = store.get();   // legt die gemeinsamen Daten (auch gerade genehmigten Urlaub) frisch darüber
  if (!s || store.needsUnlock()) return null;
  const st = staffByName(s, String(name || ''));
  if (!st) return null;
  const out = {};
  for (const y of years || []) {
    if (!/^\d{4}$/.test(String(y))) continue;
    try {
      const a = E.accounts(s, st, Number(y));
      const r2 = (x) => Math.round((x || 0) * 100) / 100;
      out[y] = { av: r2(a.vacAvailable), taken: r2(a.vacTaken), planned: r2(a.vacPlanned), used: r2(a.vacTotal), rest: r2(a.vacRemaining), req: r2(a.vacRequested) };
    } catch (e) { /* Jahr nicht berechenbar */ }
  }
  return out;
}
function clearReq(name, days) {
  const s = store.get();
  if (!canEdit() || !Array.isArray(days) || days.length > 800) return false;
  const st = staffByName(s, String(name || '')); if (!st) return false;
  const list = days.filter((d) => ISO.test(d || '') && s.entries?.[st.id]?.[d]?.code === '?');
  if (!list.length) return true;
  store.update((d) => {
    const m = d.entries?.[st.id]; if (!m) return;
    for (const iso of list) { const e = m[iso]; if (!e || e.code !== '?') continue; delete e.code; if (!e.hours && !e.note && !e.title && !e.mark && !e.pharmacyId) delete m[iso]; }
  }, `Urlaubsanfrage im Urlaubskalender entschieden: ${st.name}`);
  return true;
}
/** Tag auf genau `hours` setzen: der Planer-Eintrag des Tages wird so geändert, dass die Summe stimmt (Notdienst/Korrektur bleiben) */
function setDayHours(name, iso, hours, note) {
  const s = store.get(), h = Math.round(Number(hours) * 100) / 100;
  if (!canEdit() || !ISO.test(iso || '') || !Number.isFinite(h) || Math.abs(h) > 24) return false;
  const st = staffByName(s, String(name || '')); if (!st) return false;
  const cur = hoursOf(name, iso, iso), other = (cur.days[iso]?.parts || []).filter((p) => p.kind !== 'plus' && p.kind !== 'minus').reduce((a, p) => a + p.hours, 0);
  const plan = Math.round((h - other) * 100) / 100;
  store.update((d) => {
    d.entries ||= {}; const m = (d.entries[st.id] ||= {});
    const e = { ...(m[iso] || {}) };
    if (plan) e.hours = plan; else delete e.hours;
    const n = String(note || '').slice(0, 200);
    if (n && !String(e.note || '').includes(n)) e.note = (e.note ? e.note + ' · ' : '') + n;
    if (!e.code && !e.hours && !e.note && !e.title) delete m[iso]; else m[iso] = e;
  }, `Stunden ${iso} (Abgleich mit ${st.shared})`);
  return true;
}
function canEdit() { return !!store.get() && !store.needsUnlock() && !store.needsPassword() && !store.security.isReadOnly(); }
const REP = ['none', 'daily', 'weekly', 'monthly', 'yearly'];
function evFromMain(x, id) {
  if (!canEdit() || !x || typeof x !== 'object' || !/^\d{4}-\d{2}-\d{2}$/.test(x.date || '')) return null;
  const T = (v, n) => String(v == null ? '' : v).slice(0, n), tm = (v) => (/^\d{2}:\d{2}$/.test(v || '') ? v : ''), iso = (v) => (/^\d{4}-\d{2}-\d{2}$/.test(v || '') ? v : '');
  const o = { title: T(x.title, 120).trim() || 'Termin', date: x.date, endDate: iso(x.endDate) > x.date ? x.endDate : '', time: tm(x.time), endTime: tm(x.time) ? tm(x.endTime) : '', note: T(x.note, 2000),
    repeat: REP.includes(x.repeat) ? x.repeat : 'none', repeatUntil: iso(x.repeatUntil), exDates: Array.isArray(x.exDates) ? x.exDates.filter(iso).slice(0, 500) : [] };
  if (o.repeat === 'none') o.repeatUntil = '';
  if (x.mainCopy) o.mainCopy = T(x.mainCopy, 120);
  let out = id;
  store.update((d) => {
    d.events ||= [];
    const e = id ? d.events.find((y) => y.id === id) : null;
    if (id && !e) { out = null; return; }
    if (e) Object.assign(e, o);
    else { out = 'ev' + Math.random().toString(36).slice(2, 11); d.events.push({ id: out, category: 'apotheke', staffId: '', pharmacyId: '', private: false, ...o }); }
  }, id ? 'Termin aus dem Personalkalender geändert' : 'Termin aus dem Personalkalender übernommen');
  return out;
}
// Maus und Tastatur im Chefkalender zählen für das Hauptprogramm als „wird benutzt“ (stilles Update wartet dann)
if (host && host.activity) { let t = 0; for (const ev of ['pointerdown', 'keydown', 'wheel']) document.addEventListener(ev, () => { const n = Date.now(); if (n - t > 5000) { t = n; try { host.activity(); } catch { /* egal */ } } }, { capture: true, passive: true }); }

const ui = Object.assign({ pharmacyId: 'all', year: null, sidebar: window.innerWidth > 900 }, safeJSON(localStorage.getItem(UI_KEY)));
if (window.innerWidth <= 900) ui.sidebar = false; // auf dem Handy startet das Menü zugeklappt
function safeJSON(s) { try { return JSON.parse(s) || {}; } catch { return {}; } }
function saveUI() { localStorage.setItem(UI_KEY, JSON.stringify(ui)); }

let route = { view: 'uebersicht', params: {} };
let main, nav, header;

function parseHash() {
  const raw = location.hash.replace(/^#\/?/, '');
  const [path, query] = raw.split('?');
  const params = Object.fromEntries(new URLSearchParams(query || ''));
  return { view: path || 'uebersicht', params };
}

export function navigate(view, params = {}) {
  const q = new URLSearchParams(params).toString();
  location.hash = '#/' + view + (q ? '?' + q : '');
}

function ctx() {
  const state = store.get();
  const year = ui.year || state.settings.year || new Date().getFullYear();
  const pharmacyId = state.pharmacies.some((p) => p.id === ui.pharmacyId) ? ui.pharmacyId : 'all';
  return {
    state,
    store,
    params: route.params,
    year,
    pharmacyId,
    multiPharmacy: state.pharmacies.filter((p) => p.active !== false).length > 1,
    nav: navigate,
    setYear: (y) => { ui.year = Number(y); saveUI(); render(); },
    setPharmacy: (id) => { ui.pharmacyId = id; saveUI(); render(); },
    setParams: (p, replace = true) => {
      const q = new URLSearchParams({ ...route.params, ...p });
      for (const [k, v] of [...q]) if (v === '' || v === 'null' || v === 'undefined') q.delete(k);
      const url = '#/' + route.view + (q.toString() ? '?' + q : '');
      if (replace) history.replaceState(null, '', url); else history.pushState(null, '', url);
      route = parseHash();
      renderMain();
    },
    refresh: () => render(),
    embed: EMBED,
  };
}

function buildShell() {
  const root = $('#app');
  clear(root);
  header = h('header.topbar');
  nav = h('nav.sidebar', { 'aria-label': 'Hauptnavigation' });
  main = h('main.main', { id: 'main', tabindex: '-1' });
  root.append(header, h('div.layout' + (ui.sidebar ? '' : '.sidebar-collapsed'), nav, main));
}

function renderHeader() {
  const c = ctx();
  const st = c.state;
  const saveInfo = store.saveInfo();
  const years = [];
  for (let y = c.year - 3; y <= c.year + 3; y++) years.push(y);
  clear(header).append(
    h('button.icon-btn.menu-toggle', { 'aria-label': 'Menü ein-/ausblenden', onclick: () => { ui.sidebar = !ui.sidebar; saveUI(); $('.layout').classList.toggle('sidebar-collapsed', !ui.sidebar); } }, '☰'),
    h('a.brand', { href: '#/uebersicht' }, h('img', { src: 'icons/icon.svg', alt: '', width: 28, height: 28 }), h('span', 'Chefkalender')),
    host && host.back ? h('button.btn.back-personal', { type: 'button', title: 'Zurück zum Personalkalender (Kalender Apotheke)', onclick: () => host.back() }, '← Personalkalender') : null,
    h('div.topbar-controls',
      h('div.year-switch',
        h('button.icon-btn', { 'aria-label': 'Vorheriges Jahr', onclick: () => c.setYear(c.year - 1) }, '‹'),
        h('select.input.input-compact', { 'aria-label': 'Jahr', onchange: (e) => c.setYear(e.target.value) }, years.map((y) => h('option', { value: y, selected: y === c.year }, y))),
        h('button.icon-btn', { 'aria-label': 'Nächstes Jahr', onclick: () => c.setYear(c.year + 1) }, '›')),
      h('select.input.input-compact.pharmacy-switch', { 'aria-label': 'Apotheke', onchange: (e) => c.setPharmacy(e.target.value) },
        c.multiPharmacy ? h('option', { value: 'all', selected: c.pharmacyId === 'all' }, 'Alle Apotheken') : null,
        st.pharmacies.filter((p) => p.active !== false).map((p) => h('option', { value: p.id, selected: c.pharmacyId === p.id || (!c.multiPharmacy) }, p.name)))),
    h('div.topbar-right',
      h('button.icon-btn', { title: store.canUndo() ? 'Rückgängig: ' + store.undoLabel() + ' (Strg+Z)' : 'Nichts rückgängig zu machen', disabled: !store.canUndo(), onclick: () => store.undo() }, '↶'),
      h('button.icon-btn', { title: store.canRedo() ? 'Wiederholen: ' + store.redoLabel() + ' (Strg+Y)' : 'Nichts zu wiederholen', disabled: !store.canRedo(), onclick: () => store.redo() }, '↷'),
      h('span.save-state' + (saveInfo.ok ? '' : '.save-error'), { title: saveInfo.ok ? 'Automatisch auf X: gespeichert' : 'Speichern fehlgeschlagen: ' + saveInfo.error + ' – die Änderung wird gleich noch einmal versucht.' },
        saveInfo.ok ? (saveInfo.pending ? '… speichert' : '✓ gespeichert') : '⚠ Fehler'),
      h('button.icon-btn', { title: 'Hilfe & Tastenkürzel (?)', onclick: showHelp }, '?'),
      store.security.isEnabled() ? h('button.icon-btn.lock-now', { title: 'Jetzt sperren – danach ist das Passwort wieder nötig', 'aria-label': 'Chefkalender jetzt sperren', onclick: () => lockNow() }, '🔒') : null));
  // Nur-Lesen: gut sichtbares Band in der Kopfzeile
  const ro = store.security.isReadOnly();
  document.body.classList.toggle('readonly', ro);
  if (ro) header.querySelector('.topbar-right').prepend(h('span.readonly-band', { title: 'Mit dem Ansichts-Passwort geöffnet: Sie können alles ansehen, aber nichts ändern. Zum Bearbeiten sperren und mit dem Admin-Passwort öffnen.' }, '👁', h('span.readonly-text', 'Nur-Lesen-Modus')));
  if (saveInfo.fileNeedsPermission) {
    const b = header.querySelector('.save-state');
    b.style.cursor = 'pointer';
    b.onclick = () => store.grantFilePermission();
  }
}

function renderNav() {
  clear(nav).append(h('ul', VIEWS.filter((v) => !NAV_HIDDEN.has(v.id)).map((v) => h('li', h('a' + (route.view === v.id ? '.active' : ''), { href: '#/' + v.id, 'aria-current': route.view === v.id ? 'page' : null },
    h('span.nav-icon', { 'aria-hidden': 'true' }, v.icon), h('span.nav-label', v.title))))));
  const reminder = backupReminder();
  if (reminder) nav.append(reminder);
}

function backupReminder() {
  const st = store.get();
  const info = store.saveInfo();
  if (info.file) return null;
  const last = st.settings.lastBackupAt;
  const days = last ? D.diffDays(last.slice(0, 10), D.today()) : 999;
  if (days < 14) return null;
  return h('a.backup-reminder', { href: '#/einstellungen?tab=daten' }, '💾 ', last ? `Letzte Sicherung vor ${days} Tagen` : 'Noch keine Sicherung', h('br'), h('small', 'Jetzt sichern →'));
}

function renderMain() {
  const view = VIEWS.find((v) => v.id === route.view) || dashboard;
  document.title = view.title + ' · Chefkalender';
  clear(main);
  main.classList.remove('dash-root');   // ab 7.58: die Übersicht setzt eine Breitengrenze – nicht auf andere Seiten mitnehmen
  try {
    view.render(main, ctx());
  } catch (e) {
    console.error(e);
    main.append(h('div.error-box', h('h2', 'Hier ist etwas schiefgelaufen'), h('pre', String(e.stack || e)), h('p', 'Ihre Daten sind sicher gespeichert. Bitte laden Sie die Seite neu.')));
  }
}

// ---------- Datenordner auf dem Laufwerk ----------
// Beim Öffnen: Ist noch kein Ordner gewählt, wird gefragt, wo die Daten gespeichert werden sollen.
// Nach einem Browser-Neustart muss der Zugriff ggf. mit einem Klick erneut erlaubt werden.
let folderGate = null; // 'choose' | 'permission' | null
const FOLDER_SKIP_KEY = 'chefkalender_folder_skip';
async function decideFolderGate() {
  if (host) { folderGate = null; return; }   // eingebaut: Ordner kommt vom Hauptprogramm
  const st = await store.fileAccessState();
  if (st === 'granted') { folderGate = null; await store.syncFromFile(); return; }
  if (st === 'prompt' || st === 'denied') { folderGate = 'permission'; return; }
  let skipped = false;
  try { skipped = sessionStorage.getItem(FOLDER_SKIP_KEY) === '1'; } catch { /* egal */ }
  folderGate = st === 'none' && store.folderPickerSupported() && !skipped ? 'choose' : null;
}
function renderFolder() {
  const root = $('#app');
  clear(root);
  header = null; nav = null; main = null;
  document.title = 'Datenordner · Chef-Kalender';
  folderView.render(root, {
    store,
    mode: folderGate,
    done: (how) => {
      folderGate = null;
      route = parseHash();
      render();
      if (how === 'load') toast('Daten aus Ihrem Ordner geladen.', { type: 'success' });
      else toast('Ordner verbunden – jede Änderung wird automatisch dort gespeichert.', { type: 'success', timeout: 5000 });
    },
    skip: () => {
      try { sessionStorage.setItem(FOLDER_SKIP_KEY, '1'); } catch { /* egal */ }
      folderGate = null;
      render();
      toast('Die Daten werden diesmal nur im Browser gespeichert. Beim nächsten Öffnen wird wieder nach dem Ordner gefragt.', { timeout: 7000 });
    },
  });
}

let conflictOpen = false;
async function showFileConflict() {
  if (conflictOpen || store.needsUnlock()) return;
  conflictOpen = true;
  const v = await modal({
    title: 'Die Datei wurde woanders geändert',
    body: h('div',
      h('p', 'Die Datei in Ihrem Datenordner wurde inzwischen an einem anderen PC (oder in einem anderen Fenster) geändert.'),
      h('p', 'Welche Daten sollen gelten? Die andere Version geht dabei verloren.')),
    actions: [
      { label: 'Später', kind: 'ghost', value: null },
      { label: 'Meine Version speichern (Datei überschreiben)', kind: 'ghost', value: 'overwrite' },
      { label: 'Datei laden', kind: 'primary', value: 'load' },
    ],
  });
  conflictOpen = false;
  if (v) await store.resolveFileConflict(v);
}
document.addEventListener('visibilitychange', async () => {
  if (document.visibilityState !== 'visible' || folderGate || store.needsUnlock()) return;
  if (await store.checkFileChanged()) {
    if (await store.syncFromFile()) toast('Neuer Stand aus Ihrem Datenordner geladen.', { type: 'success' });
  }
});

function render() {
  if (!host) { renderStandalone(); return; }
  if (store.problem()) { renderProblem(); return; }
  if (folderGate) { renderFolder(); return; }
  if (store.needsUnlock()) { renderLock(); return; } // vor der Ersteinrichtung prüfen – sonst würden Daten überschrieben!
  lockShown = false;
  if (store.isEmpty()) { renderOnboarding(); return; }
  if (store.needsPassword()) { renderSetPassword(); return; }
  if (EMBED) { if (!main) buildEmbedShell(); renderMain(); return; }
  if (!header) buildShell();
  renderHeader();
  renderNav();
  renderMain();
}
/* ab 7.47: als Einstellungsseite im Menü des Kalender Apotheke – nur der Inhalt */
function buildEmbedShell() {
  const root = $('#app'); clear(root); header = null; nav = null;
  main = h('main.main.embed-main', { id: 'main', tabindex: '-1' });
  root.append(main);
}
/* ab 7.47: Es gibt nur EIN Einstellungsmenü (im Kalender Apotheke). Welche Chefkalender-Seite gehört wohin? */
function hostSettings(tab, page) { try { if (host && host.openSettingsTab) { host.openSettingsTab(tab || '', page || ''); return true; } } catch (e) { console.warn(e); } return false; }
/** ab 7.54: Mitarbeiter-Seite und Geburtstage gehören ins gemeinsame Menü (⚙️ → 👔 Chef · Personal → 👥) */
const teamPage = (r) => (r.view === 'personal' ? (!r.params.id && !r.params.shared && SH.on(store.get()) ? 'team' : 'personal') : r.view === 'termine' && (!r.params.tab || r.params.tab === 'geburtstage') ? 'geburtstage' : null);
const pageOf = (r) => r.view + (Object.keys(r.params).length ? '?' + new URLSearchParams(r.params) : '');
const EMBED_OK = (r) => r.view === 'einstellungen' || (r.view === 'notdienste' && r.params.tab === 'stunden') || r.view === 'personal' || r.view === 'termine';
const EMBED_VIEW = parseHash().view;   // eingebettet: innerhalb der Mitarbeiter-/Geburtstage-Seite darf geblättert werden
let lastHash = location.hash || '#/uebersicht';
const EMBED_HASH = location.hash;   // die eine Seite, die diese eingebettete Ansicht zeigt
function routeGuard() {
  if (!host) return false;
  if (EMBED) {
    if (EMBED_OK(route) && (location.hash === EMBED_HASH || (route.view === EMBED_VIEW && (route.view === 'personal' || route.view === 'termine')))) { lastHash = location.hash; return false; }
    history.replaceState(null, '', lastHash); const want = route; route = parseHash();
    if (want.view === 'einstellungen') { hostSettings(want.params.tab || ''); return true; }   // andere Einstellungsseite → passender Punkt im gemeinsamen Menü
    if (teamPage(want)) { hostSettings(teamPage(want), pageOf(want)); return true; }   // ab 7.54: Mitarbeiter/Geburtstage → ⚙️ → 👥
    try { if (host.openChef) host.openChef('#/' + want.view + (Object.keys(want.params).length ? '?' + new URLSearchParams(want.params) : '')); } catch (e) { console.warn(e); }
    return true;
  }
  const tp = teamPage(route);
  if (tp && hostSettings(tp, pageOf(route))) {
    history.replaceState(null, '', lastHash && !/^#\/?(einstellungen|personal|termine)/.test(lastHash) ? lastHash : '#/uebersicht'); route = parseHash();
    return true;
  }
  if (route.view === 'einstellungen' && hostSettings(route.params.tab)) {
    history.replaceState(null, '', lastHash && !/^#\/?einstellungen/.test(lastHash) ? lastHash : '#/uebersicht'); route = parseHash();
    return true;
  }
  lastHash = location.hash;
  return false;
}

/* Ohne Kalender Apotheke (z. B. direkt aufgerufen): Hinweis statt Programm */
function renderStandalone() {
  const root = $('#app'); clear(root); header = null; nav = null; main = null;
  document.title = 'Chefkalender';
  root.append(h('div.lock', h('div.lock-card',
    h('img.lock-logo', { src: 'icons/icon.svg', alt: '', width: 72, height: 72 }),
    h('h1.lock-title', 'Chefkalender'),
    h('p.lock-sub', 'Der Chefkalender wird im Programm „Kalender Apotheke“ geöffnet: im Chef-Büro oben auf den Reiter „👔 Chefkalender“ klicken.'),
    h('a.btn.btn-gold.lock-btn', { href: '../index.html' }, 'Zum Kalender Apotheke'))));
}
/* Datei auf X: nicht lesbar oder beschädigt → nichts überschreiben, Hinweis zeigen */
function renderProblem() {
  const root = $('#app'); clear(root); header = null; nav = null; main = null;
  root.append(h('div.lock', host && host.back ? h('button.btn.lock-back', { type: 'button', onclick: () => host.back() }, '← Personalkalender') : null, h('div.lock-card',
    h('h1.lock-title', '⚠️ Chefkalender kann nicht geöffnet werden'),
    h('p.lock-sub', store.problem()),
    h('p.lock-sub', 'Es wurde nichts verändert. Bitte prüfen Sie, ob Laufwerk X: erreichbar ist, und versuchen Sie es noch einmal. Ist die Datei beschädigt: Im Ordner X:\\Kalender Büro Wawi\\Chef-Kalender\\Sicherungen liegt für jeden Tag eine Kopie.'),
    h('button.btn.btn-gold.lock-btn', { type: 'button', onclick: async () => { await store.load(); render(); } }, 'Noch einmal versuchen'))));
}
/* Ersteinrichtung, Schritt 2: Passwort festlegen. Erst danach wird überhaupt etwas gespeichert (auf X:, ab 7.44 unverschlüsselt). */
function renderSetPassword() {
  const root = $('#app'); clear(root); header = null; nav = null; main = null;
  document.title = 'Passwort festlegen · Chefkalender';
  const min = store.security.MIN_PASSWORD_LENGTH;
  const p1 = pwInput('Passwort'), p2 = pwInput('Passwort wiederholen');
  const err = h('p.lock-error', { role: 'alert' });
  const btn = h('button.btn.btn-gold.lock-btn', { type: 'submit' }, 'Passwort festlegen und speichern');
  const form = h('form.lock-form.stack', { onsubmit: async (e) => {
    e.preventDefault(); err.textContent = '';
    const a = p1.input.value;
    if (a.length < min) { err.textContent = `Das Passwort muss mindestens ${min} Zeichen haben.`; p1.input.focus(); return; }
    if (a !== p2.input.value) { err.textContent = 'Die beiden Passwörter stimmen nicht überein.'; p2.input.focus(); return; }
    btn.disabled = true; btn.textContent = 'Wird gespeichert …';
    try {
      const { recoveryCode } = await store.security.enable(a);
      await recoveryDialog(recoveryCode);
      buildShell(); render();
      toast('Der Chefkalender ist eingerichtet und wird auf X: gespeichert.', { type: 'success', timeout: 6000 });
    } catch (x) { err.textContent = String(x && x.message || x); btn.disabled = false; btn.textContent = 'Passwort festlegen und speichern'; }
  } }, p1.el, strengthMeter(p1.input), p2.el, err, btn);
  root.append(h('div.lock', host && host.back ? h('button.btn.lock-back', { type: 'button', onclick: () => host.back() }, '← Personalkalender') : null, h('div.lock-card.lock-wide',
    h('img.lock-logo', { src: 'icons/icon.svg', alt: '', width: 72, height: 72 }),
    h('h1.lock-title', 'Passwort für den Chefkalender festlegen'),
    h('p.lock-sub', `Der Chefkalender öffnet sich nur mit diesem Passwort. Die Daten liegen auf Laufwerk X: (die Datei selbst ist nicht verschlüsselt). Die Länge bestimmen Sie selbst – mindestens ${min} Zeichen.`),
    h('p.lock-sub', 'Das Passwort wird an jedem Chef-PC nur einmal nach dem Start gefragt. Danach bleibt der Chefkalender offen, bis Sie auf 🔒 klicken (oder Edge schließen).'),
    form,
    h('button.link-btn.lock-link', { type: 'button', onclick: async () => { await store.load(); render(); } }, '← Zurück zur Auswahl (es wurde noch nichts gespeichert)'))));
  setTimeout(() => p1.input.focus(), 30);
}

function renderOnboarding() {
  const root = $('#app');
  clear(root);
  header = null;
  onboarding.render(root, { store, done: () => { buildShell(); render(); } });
}

// ---------- Passwortschutz: Sperrbildschirm, Sperren, automatische Sperre ----------
let lockShown = false;
function renderLock() {
  const root = $('#app');
  // Alles, was Daten zeigen könnte, entfernen (Dialoge, Menüs, Meldungen)
  document.querySelectorAll('.modal-backdrop, .popover').forEach((el) => el.remove());
  document.querySelectorAll('.toast-host .toast').forEach((el) => el.remove());
  document.body.classList.remove('readonly');
  clear(root);
  header = null; nav = null; main = null;
  lockShown = true;
  document.title = 'Gesperrt · Chef-Kalender';
  lockScreen.render(root, {
    store,
    done: ({ role, passwordChanged } = {}) => {
      lockShown = false;
      lastActivity = Date.now();
      lastSettingsYear = store.get()?.settings?.year ?? null;
      route = parseHash();
      store.applyPendingFile();
      buildShell();
      render();
      if (passwordChanged) toast('Neues Passwort gespeichert.', { type: 'success' });
      if (role === 'viewer') toast('Nur-Lesen-Modus: Sie können alles ansehen, aber nichts ändern.', { type: 'warn', timeout: 6000 });
    },
  });
}

function lockNow(reason) {
  if (!store.security.isEnabled() || store.needsUnlock()) return;
  store.security.lock().then(() => { if (!lockShown) renderLock(); });
  renderLock();
  if (reason === 'auto') toast('Automatisch gesperrt (keine Eingabe).', { timeout: 5000 });
}

let lastActivity = Date.now();
const markActive = () => { lastActivity = Date.now(); };
for (const ev of ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart']) document.addEventListener(ev, markActive, { capture: true, passive: true });
function checkAutoLock() {
  if (host) return;   // eingebaut: Wunsch des Nutzers – offen bis 🔒 (oder bis Edge geschlossen wird)
  if (!store.security.isEnabled() || store.needsUnlock()) return;
  const min = Number(store.get()?.settings?.security?.autoLockMinutes) || 0;
  if (min > 0 && Date.now() - lastActivity >= min * 60000) lockNow('auto');
}
setInterval(checkAutoLock, 1000);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') checkAutoLock(); });

function showHelp() {
  modal({
    title: 'Hilfe & Tastenkürzel',
    wide: true,
    body: h('div.help',
      h('h3', 'Tastenkürzel'),
      h('table.mini-table', h('tbody',
        [['Strg + Z', 'Rückgängig'], ['Strg + Y', 'Wiederholen'], ['g dann ü/p/k/u/b/n/e', 'Springen zu Übersicht / Arbeitsplaner / Chefkalender / Überstunden & Urlaube / Besetzungsschnellübersicht / Notdienstplaner / Einstellungen'],
          ['← →', 'Im Planer/Kalender: vorheriger/nächster Monat'],
          ['Planer: Buchstabe', 'Kürzel in markierte Zelle setzen (u, k, kv, ?, …)'], ['Planer: Ziffer / + / −', 'Über-/Minusstunden eintragen (z. B. 30 min, 1h, -1:15)'],
          ['Planer: Entf', 'Eintrag löschen (Plan gilt wieder)'], ['Planer: Enter', 'Kürzel-Auswahl öffnen'], ['Planer: Bild ↑/↓', 'Monat wechseln'],
          ['Kalender: H', 'Zu heute springen'], ['Esc', 'Dialog schließen']].map(([k, v]) => h('tr', h('td', h('kbd', k)), h('td', v))))),
      h('h3', 'So funktioniert es'),
      h('ul',
        h('li', 'Der Wochenplan jeder Person (Mitarbeiter → Wochenplan) erzeugt automatisch die Schichten im Planer – wie in der Excel-Zeile 4–16.'),
        h('li', 'Im Planer klicken Sie auf einen Tag einer Person und wählen ein Kürzel (u, k, uv …). Mehrere Tage: Maus gedrückt halten und ziehen.'),
        h('li', 'Die Besetzungszeilen unter dem Planer und die Ampel zeigen sofort, ob genug Personal da ist (rot = zu wenig).'),
        h('li', host ? 'Alle Daten liegen auf Laufwerk X: (Ordner „Chef-Kalender“), geschützt mit Ihrem Passwort. Mit „← Personalkalender“ oben geht es zurück zum Kalender Apotheke.' : 'Alle Daten bleiben nur auf diesem Gerät im Browser. Unter Einstellungen → Daten können Sie eine Sicherungsdatei anlegen.'))),
    actions: [{ label: 'Schließen', kind: 'primary' }],
  });
}

// Tastenkürzel
let gPressed = false;
document.addEventListener('keydown', (e) => {
  if (lockShown || store.needsUnlock()) return; // gesperrt: keine Tastenkürzel
  const tag = (e.target.tagName || '').toLowerCase();
  const typing = tag === 'input' || tag === 'textarea' || tag === 'select' || e.target.isContentEditable;
  if ((e.ctrlKey || e.metaKey) && !typing && document.querySelector('.modal-backdrop') === null) {
    if (e.key.toLowerCase() === 'z' && !e.shiftKey) { e.preventDefault(); store.undo(); }
    else if (e.key.toLowerCase() === 'y' || (e.key.toLowerCase() === 'z' && e.shiftKey)) { e.preventDefault(); store.redo(); }
    return;
  }
  if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === '?') { showHelp(); return; }
  if (gPressed) {
    const map = { ü: 'uebersicht', u: 'konten', p: 'planer', k: 'kalender', b: 'besetzung', n: 'notdienste', e: 'einstellungen' };
    if (map[e.key]) navigate(map[e.key]);
    gPressed = false;
    return;
  }
  if (e.key === 'g') { gPressed = true; setTimeout(() => (gPressed = false), 1200); }
});

window.addEventListener('hashchange', () => { route = parseHash(); if (routeGuard()) { if (main && !EMBED) { renderNav(); renderMain(); } return; } if (EMBED) { if (main && !store.isEmpty() && !store.needsUnlock()) renderMain(); return; } if (!nav || !main) return; if (window.innerWidth <= 900 && ui.sidebar) { ui.sidebar = false; $('.layout')?.classList.add('sidebar-collapsed'); } if (!store.isEmpty() && !store.needsUnlock()) { renderNav(); renderMain(); main?.focus({ preventScroll: true }); } });
window.addEventListener('popstate', () => { route = parseHash(); });

let renderQueued = false;
let lastSettingsYear = null;
store.subscribe((s, meta) => {
  // Wird das Standard-Jahr in den Einstellungen geändert, springt die Anzeige dorthin
  const sy = s?.settings?.year;
  if (lastSettingsYear !== null && sy && sy !== lastSettingsYear) { ui.year = sy; saveUI(); }
  lastSettingsYear = sy ?? lastSettingsYear;
  if (renderQueued) return;
  renderQueued = true;
  requestAnimationFrame(() => {
    renderQueued = false;
    if (folderGate) return;
    if (store.needsUnlock()) { if (!lockShown) renderLock(); return; }
    if (store.isEmpty()) return;
    if (store.needsPassword()) { if (meta && meta.replace && !document.querySelector('.lock-wide')) render(); return; }
    if (lockShown) return; // Sperrbildschirm schließt sich nur über „Entsperren“
    if (EMBED) { if (!main) buildEmbedShell(); renderMain(); return; }
    if (!header) { buildShell(); }
    renderHeader(); renderNav(); renderMain();
  });
  if (meta && (meta.undo || meta.redo)) toast(meta.label, { timeout: 1800 });
  if (meta?.blocked) toast(meta.label, { type: 'warn', timeout: 2500 });
  if (meta?.fileConflict) showFileConflict();
});

// Theme
// Theme: hell/dunkel + Programmfarben + Kalender-/Ampelfarben aus den Einstellungen
function applyTheme() {
  const s = store.get()?.settings;
  const root = document.documentElement;
  root.dataset.theme = s?.theme || 'auto';
  const a = s?.appearance || {};
  const preset = THEME_PRESETS[a.preset] || THEME_PRESETS.navy;
  const primary = a.primary || preset.primary;
  const accent = a.accent || preset.accent;
  const vars = {
    '--navy': primary, '--navy-2': shade(primary, 0.12), '--navy-3': shade(primary, 0.25),
    '--gold': accent, '--gold-soft': mix(accent, '#ffffff', 0.72),
    ...(a.calendarColors || {}), ...(a.statusColors || {}),
  };
  let css = ':root{';
  for (const [k, v] of Object.entries(vars)) if (v && /^--[a-z0-9-]+$/.test(k) && /^#[0-9a-f]{3,8}$/i.test(v)) css += `${k}:${v};`;
  css += `--ui-scale:${Math.min(1.3, Math.max(0.85, Number(a.fontScale) || 1))};}`;
  let tag = document.getElementById('theme-vars');
  if (!tag) { tag = document.createElement('style'); tag.id = 'theme-vars'; document.head.appendChild(tag); }
  tag.textContent = css;
  root.dataset.density = a.density || 'normal';
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', primary);
}
function hexToRgb(h) { const x = h.replace('#', ''); const f = x.length === 3 ? x.split('').map((c) => c + c).join('') : x.slice(0, 6); return [0, 2, 4].map((i) => parseInt(f.slice(i, i + 2), 16)); }
function rgbToHex(r) { return '#' + r.map((v) => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, '0')).join(''); }
function mix(a, b, t) { const x = hexToRgb(a), y = hexToRgb(b); return rgbToHex(x.map((v, i) => v + (y[i] - v) * t)); }
function shade(c, t) { return mix(c, '#ffffff', t); }
store.subscribe(applyTheme);
// ab 7.60 (Wunsch des Nutzers): Import-Kürzel aus dem Excel-Einlesen („Import: bwl“ …) einmal in „Fehlt“ + Notiz umwandeln – vorher Sicherung
let impFixBusy = false;
store.subscribe(async () => {
  if (EMBED || impFixBusy || !host) return;
  const s = store.get();
  if (!s || store.needsUnlock() || store.isEmpty() || store.needsPassword() || !(s.codes || []).some(isImportCode)) return;
  impFixBusy = true;
  try {
    let bk = '';
    try { bk = await store.backupNow('vor-umwandlung'); } catch (e) { console.warn('Sicherung vor Umwandlung', e); impFixBusy = false; return; }   // ohne Sicherung nichts umwandeln
    let n = 0;
    store.update((d) => { n = importCodeFix(d); }, 'Import-Kürzel in „Fehlt“ mit Notiz umgewandelt');
    if (n) toast(`${n} Tage mit Import-Kürzeln (z. B. „bwl“) stehen jetzt als „Fehlt“ mit Notiz im Planer.` + (bk ? ' Sicherung vorher: ' + bk : ''), { type: 'success', timeout: 9000 });
  } finally { setTimeout(() => { impFixBusy = false; }, 1500); }
});
// ab 7.65 (Wunsch des Nutzers): Notizen aus dem Excel-Einlesen (z. B. „bwl“) einmal als Terminnamen übernehmen – steht dann im Planer
let titleFixDone = false;
store.subscribe(() => {
  if (EMBED || titleFixDone || impFixBusy || !host) return;
  const s = store.get();
  if (!s || store.needsUnlock() || store.isEmpty() || store.needsPassword() || (s.codes || []).some(isImportCode)) return;
  titleFixDone = true;
  if (s.settings?.titleFix765) return;
  let n = 0;
  setTimeout(() => {
    store.update((d) => { n = importTitleFix(d); }, 'Notizen aus dem Excel-Einlesen als Terminnamen übernommen');
    if (n) toast(`${n} Tage zeigen im Planer jetzt den Grund aus der Excel (z. B. „bwl“) statt „-“.`, { type: 'success', timeout: 7000, action: { label: 'Rückgängig', run: () => store.undo() } });
  }, 0);
});
// ab 7.47: als Einstellungsseite eingebettet – jede Änderung sofort speichern und dem Hauptprogramm Bescheid geben
if (EMBED) {
  let t = 0;
  store.subscribe((s, meta) => {
    if (!meta || meta.silent || meta.blocked) return;
    clearTimeout(t);
    t = setTimeout(async () => { try { await store.flushPending(); if (host && host.embedSaved) host.embedSaved(); } catch (e) { console.warn(e); } }, 350);
  });
  window.chefEmbedApi = { flush: () => store.flushPending(), busy: () => store.hasPendingWrites() || !!document.querySelector('.modal-backdrop') };
}

async function start() {
  if (!host) { renderStandalone(); return; }
  await store.load();
  lastSettingsYear = store.get()?.settings?.year ?? null;
  route = parseHash();
  if (!EMBED && route.view === 'einstellungen') { lastHash = '#/uebersicht'; routeGuard(); }
  if (!EMBED && teamPage(route)) { history.replaceState(null, '', '#/uebersicht'); route = parseHash(); lastHash = location.hash; }   // ab 7.54: alte Startseite „Mitarbeiter“/„Geburtstage“
  applyTheme();
  try { await decideFolderGate(); } catch (e) { console.warn('Datenordner', e); folderGate = null; }
  applyTheme();
  render();
  // Service Worker – nur für diesen Ordner (Scope ./), damit andere Apps unter derselben Domain unberührt bleiben.
  if (!host && 'serviceWorker' in navigator && location.protocol !== 'file:') {   // eingebaut: das Hauptprogramm hat seinen eigenen Service Worker
    navigator.serviceWorker.register('./sw.js', { scope: './' }).then((reg) => {
      reg.addEventListener('updatefound', () => {
        const nw = reg.installing;
        nw?.addEventListener('statechange', () => {
          if (nw.state === 'installed' && navigator.serviceWorker.controller) {
            toast('Eine neue Version des Chef-Kalenders ist da.', { timeout: 20000, action: { label: 'Neu laden', run: () => location.reload() } });
          }
        });
      });
    }).catch((e) => console.warn('SW', e));
  }
}

start();
