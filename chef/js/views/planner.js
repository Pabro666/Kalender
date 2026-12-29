// Planer – Herzstück: Personen-Zeilen × Tage (Monat / Quartal / Jahr) mit Besetzungs-Ampel.
// Ersetzt das Excel-Hauptraster. Das Raster wird als HTML-Text gebaut (schnell, auch 15 × 366 Zellen)
// und über wenige delegierte Ereignis-Listener bedient (kein Listener pro Zelle).
// Routen-Parameter: m=YYYY-MM, mode=month|quarter|year, role=<Rolle>, all=1 (Ausgeschiedene), sv=abs (Ist/Soll),
// aus=<ausgeblendete Filter, kommagetrennt – gleiche IDs wie im Kalender>, p=<Person>
import { h, toast, popover, closePopover, esc, num, select, checkbox, input, modal } from '../ui/dom.js';
import { codePicker, dayDetails, codeChip, statusBadge, editDayNote, markColors } from '../ui/common.js';
import * as E from '../core/engine.js';
import * as D from '../core/dates.js';
import { METRICS } from '../core/model.js';
import { formatDuration } from '../core/duration.js';
import { upcomingPanel, upcClosed } from '../ui/upcoming.js';
import { cellDialog } from '../ui/cell-dialog.js';
import { dutyColor, dutyText } from '../core/dutycolor.js';
import { openEventDialog } from './calendar.js';
import { richNote, noteRefs, insertRef, flashRef, focusEnd, monthName } from '../ui/month-note.js';

// ---------- UI-Gedächtnis (überlebt das Neu-Rendern, nicht das Neuladen) ----------
const mem = {
  view: { key: null, ym: null }, // zuletzt gezeigter Zeitraum (für Scroll-Wiederherstellung)
  scroll: {}, // key -> {l, t}
  q: '', // Namenssuche
  paintOn: false,
  paintCode: null, // null = nichts gewählt, '' = Radiergummi
  paintMark: null, // null = keine Markierung gewählt, 'm1'..'m6' = Markierung, '' = Markierung entfernen
  skip: true, // bei Abwesenheit freie Tage / So / Feiertage überspringen
  legend: false,
  focus: null, // {sid, iso} – Tastatur-Fokus
  refocus: false,
  typeBuf: '',
  typeTimer: null,
  vacOpen: false, // ab 7.59: Feld „Urlaubsanträge“ unter dem Planer aufgeklappt?
  vacWho: '', // … Filter Mitarbeiter (Name wie im Urlaubskalender)
  vacRange: '', // … '' = alle Zeiträume, 'view' = nur im angezeigten Zeitraum
  cross: { sid: '', iso: '' }, // ab 7.62: markierte Zeile (Mitarbeiter) und Spalte (Tag) – Fadenkreuz zum Finden
  jump: null, // ab 7.65: {iso, sid} – Ziel eines Sprungs in den Planer (bis zum nächsten Klick markiert)
};
let cur = null; // aktueller Render-Kontext
let drag = null; // laufende Mausauswahl
let lastPointer = 'mouse';
let selCells = []; // markierte td-Elemente
let jumpArmed = false; // ab 7.65: Sprung-Markierung wartet auf den nächsten Klick

const MODES = [['month', 'Monat'], ['quarter', 'Quartal'], ['year', 'Jahr']];
// Filter-/Legendenleiste wie im Kalender (gleiche IDs und Farbfelder .sw-*, damit Routen-Parameter `aus=` und
// Farbanpassungen in den Einstellungen überall gleich wirken). Ausblenden ändert nur die Anzeige, nie die Besetzung.
const FILTERS = [
  { id: 'abs', label: 'Abwesenheiten', sw: 'sw-abs', tip: 'Urlaub, Krank, Frei, Schule und Urlaubsanfragen in den Zellen' },
  { id: 'shift', label: 'Schichten', sw: 'sw-shift', tip: 'Geplante Arbeitszeiten (t, v, n …) in den Zellen' },
  { id: 'duty', label: 'Notdienste', sw: 'sw-duty', tip: 'Notdienst-Balken in den Zellen und Notdienste in der Zeile „Ereignisse“' },
  { id: 'hol', label: 'Feiertage', sw: 'sw-hol', tip: 'Feiertage und Brauchtumstage (Spaltenfarbe und Ereignisse)' },
  { id: 'school', label: 'Ferien', sw: 'sw-school', tip: 'Schulferien (Färbung der Kopfzeilen)' },
  { id: 'bday', label: 'Geburtstage', sw: 'sw-bday', tip: 'Geburtstage in der Zeile „Ereignisse“' },
  { id: 'evPriv', label: 'Termine privat', sw: 'sw-privat', tip: 'Private Termine in der Zeile „Ereignisse“' },
  { id: 'evApo', label: 'Termine Apotheke & Team', sw: 'sw-apotheke', tip: 'Termine der Apotheke und des Teams in der Zeile „Ereignisse“' },
  { id: 'note', label: 'Tagesinfos', sw: 'sw-note', tip: 'Zeile „Info“ mit den Tagesinfos' },
  { id: 'mark', label: 'Markierungen', sw: 'sw-mark', tip: 'Farbige Markierungen (Person + Tag)' },
];
function readFilters(params) {
  const off = new Set(String(params.aus || '').split(',').filter(Boolean));
  return Object.fromEntries(FILTERS.map((f) => [f.id, !off.has(f.id)]));
}
const ownerOf = (state) => state.staff.find((s) => s.isOwner) || null;
const isPrivateEv = (ev) => !!ev.private || ev.category === 'privat';
/** Abwesenheits-Kürzel (Urlaub, Krank, Frei, Schule, Anfrage …)? */
const isAbsCode = (def) => !!def && !!(def.absent || def.vacation || def.sick || def.request);

// Ab 7.52 (Wunsch des Nutzers): nur noch Vormittag/Nachmittag – die Farbe zeigt aber weiter den schlimmsten Wert
// des Halbtags (auch wenn nur PTA/PKA oder Apotheker fehlen, Hinweistext nennt alles). Dazu die Zeile „Da gesamt“.
const STAFFING_ROWS = [
  ['vm', 'Vormittag'], ['nm', 'Nachmittag'],
];
const HALF_METRICS = { vm: ['vm', 'vPta', 'vApo'], nm: ['nm', 'nPta', 'nApo'] };

/** Wie viele zählende Personen (Apotheker, PTA, PKA – Rollen mit „zählt zur Gesamtbesetzung“) sind an dem Tag da? */
export function presentTotal(state, sd) {
  const counts = (st) => !!E.getRole(state, st.roleId)?.inTotal;
  const vm = sd.present.vm.filter(counts), nm = sd.present.nm.filter(counts);
  const all = new Map();
  for (const st of [...vm, ...nm]) all.set(st.id, st);
  return { total: all.size, vm: vm.length, nm: nm.length, people: [...all.values()] };
}

// ---------- Zeitraum ----------
function resolve(ctx) {
  const p = ctx.params;
  const mode = MODES.some(([m]) => m === p.mode) ? p.mode : 'month';
  const t = D.today();
  let ym = /^\d{4}-\d{2}$/.test(p.m || '') ? p.m : null;
  if (!ym) ym = Number(t.slice(0, 4)) === ctx.year ? t.slice(0, 7) : `${ctx.year}-01`;
  if (Number(ym.slice(0, 4)) !== ctx.year) ym = `${ctx.year}-${ym.slice(5)}`; // Jahr in der Kopfzeile gewechselt
  const y = ctx.year;
  const m0 = Math.min(11, Math.max(0, Number(ym.slice(5)) - 1));
  let days;
  if (mode === 'month') days = D.monthDays(y, m0);
  else if (mode === 'quarter') {
    const q0 = Math.floor(m0 / 3) * 3;
    days = [...D.monthDays(y, q0), ...D.monthDays(y, q0 + 1), ...D.monthDays(y, q0 + 2)];
  } else days = D.yearDays(y);
  const title = mode === 'month' ? `${D.MONTHS[m0]} ${y}`
    : mode === 'quarter' ? `${Math.floor(m0 / 3) + 1}. Quartal ${y} (${D.MONTHS_SHORT[Math.floor(m0 / 3) * 3]}–${D.MONTHS_SHORT[Math.floor(m0 / 3) * 3 + 2]})`
      : `Jahr ${y}`;
  return { mode, ym: `${y}-${String(m0 + 1).padStart(2, '0')}`, y, m0, days, title, key: mode + '|' + (mode === 'year' ? y : mode === 'quarter' ? `${y}-Q${Math.floor(m0 / 3)}` : ym) };
}

function goMonth(ctx, R, delta) {
  const step = R.mode === 'year' ? 12 : R.mode === 'quarter' ? 3 : 1;
  const next = D.addMonths(R.ym + '-01', delta * step).slice(0, 7);
  setMonth(ctx, next);
}
function setMonth(ctx, ym) {
  const y = Number(ym.slice(0, 4));
  ctx.setParams({ m: ym });
  if (y !== ctx.year) ctx.setYear(y);
}

// ---------- Reihenfolge der Gruppen (ab 7.60) ----------
/** Rollen in der Reihenfolge des Planers: settings.plOrder (nur Ergänzung), sonst Fahrer zuerst, dann wie unter Rollen */
export function plRoles(state) {
  const roles = state.roles || [];
  const ord = Array.isArray(state.settings?.plOrder) ? state.settings.plOrder : ['fahrer'];
  const pos = new Map(ord.map((id, i) => [id, i]));
  return roles.map((r, i) => ({ r, i })).sort((a, b) => (pos.has(a.r.id) ? pos.get(a.r.id) : ord.length + a.i) - (pos.has(b.r.id) ? pos.get(b.r.id) : ord.length + b.i)).map((x) => x.r);
}
function moveGroup(roleId, dir) {
  const { state, ctx } = cur;
  // nur sichtbare Gruppen tauschen (leere Rollen werden übersprungen)
  const shown = [...cur.root.querySelectorAll('tr.grp[data-role]')].map((tr) => tr.dataset.role).filter(Boolean);
  const i = shown.indexOf(roleId), j = i + dir;
  if (i < 0 || j < 0 || j >= shown.length) return;
  const all = plRoles(state).map((r) => r.id);
  const a = all.indexOf(shown[i]), b = all.indexOf(shown[j]);
  [all[a], all[b]] = [all[b], all[a]];
  const name = state.roles.find((r) => r.id === roleId)?.name || roleId;
  ctx.store.update((d) => { d.settings ||= {}; d.settings.plOrder = all; }, `Gruppe „${name}“ ${dir < 0 ? 'nach oben' : 'nach unten'} verschoben`);
}

// ---------- ab 7.65: Fahrer und Sonstige einklappen (je PC gemerkt) ----------
const FOLD_KEY = 'kalchef_pl_fold';
export const FOLDABLE = new Set(['fahrer', 'sonst']);
function foldGet() { try { const a = JSON.parse(localStorage.getItem(FOLD_KEY) || '[]'); return new Set(Array.isArray(a) ? a.filter((x) => FOLDABLE.has(x)) : []); } catch { return new Set(); } }
function foldToggle(roleId) {
  const f = foldGet();
  if (f.has(roleId)) f.delete(roleId); else f.add(roleId);
  try { localStorage.setItem(FOLD_KEY, JSON.stringify([...f])); } catch { /* egal */ }
  applySearch();
  markCross(); markJump(); markSaved(); markRefs();
}
/**
 * ab 7.65 (Wunsch des Nutzers): Fahrt nicht ersetzt? Je Vormittag/Nachmittag: weniger Fahrer da, als laut Wochenplan eingeteilt sind.
 * Rückgabe null (alles gut) oder {halves: [{h, plan, da, miss: [{st, why}], extra: [st]}]}
 */
export function driverGap(state, drivers, iso) {
  if (!drivers.length || E.isClosedHoliday(state, iso)) return null;
  const out = [];
  for (const h of ['vm', 'nm']) {
    let plan = 0, da = 0; const miss = [], extra = [];
    for (const st of drivers) {
      const pc = E.plannedCode(state, st, iso), ds = E.dayStatus(state, st, iso);
      const planned = pc === 't' || (pc === 'v' && h === 'vm') || (pc === 'n' && h === 'nm');
      if (planned) plan++;
      if (ds[h]) da++;
      if (planned && !ds[h]) miss.push({ st, why: ds.codeDef?.label || ds.code || 'nicht da' });
      if (!planned && ds[h]) extra.push(st);
    }
    if (plan && da < plan) out.push({ h, plan, da, miss, extra });
  }
  return out.length ? { halves: out } : null;
}

// ---------- Daten-Helfer ----------
function setEntry(draft, sid, iso, fn) {
  draft.entries ||= {};
  const map = (draft.entries[sid] ||= {});
  const e = { ...(map[iso] || {}) };
  fn(e);
  for (const k of ['code', 'note', 'pharmacyId', 'mark', 'title']) if (!e[k]) delete e[k];   // title ab 7.65 (Terminname)
  if (!Number(e.hours)) delete e.hours;
  if (Object.keys(e).length) map[iso] = e; else delete map[iso];
  if (!Object.keys(map).length) delete draft.entries[sid];
}

function fmtHours(v) {
  const n = Number(v) || 0;
  return (n > 0 ? '+' : n < 0 ? '−' : '') + num(Math.abs(n), 2);
}

function shortName(st) { return st.short || st.name || '?'; }

function whoWhen(targets) {
  const names = [...new Set(targets.map((t) => t.st.name || t.st.short))];
  const who = names.length > 2 ? `${names.slice(0, 2).join(', ')} +${names.length - 2}` : names.join(', ');
  const isos = targets.map((t) => t.iso).sort();
  const when = isos.length === 1 ? D.fmt(isos[0], { short: true }) : `${D.fmt(isos[0], { short: true })}–${D.fmt(isos.at(-1), { short: true })}`;
  return `${who}, ${when}`;
}

// ---------- Ansicht ----------
export default {
  id: 'planer',
  title: 'Arbeitsplaner',
  icon: '🗓️',
  render(root, ctx) {
    const t0 = performance.now();
    const state = ctx.state;
    const R = resolve(ctx);
    const pid = ctx.pharmacyId;
    const includeInactive = ctx.params.all === '1';
    const roleF = ctx.params.role || '';
    const showAbs = ctx.params.sv === 'abs';
    const F = readFilters(ctx.params);
    const pf = ctx.params.p || ''; // Personenfilter (Mitarbeiter-ID)
    const owner = ownerOf(state);
    const first = R.days[0], last = R.days.at(-1);

    // Personen im Zeitraum
    let list = E.staffList(state, { pharmacyId: pid, includeInactive, year: R.y })
      .filter((s) => includeInactive || ((!s.startDate || s.startDate <= last) && (!s.endDate || s.endDate >= first)));
    if (roleF) list = list.filter((s) => s.roleId === roleF);
    if (pf) list = list.filter((s) => s.id === pf);
    const groups = [];
    const roleIdx = new Map(state.roles.map((r, i) => [r.id, i]));
    for (const r of plRoles(state)) {   // ab 7.60: Reihenfolge der Gruppen änderbar (Fahrer ab Werk ganz oben)
      const members = list.filter((s) => s.roleId === r.id);
      if (members.length) groups.push({ role: r, members });
    }
    const orphans = list.filter((s) => !roleIdx.has(s.roleId));
    if (orphans.length) groups.push({ role: { id: '', name: 'Ohne Rolle', color: '' }, members: orphans });
    const rows = groups.flatMap((g) => g.members);

    // Tages-Infos
    const today = D.today();
    const wkStart = D.mondayOf(today), wkEnd = D.addDays(wkStart, 5); // Mo–Sa wie in der Excel
    const dutyByDay = new Map();
    if (F.duty) {
      for (const d of state.duties || []) {
        if (d.date < first || d.date > last) continue;
        if (pf && d.apoId !== pf && d.ptaId !== pf && d.driverId !== pf) continue;
        (dutyByDay.get(d.date) || dutyByDay.set(d.date, []).get(d.date)).push(d);
      }
    }
    // Termine unter Filter (privat / Apotheke & Team) und Personenfilter – wie im Kalender
    const evVisible = (ev) => {
      if (isPrivateEv(ev) ? !F.evPriv : !F.evApo) return false;
      if (pf) return ev.staffId ? ev.staffId === pf : (!!owner && owner.id === pf); // Termine ohne Person gehören dem Chef
      return true;
    };
    const meta = R.days.map((iso) => {
      const wd = D.weekday(iso);
      const info = E.dayInfo(state, iso);
      const legal = F.hol ? info.holidays.filter((x) => x.kind === 'gesetzlich') : [];
      const custom = F.hol ? info.holidays.filter((x) => x.kind !== 'gesetzlich') : [];
      const events = info.events.filter(evVisible);
      const birthdays = F.bday ? info.birthdays : [];
      const school = F.school ? info.school : null;
      const note = F.note ? info.note : '';
      const duties = dutyByDay.get(iso) || [];
      const dutyStaff = new Set(duties.flatMap((d) => [d.apoId, d.ptaId, d.driverId]).filter(Boolean));
      // ab 7.62: Spalte in der Farbe des Notdienst-Apothekers (erster Notdienst des Tages mit Apotheker)
      const dApo = duties.find((d) => d.apoId)?.apoId || '';
      const dCol = duties.length ? dutyColor(state, dApo) : '';
      const sd = E.staffingDay(state, iso, pid);
      let cls = '';
      if (iso >= wkStart && iso <= wkEnd) cls += ' wk';
      if (iso === today) cls += ' td';
      if (custom.length) cls += ' cu';
      if (legal.length) cls += ' ho';
      if (wd === 6) cls += ' su';
      if (wd === 0) cls += ' mo';
      if (iso.endsWith('-01')) cls += ' m1';
      if (dCol) cls += ' ndc';
      return { iso, wd, info, legal, custom, events, birthdays, school, note, duties, dutyStaff, dApo, dCol, sd, cls, nds: dCol ? `--ndc:${dCol};--ndt:${dutyText(dCol)}` : '' };
    });

    cur = { ctx, R, rows, meta, state, pid, root, F };

    // ---------- Seitenaufbau ----------
    const view = h('div.planner-view' + (mem.paintOn ? '.painting' : ''));
    view.append(
      buildPrintHead(ctx, R),
      buildToolbar(ctx, R, state, meta),
      buildFilterBar(ctx, state, F, pf, owner),
      buildPalette(state),
      buildLegend(state),
    );

    const wrap = h('div.pl-wrap', { tabindex: '0', 'aria-label': 'Planer-Raster. Pfeiltasten bewegen, Buchstaben setzen ein Kürzel, Entf löscht, Enter öffnet die Auswahl.' });
    if (!rows.length) {
      view.append(h('div.empty-hint', h('p', state.staff.length ? 'Keine Mitarbeiter passen zum Filter.' : 'Noch keine Mitarbeiter angelegt.'),
        h('button.btn.btn-primary', { onclick: () => ctx.nav('personal') }, 'Mitarbeiter verwalten')));
    }
    wrap.innerHTML = buildTable(state, R, rows, groups, meta, showAbs, F);
    // Ab 7.52: rechts die Leiste „📌 Anstehende Termine“ (wie im Chefkalender)
    view.append(h('div.pl-split' + (upcClosed() ? '.upc-closed' : ''), wrap, upcomingPanel(ctx, { onToggle: () => ctx.refresh() })), buildVacPanel(ctx, R, state), buildBelow(ctx, R, state, F, evVisible, pf));
    root.append(view);
    cur.wrap = wrap;
    cur.trs = [...wrap.querySelectorAll('tr.srow')];
    plZoomApply(); plZoomListen();   // ab 7.58
    wrap.addEventListener('wheel', (e) => { if (!e.ctrlKey) return; e.preventDefault(); plZoomStep(e.deltaY < 0 ? 1 : -1); }, { passive: false });

    // Suche anwenden, Fokus-Zelle und Fadenkreuz markieren
    applySearch();
    markFocus();
    markCross();
    markJump();
    markSaved();
    markRefs();

    // Ereignisse (delegiert)
    wrap.addEventListener('pointerdown', onPointerDown);
    wrap.addEventListener('dblclick', onDblClick);   // ab 7.66: Fenster nur per Doppelklick
    wrap.addEventListener('pointermove', onPointerMove);
    wrap.addEventListener('click', onClick);
    wrap.addEventListener('keydown', onGridKey);
    wrap.addEventListener('scroll', () => { mem.scroll[R.key] = { l: wrap.scrollLeft, t: wrap.scrollTop }; }, { passive: true });

    // Scrollposition: gleicher Zeitraum -> wiederherstellen, sonst zum Monat/heute springen
    if (mem.view.key === R.key && mem.view.ym === R.ym && mem.scroll[R.key]) {
      wrap.scrollLeft = mem.scroll[R.key].l;
      wrap.scrollTop = mem.scroll[R.key].t;
    } else if (R.mode !== 'month') {
      const target = R.days.includes(today) && today.slice(0, 7) === R.ym ? today : R.ym + '-01';
      scrollToDay(target, true);
    }
    mem.view = { key: R.key, ym: R.ym };
    // ab 7.52: Sprung aus „Überstunden & Urlaube“ (#/planer?m=…&d=JJJJ-MM-TT&fs=<Mitarbeiter>) – Tag und Person
    // markieren und hinscrollen; danach d/fs aus der Adresse nehmen, damit späteres Neuzeichnen nicht erneut springt.
    if (/^\d{4}-\d{2}-\d{2}$/.test(ctx.params.d || '') && dayIndex(ctx.params.d) >= 0) {
      const iso = ctx.params.d, si = rows.findIndex((r) => r.id === ctx.params.fs), s = Math.max(0, si);
      mem.jump = { iso, sid: si >= 0 ? rows[si].id : '' };   // ab 7.65: bleibt markiert bis zum nächsten Klick
      markJump(); armJumpClear();
      if (rows.length) {
        mem.focus = { sid: rows[s].id, iso };
        markFocus();
        jumpTo(iso);
        if (si >= 0) {
          // eine eingeklappte Gruppe (Fahrer/Sonstige) für das Ziel aufklappen
          if (cur.trs[si]?.classList.contains('fold')) foldToggle(rows[si].roleId);
          setFocus({ s, d: dayIndex(iso) }, true);
          const td = tdAt({ s, d: dayIndex(iso) });
          if (td) { td.classList.remove('pl-jump'); void td.offsetWidth; td.classList.add('pl-jump'); }
        }
      }
      try {
        const [path, q = ''] = location.hash.split('?');
        const sp = new URLSearchParams(q); sp.delete('d'); sp.delete('fs');
        history.replaceState(null, '', path + (sp.toString() ? '?' + sp : ''));
      } catch { /* egal */ }
    }
    if (mem.refocus) { mem.refocus = false; wrap.focus({ preventScroll: true }); }
    cur.renderMs = Math.round(performance.now() - t0);
    wrap.dataset.renderMs = cur.renderMs;
  },
};

// ---------- Ab 7.59: Urlaubsanträge aus dem Urlaubskalender (Personalkalender) unter dem Planer ----------
// Daten und Fenster kommen vom Hauptprogramm (KCHEF.vacReqs / vacOpen): dieselben Listen, dieselbe Reihenfolge („Sortieren“ ist dieselbe
// Einstellung wie in der Urlaubsplanung) und DASSELBE Fenster zum Genehmigen, Ablehnen, Zurücknehmen, Löschen und für die E-Mail.
// Hier werden nur Texte angezeigt (h() mit Text, nie HTML). Ändert sich etwas (auch durch einen anderen PC), zeichnet sich nur dieses Feld neu.
function vacHost() { try { const k = window.parent !== window ? window.parent.KCHEF : null; return k && typeof k.vacReqs === 'function' ? k : null; } catch { return null; } }
let vacTimer = null;
function vacQuery(R) { return { who: mem.vacWho, from: mem.vacRange === 'view' ? R.days[0] : '', to: mem.vacRange === 'view' ? R.days[R.days.length - 1] : '' }; }
function buildVacPanel(ctx, R, state) {
  const host = vacHost(); if (!host) return null;
  let d = null; try { d = host.vacReqs(vacQuery(R)); } catch (e) { console.warn('Urlaubsanträge', e); }
  if (!d) return null;
  const cnt = h('span.plv-cnt');
  const body = h('div.plv-body');
  const box = h('details.card.pl-vac', { open: mem.vacOpen || null, ontoggle: (e) => { mem.vacOpen = e.currentTarget.open; } },
    h('summary', h('span.plv-title', '🏖️ Urlaubsanträge aus dem Urlaubskalender'), cnt, h('span.plv-arr', { 'aria-hidden': 'true' }, '▾')),
    body);
  const draw = (x) => {
    d = x; cnt.replaceChildren();
    if (d.openN) cnt.append(h('span.plv-n.plv-n-new', { title: 'Noch nicht angesehen' }, `${d.openN} neu`));
    if (d.seenN) cnt.append(h('span.plv-n', { title: 'Angesehen, noch nicht entschieden' }, `${d.seenN} angesehen`));
    if (!d.openN && !d.seenN) cnt.append(h('span.plv-n.plv-n-none', 'nichts offen'));
    body.replaceChildren(vacFilterBar(ctx, R, d), ...d.sections.map(([k, title, list]) => vacSection(ctx, state, k, title, list, d)));
    box.dataset.rev = d.rev;
  };
  draw(d);
  // Neu zeichnen, wenn sich die Anträge ändern (Entscheidung im Fenster, anderer PC, Reihenfolge)
  clearInterval(vacTimer);
  vacTimer = setInterval(() => {
    if (!box.isConnected) { clearInterval(vacTimer); vacTimer = null; return; }
    try { if (host.vacRev() !== box.dataset.rev) { const x = host.vacReqs(vacQuery(R)); if (x) draw(x); } } catch { /* Hauptprogramm gerade nicht bereit */ }
  }, 1500);
  box._redraw = () => { try { const x = host.vacReqs(vacQuery(R)); if (x) draw(x); } catch { /* egal */ } };
  return box;
}
function vacFilterBar(ctx, R, d) {
  const host = vacHost(), redraw = (el) => el.closest('.pl-vac')?._redraw();
  const sortSel = h('select.input.plv-sort', { 'aria-label': 'Sortieren / nur bestimmte zeigen', onchange: (e) => { host.vacSort(e.target.value); redraw(e.target); } },
    d.sorts.map(([v, t]) => h('option', { value: v, selected: v === d.sort || null }, t)));
  const names = d.names.includes(mem.vacWho) || !mem.vacWho ? d.names : [...d.names, mem.vacWho];
  const whoSel = h('select.input.plv-who', { 'aria-label': 'Mitarbeiter', onchange: (e) => { mem.vacWho = e.target.value; redraw(e.target); } },
    h('option', { value: '' }, '👥 Alle Mitarbeiter'), names.map((n) => h('option', { value: n, selected: n === mem.vacWho || null }, '👤 Nur ' + n)));
  const rangeSel = h('select.input.plv-range', { 'aria-label': 'Zeitraum', onchange: (e) => { mem.vacRange = e.target.value; redraw(e.target); } },
    h('option', { value: '' }, '📅 Alle Zeiträume'), h('option', { value: 'view', selected: mem.vacRange === 'view' || null }, '📅 Nur ' + R.title));
  const k = d.sort, on = mem.vacWho || mem.vacRange || k === 'imp' || k === 'under';
  return h('div.plv-filt',
    h('div.plv-frow', h('label', 'Sortieren / nur bestimmte zeigen', sortSel), h('label', 'Mitarbeiter', whoSel), h('label', 'Zeitraum', rangeSel)),
    h('div.plv-hint', (d.sorts.find((x) => x[0] === k) || [])[2] || ''),
    on ? h('div.plv-on', '🔎 Gefiltert – andere Anträge sind ausgeblendet. ',
      h('button.btn.btn-small.btn-ghost.plv-reset', { onclick: (e) => { mem.vacWho = ''; mem.vacRange = ''; host.vacSort('prio'); redraw(e.currentTarget); } }, 'Alle zeigen')) : null,
    h('div.plv-help', 'Klick auf einen Antrag öffnet ihn – genau wie in der Urlaubsplanung: alle oder einzelne Tage genehmigen, ablehnen, „Angesehen“, zurücknehmen, löschen und danach eine E-Mail an den Mitarbeiter. Offene Anträge verbundener Mitarbeiter stehen im Planer zusätzlich als „?“.'));
}
function vacSection(ctx, state, k, title, list, d) {
  const rows = list.map((r) => vacRow(ctx, state, r));
  const filt = mem.vacWho || mem.vacRange || d.sort === 'imp' || d.sort === 'under';
  const empty = h('div.plv-empty', filt ? 'Keine passenden Anträge.' : k === 'neu' ? 'Keine neuen Anträge.' : 'Keine.');
  if (k === 'old') return h('details.plv-sec.plv-old', { dataset: { sec: k } }, h('summary', h('h3', `${title} (${list.length})`)), rows.length ? rows : empty);
  return h('div.plv-sec', { dataset: { sec: k } }, h('h3', `${title} (${list.length})`), rows.length ? rows : empty);
}
function vacStaffOf(state, name) {
  const n = String(name || '').trim().toLowerCase();
  return state.staff.find((s) => String(s.shared || '').trim().toLowerCase() === n) || state.staff.find((s) => String(s.name || '').trim().toLowerCase() === n) || null;
}
function vacRow(ctx, state, r) {
  const host = vacHost(), st = vacStaffOf(state, r.who);
  const open = () => host.vacOpen(r.id);
  return h('div.plv-row.s-' + r.st + (r.imp ? '.plv-imp' : ''), { dataset: { id: r.id }, role: 'button', tabindex: '0', title: 'Zum Öffnen klicken (genehmigen, ablehnen, E-Mail …)',
    onclick: (e) => { if (!e.target.closest('.plv-jump')) open(); }, onkeydown: (e) => { if ((e.key === 'Enter' || e.key === ' ') && e.target === e.currentTarget) { e.preventDefault(); open(); } } },
    h('div.plv-l1', h('b', r.who), r.short ? h('span.plv-sd', ` (${r.short})`) : null, h('span.plv-k', ` · ${r.ic} ${r.kn} · ${r.range} · ${r.days}${r.swap ? ' · 🔄 aus Schichttausch' : ''}${r.fromChef ? ' · 👔 im Planer eingetragen' : ''}`)),
    h('div.plv-l2', h('span.plv-st.st-' + r.st, r.stTxt),
      r.under ? h('span.plv-under', { title: `An diesen Tagen ${r.underIs ? 'ist' : 'wäre'} die Mindestbesetzung unterschritten` }, `⚠️ Unterbesetzt an ${r.under} Tag${r.under === 1 ? '' : 'en'}`) : null,
      r.prio ? h('span.plv-prio', r.prio) : null,
      st ? h('button.btn.btn-small.btn-ghost.plv-jump', { title: 'Im Planer zu diesem Urlaub springen', onclick: () => { ctx.setParams({ m: r.from.slice(0, 7), mode: '', d: r.from, fs: st.id }); if (Number(r.from.slice(0, 4)) !== ctx.year) ctx.setYear(Number(r.from.slice(0, 4))); } }, '📅 Im Planer zeigen') : null),
    r.made ? h('div.plv-made', r.made) : null);
}

// ---------- Ab 7.58: Zoom des Rasters (je PC gemerkt) ----------
// 'fit' = im Monat genau so klein, dass der ganze Monat ohne Scrollen hineinpasst (höchstens 100 %, mindestens 55 %),
// sonst eine feste Stufe. Gezoomt wird das ganze Raster (.pl-wrap) über CSS zoom – Scrollen, Ziehen und Klicken rechnen darin weiter richtig.
const PLZ_KEY = 'kalchef_pl_zoom';
export const PLZ_STEPS = [0.55, 0.65, 0.75, 0.85, 1, 1.15, 1.3, 1.5, 1.75, 2];
export function plZoomPref() { try { const v = localStorage.getItem(PLZ_KEY); if (v === null || v === 'fit') return 'fit'; const n = Number(v); return PLZ_STEPS.includes(n) ? n : 'fit'; } catch { return 'fit'; } }
function plZoomSave(v) { try { localStorage.setItem(PLZ_KEY, String(v)); } catch { /* egal */ } }
function plZoomCalc(wrap, mode) {
  const pref = plZoomPref();
  if (pref !== 'fit') return pref;
  if (mode !== 'month') return 1;
  const tb = wrap.querySelector('table'); if (!tb) return 1;
  const old = wrap.style.zoom; wrap.style.zoom = '1';
  const need = tb.offsetWidth + 2, have = wrap.clientWidth;
  wrap.style.zoom = old;
  if (!need || !have) return 1;
  return Math.max(0.55, Math.min(1, Math.floor((have / need) * 100) / 100));
}
function plZoomApply() {
  const w = cur?.wrap; if (!w || !w.isConnected) return;
  const z = plZoomCalc(w, cur.R.mode);
  w.style.zoom = String(z); w.style.setProperty('--plz', String(z)); w.dataset.zoom = String(z);
  const fit = plZoomPref() === 'fit';
  const lab = cur.root?.querySelector('.pl-zoom-val'); if (lab) lab.textContent = Math.round(z * 100) + ' %';
  cur.root?.querySelector('.pl-zoom-fit')?.setAttribute('aria-pressed', String(fit));
}
function plZoomStep(dir) {
  const w = cur?.wrap; if (!w) return;
  const z = Number(w.dataset.zoom) || 1;
  let i = PLZ_STEPS.findIndex((x) => x >= z - 0.001); if (i < 0) i = PLZ_STEPS.length - 1;
  if (dir > 0) i = PLZ_STEPS[i] > z + 0.001 ? i : i + 1; else i = PLZ_STEPS[i] < z - 0.001 ? i : i - 1;
  i = Math.max(0, Math.min(PLZ_STEPS.length - 1, i));
  plZoomSave(PLZ_STEPS[i]); plZoomApply();
}
function plZoomFit() { plZoomSave('fit'); plZoomApply(); }
let plZoomResizeOn = false;
function plZoomListen() {
  if (plZoomResizeOn) return; plZoomResizeOn = true;
  let t = null;
  window.addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => { if (plZoomPref() === 'fit') plZoomApply(); }, 120); });
}

// ---------- Tabelle (als HTML-Text) ----------
function buildTable(state, R, rows, groups, meta, showAbs, F) {
  const n = meta.length;
  const compact = R.mode !== 'month';
  const dayW = R.mode === 'year' ? 22 : R.mode === 'quarter' ? 26 : 0;
  const nameW = compact ? 150 : 180;
  const out = [];
  const minW = nameW + n * (dayW || 30);
  out.push(`<table class="pl-table pl-${R.mode}" style="${dayW ? `width:${minW}px` : `width:100%;min-width:${minW}px`}">`);
  out.push('<colgroup>', `<col style="width:${nameW}px">`);
  for (let i = 0; i < n; i++) out.push(dayW ? `<col style="width:${dayW}px">` : '<col>');
  out.push('</colgroup>');

  // ----- Kopf -----
  out.push('<thead>');
  if (compact) {
    out.push('<tr class="r-mon"><th class="name corner"></th>');
    let i = 0;
    while (i < n) {
      const m = meta[i].iso.slice(0, 7);
      let j = i;
      while (j < n && meta[j].iso.slice(0, 7) === m) j++;
      out.push(`<th class="mon" colspan="${j - i}" data-ym="${m}" title="${D.MONTHS[Number(m.slice(5)) - 1]} öffnen">${D.MONTHS[Number(m.slice(5)) - 1]}</th>`);
      i = j;
    }
    out.push('</tr>');
  }
  // Ampel
  out.push('<tr class="r-amp"><th class="name corner" title="Gesamtstatus der Besetzung je Tag">Ampel</th>');
  for (let i = 0; i < n; i++) {
    const m = meta[i];
    const st = m.sd.status;
    const risk = m.sd.riskIfApproved;
    out.push(`<td class="ah${m.cls}"${m.nds ? ` style="${m.nds}"` : ''} data-i="${i}" title="${esc(D.fmt(m.iso, { weekday: true }) + ': ' + E.STATUS_LABEL[st] + (risk ? ' – ⚠ knapp, wenn offene Urlaubsanfragen genehmigt werden' : ''))}"><i class="amp amp-${st}${risk ? ' risk' : ''}"></i></td>`);
  }
  out.push('</tr>');
  // Ereignisse
  out.push('<tr class="r-ev"><th class="name corner">Ereignisse</th>');
  for (let i = 0; i < n; i++) {
    const m = meta[i];
    const items = [];
    for (const x of m.legal) items.push(['ho', 'Feiertag: ' + x.name]);
    for (const x of m.custom) items.push(['cu', x.name]);
    for (const e of m.events) items.push(['ev', 'Termin: ' + (e.time ? e.time + ' ' : '') + e.title]);
    for (const b of m.birthdays) items.push(['bd', '🎂 ' + b.name + (b.age ? ` (${b.age})` : '')]);
    for (const d of m.duties) items.push(['du', 'Notdienst: ' + dutyNames(state, d)]);
    if (m.note) items.push(['dn', '📝 ' + m.note]);
    const max = compact ? 2 : 4;
    const dots = items.filter(([k]) => k !== 'dn');
    const marks = dots.slice(0, max).map(([k]) => `<i class="mk mk-${k}"></i>`).join('') + (dots.length > max ? `<i class="mk-more">+</i>` : '');
    const tip = items.length ? D.fmt(m.iso, { weekday: true }) + '\n' + items.map((x) => x[1]).join('\n') : '';
    out.push(`<td class="eh${m.cls}"${m.nds ? ` style="${m.nds}"` : ''} data-i="${i}"${tip ? ` title="${esc(tip)}"` : ''}>${marks}</td>`);
  }
  out.push('</tr>');
  // Tagesinfo (Zeile entfällt, wenn der Filter „Tagesinfos“ aus ist)
  if (F.note) {
    out.push('<tr class="r-dn"><th class="name corner" title="Tagesinfo: kurze Notiz zum Tag – Feld anklicken zum Schreiben">Info</th>');
    for (let i = 0; i < n; i++) {
      const m = meta[i];
      const note = m.note;
      const tip = note ? `📝 Tagesinfo · ${D.fmt(m.iso, { weekday: true })}\n${note}\n(Klicken zum Bearbeiten)` : `Tagesinfo für ${D.fmt(m.iso, { weekday: true })} schreiben (klicken)`;
      out.push(`<td class="nh${m.cls}${note ? ' hdn' : ''}"${m.nds ? ` style="${m.nds}"` : ''} data-i="${i}" title="${esc(tip)}">${note ? (compact ? '<span class="dn dn-i">i</span>' : `<span class="dn">${esc(note)}</span>`) : ''}</td>`);
    }
    out.push('</tr>');
  }
  // KW
  out.push('<tr class="r-kw"><th class="name corner">KW</th>');
  for (let i = 0; i < n; i++) {
    const m = meta[i];
    const show = m.wd === 0;
    out.push(`<td class="kh${m.cls}"${m.nds ? ` style="${m.nds}"` : ''}>${show ? `<span>${compact ? '' : 'KW '}${String(D.isoWeek(m.iso)).padStart(2, '0')}</span>` : ''}</td>`);
  }
  out.push('</tr>');
  // Datum
  out.push('<tr class="r-date"><th class="name corner">Datum</th>');
  for (let i = 0; i < n; i++) {
    const m = meta[i];
    let cls = m.cls;
    const tip = [D.fmt(m.iso, { long: true })];
    if (m.school) { cls += ' sf'; tip.push('Schulferien: ' + (m.school.name || '')); }
    if (m.duties.length) { cls += ' nd'; for (const d of m.duties) tip.push('Notdienst: ' + dutyNames(state, d)); }
    if (m.note) tip.push('📝 ' + m.note);
    tip.push('(Anklicken markiert die Spalte – noch einmal klicken: aus)');
    out.push(`<td class="dh${cls}"${m.nds ? ` style="${m.nds}"` : ''} data-i="${i}" title="${esc(tip.join('\n'))}">${Number(m.iso.slice(8))}</td>`);
  }
  out.push('</tr>');
  // Wochentag
  out.push('<tr class="r-wd"><th class="name corner">Tag</th>');
  for (let i = 0; i < n; i++) {
    const m = meta[i];
    out.push(`<td class="wh${m.cls}${m.school ? ' sf' : ''}"${m.nds ? ` style="${m.nds}"` : ''} data-i="${i}" title="Anklicken markiert die Spalte">${D.WEEKDAYS_SHORT[m.wd]}</td>`);
  }
  const range = R.mode === 'month' ? 'im Monat' : R.mode === 'quarter' ? 'im Quartal' : 'im Jahr';
  out.push('</tr>');   // ab 7.59: Spalten U / K / Ü entfernt (Wunsch des Nutzers) – mehr Platz für die Tage
  out.push('</thead>');

  // ----- Personen -----
  out.push('<tbody>');
  let si = 0;
  const first = R.days[0], lastD = R.days.at(-1);
  const markById = new Map(markColors(state).map((m) => [m.id, m]));
  const folded = foldGet();
  for (const g of groups) {
    const gi = groups.indexOf(g), mv = g.role.id && groups.length > 1
      ? `<span class="grp-mv">${gi > 0 ? `<button type="button" class="grp-up" data-mv="-1" data-role="${esc(g.role.id)}" title="Gruppe „${esc(g.role.name)}“ im Planer eine Stelle nach oben" aria-label="${esc(g.role.name)} nach oben">▲</button>` : ''}${gi < groups.length - 1 && groups[gi + 1].role.id ? `<button type="button" class="grp-dn" data-mv="1" data-role="${esc(g.role.id)}" title="Gruppe „${esc(g.role.name)}“ im Planer eine Stelle nach unten" aria-label="${esc(g.role.name)} nach unten">▼</button>` : ''}</span>` : '';
    // ab 7.65: Fahrer und Sonstige einklappbar; bei den Fahrern je Tag eine Warnung, wenn eine Fahrt nicht ersetzt ist
    const canFold = FOLDABLE.has(g.role.id), isFold = canFold && folded.has(g.role.id);
    const tog = canFold ? `<button type="button" class="grp-tog" data-role="${esc(g.role.id)}" aria-expanded="${isFold ? 'false' : 'true'}" title="${esc(g.role.name)} ${isFold ? 'aufklappen (Namen zeigen)' : 'einklappen (Namen ausblenden)'}" aria-label="${esc(g.role.name)} ${isFold ? 'aufklappen' : 'einklappen'}">${isFold ? '▸' : '▾'}</button>` : '';
    let fill = `<td class="grp-fill" colspan="${n}"></td>`;
    if (g.role.id === 'fahrer') {
      const cells = [];
      for (let i = 0; i < n; i++) {
        const gap = driverGap(state, g.members, meta[i].iso);
        if (!gap) { cells.push(`<td class="grp-day${meta[i].cls.includes(' td') ? ' td' : ''}" data-i="${i}"></td>`); continue; }
        const HN = { vm: 'Vormittag', nm: 'Nachmittag' };
        const tip = [`🚗 ${D.fmt(meta[i].iso, { weekday: true })}: Fahrt nicht ersetzt!`, ...gap.halves.map((x) => `${HN[x.h]}: ${x.da} von ${x.plan} ${x.plan === 1 ? 'Fahrer' : 'Fahrern'} da – fehlt: ${x.miss.map((m) => `${shortName(m.st)} (${m.why})`).join(', ')}${x.extra.length ? ` · springt ein: ${x.extra.map(shortName).join(', ')}` : ''}`), 'Ein anderer Fahrer kann die Fahrt übernehmen: in seiner Zeile „Arbeitet“ eintragen.'];
        const lbl = gap.halves.length === 2 ? '!' : gap.halves[0].h === 'vm' ? 'V' : 'N';
        cells.push(`<td class="grp-day drv-gap" data-i="${i}" data-gap="${gap.halves.map((x) => x.h).join(' ')}" title="${esc(tip.join('\n'))}"><span class="drv-w">🚗${lbl}</span></td>`);
      }
      fill = cells.join('');
    }
    out.push(`<tr class="grp${isFold ? ' folded' : ''}" data-role="${esc(g.role.id)}"><th class="name grp-name"${g.role.color ? ` style="--rc:${esc(g.role.color)}"` : ''}>${tog}${esc(g.role.name)} <small>${g.members.length}</small>${mv}</th>${fill}</tr>`);
    for (const st of g.members) {
      const nm = st.name || '(ohne Name)';
      const ent = E.entriesOf(state, st.id);   // ab 7.46 inkl. Urlaub aus dem Urlaubskalender
      let sv = 0, sk = 0, so = 0;
      const sub = [st.short && st.short !== nm ? st.short : '', st.active === false ? 'ausgeschieden' : '', st.endDate && st.endDate >= first && st.endDate <= lastD ? 'bis ' + D.fmt(st.endDate, { short: true }) : '', st.startDate && st.startDate >= first && st.startDate <= lastD ? 'ab ' + D.fmt(st.startDate, { short: true }) : ''].filter(Boolean).join(' · ');
      out.push(`<tr class="srow${isFold ? ' fold' : ''}" data-role="${esc(g.role.id)}" data-s="${si}" data-name=""${esc((nm + ' ' + (st.short || '')).toLowerCase())}"><th class="name pn" title="${esc(nm + ' – anklicken markiert die Zeile (noch einmal klicken: aus). 👤 öffnet die Mitarbeiter-Daten.')}">${st.color ? `<i class="pdot" style="background:${esc(st.color)}"></i>` : ''}<span class="pn-t">${esc(nm)}</span>${sub ? `<small>${esc(sub)}</small>` : ''}<button type="button" class="pn-open" title="${esc(nm)} – Mitarbeiter-Daten öffnen" aria-label="${esc(nm)} – Mitarbeiter-Daten öffnen">👤</button></th>`);
      for (let i = 0; i < n; i++) {
        const m = meta[i];
        const iso = m.iso;
        const ds = E.dayStatus(state, st, iso);
        const e = ent[iso];
        let cls = 'c' + m.cls;
        let style = '';
        let inner = '';
        const tip = [`${nm} · ${D.fmt(iso, { weekday: true })}`];
        const employed = E.isEmployed(st, iso);
        if (!employed) { cls += ' out'; tip.push('nicht beschäftigt'); }
        const def = ds.codeDef;
        const hideCode = !!ds.code && (isAbsCode(def) ? !F.abs : def?.work ? !F.shift : false);
        if (hideCode) {
          // Nur ausgeblendet (Filter) – Zelle neutral, Kürzel bleibt gespeichert und zählt weiter zur Besetzung
          cls += ' fh';
          tip.push((def?.label || 'Kürzel ' + ds.code) + ' (per Filter ausgeblendet)');
          if (def?.vacation && !def.request) sv += def.vacation;
          if (def?.sick) sk += def.sick;
        } else if (ds.code) {
          if (def) style = `background:${def.color};color:${def.text || '#000'}`;
          // ab 7.65: Terminname (z. B. „bwl“) steht statt des Kürzels in der Zelle
          inner = e?.title ? `<span class="cd ct">${esc(e.title)}</span>` : `<span class="cd">${esc(ds.code)}</span>`;
          cls += ' has';
          if (e?.title) tip.push('🔤 Terminname: ' + e.title);
          tip.push((def?.label || 'Kürzel ' + ds.code) + (ds.planned ? ` (Plan: ${ds.planned})` : ''));
          if (ds.entry?.shared) { cls += ' shv'; tip.push('🏖️ aus dem Urlaubskalender (ändern oder löschen hier fragt, ob es auch im Urlaubskalender geändert werden soll)'); }
          if (def?.request) cls += ' rq';
          if (def?.vacation && !def.request) sv += def.vacation;
          if (def?.sick) sk += def.sick;
        } else if (ds.planned && F.shift) {
          inner = e?.title ? `<span class="pl ct">${esc(e.title)}</span>` : `<span class="pl">${esc(ds.planned)}</span>`;
          tip.push('Plan: ' + (E.getCode(state, ds.planned)?.label || ds.planned));
          if (e?.title) tip.push('🔤 Terminname: ' + e.title);
        } else if (e?.title) {
          inner = `<span class="pl ct">${esc(e.title)}</span>`;
          tip.push('🔤 Terminname: ' + e.title);
        }
        const hrs = Number(e?.hours) || 0;
        if (hrs) {
          so = Math.round((so + hrs) * 10000) / 10000;
          inner += `<b class="hr ${hrs > 0 ? 'pos' : 'neg'}">${compact ? (hrs > 0 ? '+' : '−') : fmtHours(hrs)}</b>`;
          tip.push(`${hrs > 0 ? 'Überstunden' : 'Minusstunden'}: ${formatDuration(hrs, { signed: true })}`);
        }
        if (e?.note) { inner += '<i class="nt"></i>'; tip.push('Notiz: ' + e.note); }
        const mk = e?.mark && F.mark ? markById.get(e.mark) : null;
        if (mk) {
          cls += ' mkd';
          style += (style ? ';' : '') + `--mk:${esc(mk.color)}`;
          inner += '<i class="mkc"></i>';
          tip.push('🏷 Markierung: ' + (mk.label || mk.id));
        }
        if (e?.pharmacyId && cur.ctx.multiPharmacy) { const ph = E.getPharmacy(state, e.pharmacyId); if (ph) tip.push('Einsatz: ' + ph.name); }
        if (m.dutyStaff.has(st.id)) {
          cls += ' dt';
          if (st.id === m.dApo) cls += ' nda';   // ab 7.62: Zelle des Notdienst-Apothekers ganz in seiner Farbe
          tip.push(st.id === m.dApo ? '🚑 Notdienst (Apotheker)' : '🚑 Notdienst');
          if (ds.codeDef?.absent && !ds.request) { cls += ' conf'; tip.push('⚠ Notdienst eingeteilt, aber abwesend!'); }
        }
        if (m.nds) style = m.nds + (style ? ';' + style : '');
        out.push(`<td class="${cls}"${style ? ` style="${style}"` : ''} title="${esc(tip.join('\n'))}">${inner}</td>`);
      }
      out.push('</tr>');
      si++;
    }
  }
  out.push('</tbody>');

  // ----- Besetzung -----
  out.push('<tfoot>');
  out.push(`<tr class="grp bs-head"><th class="name grp-name">Besetzung <small>${showAbs ? 'Ist/Soll' : 'Ist − Soll'}</small></th><td class="grp-fill" colspan="${n}"></td></tr>`);
  for (const [mid, label] of STAFFING_ROWS) {
    const def = METRICS.find((x) => x.id === mid);
    let under = 0;
    out.push(`<tr class="bs" data-m="${mid}"><th class="name bs-name" title="${esc(def?.label || label)} – Farbe: auch PTA/PKA und Apotheker zählen">${label}</th>`);
    for (let i = 0; i < n; i++) {
      const m = meta[i];
      const x = m.sd.metrics[mid];
      // schlimmster Wert des Halbtags (gesamt, PTA/PKA, Apotheker)
      let st = x?.status || 'none';
      const parts = [];
      for (const k of HALF_METRICS[mid]) {
        const y = m.sd.metrics[k];
        if (!y || y.soll === null || y.status === 'none' || y.status === 'closed') continue;
        if ((E.STATUS_ORDER[y.status] ?? 0) > (E.STATUS_ORDER[st] ?? 0)) st = y.status;
        const d = METRICS.find((z) => z.id === k);
        parts.push(`${d?.label || k}: Ist ${y.ist} / Soll ${y.soll} → ${E.STATUS_LABEL[y.status]}`);
      }
      if (m.sd.closed) st = 'closed';
      let txt = '';
      if (x && x.status !== 'none' && x.status !== 'closed') {
        txt = showAbs && !compact ? `${x.ist}/${x.soll}` : x.diff > 0 ? '+' + x.diff : x.diff < 0 ? '−' + Math.abs(x.diff) : '0';
        if (st === 'under') under++;
      }
      const tip = parts.length && !m.sd.closed ? `${D.fmt(m.iso, { weekday: true })} · ${label}\n${parts.join('\n')}` : `${D.fmt(m.iso, { weekday: true })}: ${E.STATUS_LABEL[st]}`;
      out.push(`<td class="bc status-${st}${m.cls.includes(' td') ? ' td' : ''}${m.cls.includes(' mo') ? ' mo' : ''}" data-i="${i}" title="${esc(tip)}">${txt}</td>`);
    }
    out.push('</tr>');
  }
  // Da gesamt: Personen, die an dem Tag arbeiten (zählen zur Besetzung)
  out.push(`<tr class="bs bs-da" data-m="da"><th class="name bs-name" title="Wie viele Personen an dem Tag da sind (Apotheker, PTA, PKA – wer zur Besetzung zählt), egal ob vormittags, nachmittags oder ganztags">Da gesamt</th>`);
  for (let i = 0; i < n; i++) {
    const m = meta[i];
    const pt = presentTotal(state, m.sd);
    const off = m.sd.closed || (!pt.total && (m.wd === 6 || m.legal.length));
    const names = pt.people.map((p) => p.short || p.name).join(', ');
    const tip = off ? `${D.fmt(m.iso, { weekday: true })}: geschlossen` : `${D.fmt(m.iso, { weekday: true })} · ${pt.total} ${pt.total === 1 ? 'Person' : 'Personen'} da\nVormittag ${pt.vm} · Nachmittag ${pt.nm}${names ? '\n' + names : ''}`;
    out.push(`<td class="bc bda${off ? ' status-closed' : ''}${m.cls.includes(' td') ? ' td' : ''}${m.cls.includes(' mo') ? ' mo' : ''}" data-i="${i}" title="${esc(tip)}">${off ? '' : pt.total}</td>`);
  }
  out.push(`</tr>`);
  out.push('</tfoot></table>');
  return out.join('');
}

function dutyNames(state, d) {
  const t = (state.settings.dutyTypes || []).find((x) => x.id === d.typeId);
  const names = [d.apoId, d.ptaId, d.driverId].map((id) => id && E.getStaff(state, id)).filter(Boolean).map((s) => s.name || s.short);
  const ph = state.pharmacies.length > 1 ? E.getPharmacy(state, d.pharmacyId)?.short : '';
  return [names.join(', ') || 'noch niemand eingeteilt', t?.label, ph].filter(Boolean).join(' · ');
}

// ---------- Werkzeugleiste ----------
function buildPrintHead(ctx, R) {
  const ph = ctx.pharmacyId === 'all' ? ctx.state.pharmacies.filter((p) => p.active !== false).map((p) => p.name).join(' / ') : E.getPharmacy(ctx.state, ctx.pharmacyId)?.name;
  return h('div.print-only.pl-print-head', h('strong', 'Dienstplan ' + R.title), h('span', ph || ''), h('small', 'Stand: ' + D.fmt(D.today())));
}

function buildToolbar(ctx, R, state, meta) {
  const under = meta.filter((m) => m.sd.status === 'under');
  const risk = meta.filter((m) => m.sd.riskIfApproved && m.sd.status !== 'under');
  const monthSel = select(D.MONTHS.map((mn, i) => ({ value: `${R.y}-${String(i + 1).padStart(2, '0')}`, label: `${mn} ${R.y}` })), R.ym,
    { 'aria-label': 'Monat wählen', class: 'input-compact pl-month', onchange: (e) => { mem.view.ym = null; setMonth(ctx, e.target.value); } });
  const roleSel = select([{ value: '', label: 'Alle Rollen' }, ...state.roles.map((r) => ({ value: r.id, label: r.name }))], ctx.params.role || '',
    { 'aria-label': 'Nach Rolle filtern', class: 'input-compact', onchange: (e) => ctx.setParams({ role: e.target.value }) });
  const search = input({ type: 'search', class: 'input-compact pl-search', placeholder: 'Name suchen …', value: mem.q, 'aria-label': 'Name suchen', oninput: (e) => { mem.q = e.target.value; applySearch(); } });
  const inactive = checkbox('Ausgeschiedene zeigen', ctx.params.all === '1', { onchange: (e) => ctx.setParams({ all: e.target.checked ? '1' : '' }) });
  const skip = checkbox('Bei Urlaub/Krank freie Tage überspringen', mem.skip, { onchange: (e) => { mem.skip = e.target.checked; } });
  skip.el.classList.add('pl-skip');
  skip.el.title = 'Wenn Sie mehrere Tage markieren und z. B. „u“ wählen, bekommen nur Tage einen Eintrag, an denen die Person laut Wochenplan arbeitet (keine Sonntage, keine Feiertage).';
  const svSel = select([{ value: '', label: 'Besetzung: Differenz' }, { value: 'abs', label: 'Besetzung: Ist/Soll' }], ctx.params.sv || '',
    { 'aria-label': 'Anzeige der Besetzung', class: 'input-compact', onchange: (e) => ctx.setParams({ sv: e.target.value }) });

  const nav = h('div.pl-nav',
    h('button.icon-btn', { 'aria-label': 'Zurück', title: 'Zurück (←)', onclick: () => goMonth(ctx, R, -1) }, '‹'),
    monthSel,
    h('button.icon-btn', { 'aria-label': 'Weiter', title: 'Weiter (→)', onclick: () => goMonth(ctx, R, 1) }, '›'),
    h('button.btn.btn-small', { onclick: () => { mem.view.ym = null; mem.scroll[R.key] = null; setMonth(ctx, D.today().slice(0, 7)); }, title: 'Zum heutigen Monat' }, 'Heute'),
    h('div.btn-group', MODES.map(([m, label]) => h('button.btn.btn-small', { 'aria-pressed': String(R.mode === m), onclick: () => ctx.setParams({ mode: m === 'month' ? '' : m }) }, label))));

  const chips = h('div.pl-chips',
    under.length ? h('button.status-badge.status-under.pl-chip', { title: 'Zum ersten unterbesetzten Tag springen', onclick: () => jumpTo(under[0].iso) }, `${under.length} ${under.length === 1 ? 'Tag' : 'Tage'} unterbesetzt`)
      : h('span.status-badge.status-over', 'Keine Unterbesetzung'),
    risk.length ? h('button.status-badge.status-relaxed.pl-chip', { title: 'Wird knapp, wenn offene Urlaubsanfragen genehmigt werden – zum ersten Tag springen', onclick: () => jumpTo(risk[0].iso) }, `⚠ ${risk.length} knapp bei Genehmigung`) : null);

  const zoom = h('div.btn-group.pl-zoom', { role: 'group', 'aria-label': 'Zoom' },
    h('button.btn.btn-small.pl-zoom-out', { title: 'Kleiner (Strg + Mausrad)', 'aria-label': 'Kleiner', onclick: () => plZoomStep(-1) }, '−'),
    h('span.btn.btn-small.pl-zoom-val', { title: 'Zoom des Planers' }, '100 %'),
    h('button.btn.btn-small.pl-zoom-in', { title: 'Größer – zum genauen Ansehen (Strg + Mausrad)', 'aria-label': 'Größer', onclick: () => plZoomStep(1) }, '+'),
    h('button.btn.btn-small.pl-zoom-fit', { title: 'Den ganzen Monat ohne Scrollen zeigen', 'aria-pressed': String(plZoomPref() === 'fit'), onclick: () => plZoomFit() }, '↔ Ganzer Monat'));
  // ab 7.62 (Wunsch des Nutzers): Rückgängig / Wiederholen wie in Excel – deutlich im Planer (auch Strg+Z / Strg+Y)
  const st = ctx.store, cu = st.canUndo(), cr = st.canRedo();
  const undo = h('div.btn-group.pl-undo', { role: 'group', 'aria-label': 'Rückgängig und Wiederholen' },
    h('button.btn.btn-small.pl-undo-b', { disabled: !cu || null, title: cu ? `Rückgängig: ${st.undoLabel()} (Strg+Z)` : 'Nichts rückgängig zu machen', 'aria-label': 'Rückgängig', onclick: () => st.undo() }, '↶ Rückgängig'),
    h('button.btn.btn-small.pl-redo-b', { disabled: !cr || null, title: cr ? `Wiederholen: ${st.redoLabel()} (Strg+Y)` : 'Nichts zu wiederholen', 'aria-label': 'Wiederholen', onclick: () => st.redo() }, '↷ Wiederholen'));
  const tools = h('div.pl-tools', undo, zoom,
    h('button.btn.btn-small', { 'aria-pressed': String(mem.legend), onclick: (e) => { mem.legend = !mem.legend; e.currentTarget.setAttribute('aria-pressed', String(mem.legend)); cur.root.querySelector('.pl-legend')?.classList.toggle('hidden', !mem.legend); } }, 'Legende'),
    h('button.btn.btn-small.pl-paint-toggle', { 'aria-pressed': String(mem.paintOn), title: 'Malmodus: Kürzel wählen, dann Tage anklicken oder überstreichen', onclick: (e) => togglePaint(e.currentTarget) }, '🖌 Malmodus'),
    h('button.btn.btn-small', { title: 'Drucken (A4 quer)', onclick: () => window.print() }, '🖨 Drucken'));

  return h('div.pl-toolbar',
    h('div.pl-titlebar', h('h1', 'Arbeitsplaner'), chips),
    // ab 7.67 (Wunsch des Nutzers): groß und deutlich, welcher Monat gerade angezeigt wird
    h('div.pl-bigmon', { role: 'group', 'aria-label': 'Angezeigter Zeitraum' },
      h('button.pl-bm-b', { type: 'button', 'aria-label': 'Zurück', title: 'Zurück (Bild ↑)', onclick: () => goMonth(ctx, R, -1) }, '‹'),
      h('span.pl-title', { 'aria-live': 'polite' }, R.title),
      h('button.pl-bm-b', { type: 'button', 'aria-label': 'Weiter', title: 'Weiter (Bild ↓)', onclick: () => goMonth(ctx, R, 1) }, '›')),
    h('div.pl-bar', nav, h('div.grow'), tools),
    h('div.pl-bar.pl-filters', roleSel, search, svSel, inactive.el, skip.el));
}

// Filter-/Legendenleiste (gleiche Optik wie im Kalender: Checkbox + Farbfeld + Text, rechts Personenfilter)
function buildFilterBar(ctx, state, F, p, owner) {
  const toggle = (id, on) => {
    const off = FILTERS.filter((f) => (f.id === id ? !on : !F[f.id])).map((f) => f.id);
    ctx.setParams({ aus: off.join(',') });
  };
  // Markierungen: Farbkreis aus den 6 Markierungsfarben der Einstellungen
  const mc = markColors(state).map((m) => m.color).filter(Boolean);
  const markSw = mc.length ? `background:conic-gradient(${mc.map((c, i) => `${c} ${(i * 100 / mc.length).toFixed(2)}% ${((i + 1) * 100 / mc.length).toFixed(2)}%`).join(',')})` : '';
  const people = E.staffList(state, { pharmacyId: ctx.pharmacyId, includeInactive: ctx.params.all === '1' });
  if (p && !people.some((s) => s.id === p)) { const extra = E.getStaff(state, p); if (extra) people.push(extra); }
  return h('div.cal-filters.pl-cf', { role: 'group', 'aria-label': 'Anzeige-Filter' },
    FILTERS.map((f) => h('label.check.cal-filter', { title: f.tip + (F[f.id] ? ' – ausblenden' : ' – einblenden') },
      h('input', { type: 'checkbox', checked: F[f.id], dataset: { f: f.id }, onchange: (e) => toggle(f.id, e.target.checked) }),
      h('i.cal-sw.' + f.sw, { 'aria-hidden': 'true', ...(f.id === 'mark' && markSw ? { style: markSw } : {}) }), h('span', f.label))),
    h('span.grow'),
    owner ? h('button.btn.btn-small.pl-mine' + (p === owner.id ? '.active' : ''), {
      'aria-pressed': String(p === owner.id), title: 'Nur Ihre eigene Zeile, Ihre Dienste und Termine zeigen',
      onclick: () => ctx.setParams({ p: p === owner.id ? '' : owner.id }),
    }, 'Nur meine') : null,
    select([{ value: '', label: 'Alle Personen' }, ...people.map((s) => ({ value: s.id, label: (s.name || s.short || '?') + (s.isOwner ? ' (ich)' : '') }))], p,
      { class: 'input-compact cal-personsel pl-personsel', 'aria-label': 'Person', onchange: (e) => ctx.setParams({ p: e.target.value }) }));
}

function buildPalette(state) {
  const pal = h('div.pl-palette' + (mem.paintOn ? '' : '.hidden'), { role: 'toolbar', 'aria-label': 'Malmodus – Kürzel wählen' },
    h('span.pl-pal-label', 'Malen mit:'),
    state.codes.map((c) => h('button.pl-pal-code', {
      type: 'button', title: c.label, dataset: { code: c.id }, 'aria-pressed': String(mem.paintCode === c.id),
      style: { background: c.color, color: c.text || '#000' },
      onclick: () => setPaintCode(c.id),
    }, h('b', c.id), h('span', c.label))),
    h('button.pl-pal-code.pl-eraser', { type: 'button', dataset: { code: '' }, 'aria-pressed': String(mem.paintCode === ''), title: 'Radiergummi: Kürzel löschen (Plan gilt wieder) – Markierungen bleiben', onclick: () => setPaintCode('') }, '⌫ Radiergummi'),
    h('span.pl-pal-sep'),
    h('span.pl-pal-label', 'Markieren:'),
    markColors(state).map((m, i) => h('button.pl-pal-mark', {
      type: 'button', title: `Markierung „${m.label || i + 1}“ malen (Umschalt+${i + 1})`, dataset: { mark: m.id }, 'aria-pressed': String(mem.paintMark === m.id),
      style: `--mk:${m.color}`, onclick: () => setPaintMark(m.id),
    }, h('i.mark-dot'), h('span', m.label || String(i + 1)))),
    h('button.pl-pal-mark.pl-mark-eraser', { type: 'button', dataset: { mark: '' }, 'aria-pressed': String(mem.paintMark === ''), title: 'Markierungen entfernen (Kürzel bleiben)', onclick: () => setPaintMark('') }, '✕ Markierung weg'),
    h('button.btn.btn-small.btn-ghost', { onclick: () => togglePaint(cur.root.querySelector('.pl-paint-toggle')) }, 'Malmodus beenden'));
  return pal;
}

function togglePaint(btn) {
  mem.paintOn = !mem.paintOn;
  if (!mem.paintOn) { mem.paintCode = null; mem.paintMark = null; }
  btn?.setAttribute('aria-pressed', String(mem.paintOn));
  cur.root.querySelector('.pl-palette')?.classList.toggle('hidden', !mem.paintOn);
  cur.root.querySelector('.planner-view')?.classList.toggle('painting', mem.paintOn);
  if (mem.paintOn && mem.paintCode === null && mem.paintMark === null) toast('Malmodus: Wählen Sie oben ein Kürzel oder eine Markierung und streichen Sie dann über die Tage.', { timeout: 3000 });
}
function setPaintCode(code) {
  mem.paintCode = code;
  mem.paintMark = null;
  syncPalette();
}
function setPaintMark(mark) {
  mem.paintMark = mark;
  mem.paintCode = null;
  syncPalette();
}
function syncPalette() {
  for (const b of cur.root.querySelectorAll('.pl-pal-code')) b.setAttribute('aria-pressed', String(b.dataset.code === mem.paintCode));
  for (const b of cur.root.querySelectorAll('.pl-pal-mark')) b.setAttribute('aria-pressed', String(b.dataset.mark === mem.paintMark));
}

function buildLegend(state) {
  const sw = (cls, label) => h('span.lg-item', h('i.lg-sw.' + cls.replace(/ /g, '.')), label);
  return h('div.pl-legend.card' + (mem.legend ? '' : '.hidden'),
    h('div.lg-block', h('h3', 'Kürzel'), h('div.lg-codes',
      state.codes.map((c) => h('span.lg-item', codeChip(state, c.id, { small: true }), c.label)),
      h('span.lg-item', h('span.code-chip.code-small.code-planned', 't'), 'gestrichelt = laut Wochenplan'))),
    h('div.lg-block', h('h3', 'Tage'), h('div.lg-codes',
      sw('lg-su', 'Sonntag'), sw('lg-ho', 'Feiertag'), sw('lg-cu', 'Brauchtum'), sw('lg-td', 'Heute'), sw('lg-wk', 'Aktuelle Woche'),
      sw('lg-sf', 'Schulferien'), sw('lg-nd', 'Notdienst'), sw('lg-out', 'nicht beschäftigt'), sw('lg-dn', 'Tagesinfo (Zeile „Info“)'))),
    h('div.lg-block', h('h3', 'Markierungen (Person + Tag)'), h('div.lg-codes',
      markColors(state).map((m, i) => h('span.lg-item', h('i.lg-sw.lg-mark', { style: `--mk:${m.color}` }), `${m.label || 'Markierung ' + (i + 1)}`, h('kbd.lg-kbd', '⇧' + (i + 1)))),
      h('span.lg-item', h('kbd.lg-kbd', '⇧0'), 'Markierung entfernen'))),
    h('div.lg-block', h('h3', 'Ereignisse'), h('div.lg-codes',
      sw('mk mk-ho', 'Feiertag'), sw('mk mk-cu', 'Brauchtum'), sw('mk mk-ev', 'Termin'), sw('mk mk-bd', 'Geburtstag'), sw('mk mk-du', 'Notdienst'))),
    h('div.lg-block', h('h3', 'Besetzung'), h('div.lg-codes',
      statusBadge('under', 'rot = zu wenig'), statusBadge('relaxed', 'orange = zu wenig, in Ferien erlaubt'),
      statusBadge('ok', 'gelb = genau besetzt (kein Puffer)'), statusBadge('over', 'grün = Puffer'), statusBadge('none', 'grau = kein Bedarf / geschlossen'),
      h('span.lg-item', h('i.amp.amp-ok.risk.lg-amp'), '⚠ knapp, wenn offene Anfragen genehmigt werden'))),
    h('div.lg-block', h('h3', 'In der Zelle'), h('div.lg-codes',
      h('span.lg-item', h('b.lg-hr.pos', '+1,5'), 'Überstunden'), h('span.lg-item', h('b.lg-hr.neg', '−2'), 'Minusstunden'),
      h('span.lg-item', h('i.lg-note'), 'Notiz zu Person & Tag (Maus darauf)'), h('span.lg-item', h('i.lg-sw.lg-dt'), 'hat Notdienst'))),
    h('div.lg-block', h('h3', 'Bedienung'), h('p.lg-help',
      'Doppelklick auf ein Feld öffnet das Fenster „✏️ Eintrag bearbeiten“ (ein Klick markiert nur): Terminname, Schnellauswahl (Urlaub, Krank, Fortbildung, Frei, Urlaubsanfrage), Arbeitet (V / N / ganzer Tag, auch außerplanmäßig), Fehlt (V / N / ganzer Tag), weitere Kürzel, Über-/Minusstunden, Notiz und Markierung – eingetragen wird erst mit „💾 Speichern“, danach leuchtet das Feld kurz grün auf. ',
      'Maus gedrückt halten und ziehen: mehrere Tage/Personen markieren – Doppelklick in die Markierung öffnet das Fenster für alle (zusätzlich „Aufräumen“: alle Markierungen / Stunden / Notizen / Terminnamen / alles löschen; der Wochenplan bleibt). ',
      'Tastatur: Pfeile bewegen, Buchstabe setzt Kürzel sofort (u, k, uv …; bei Mehrfach-Markierung in alle), Ziffer oder + öffnet das Fenster mit Überstunden, − mit Minusstunden, Entf löscht das Kürzel (Stunden und Notiz bleiben), Enter öffnet das Fenster. ',
      'Gruppen (z. B. Fahrer) verschieben: ▲ ▼ rechts in der Gruppenzeile. ',
      'Umschalt+1…6 setzt eine Markierung, Umschalt+0 entfernt sie. Bild ↑/↓ wechselt den Monat. ',
      'Zeile „Info“ oder Datum anklicken: Tagesinfo schreiben. Farben und Namen der Markierungen: Einstellungen.')));
}

// ---------- Unter dem Raster: Monatsnotiz + Ereignisse ----------
function buildBelow(ctx, R, state, F, evVisible, pf) {
  const key = R.ym;
  // ab 7.67: Monatsnotiz wie in Word (fett, Farbe, Textmarker, Listen) mit Verweisen auf Felder/Tage (ui/month-note.js)
  const ta = richNote({ state, store: ctx.store, ym: key, placeholder: 'Wichtige Informationen / Termine für diesen Monat (z. B. Inventur, Urlaubssperre, Besprechungen) …',
    onRef: (r) => gotoRef(r) });
  ta.classList.add('pl-note');
  const nf = mem.noteFocus;
  if (nf && nf.ym === key) { mem.noteFocus = null; setTimeout(() => { ta.scrollIntoView({ block: 'center' }); flashRef(ta, nf.iso, nf.sid); if (nf.end) focusEnd(ta.mnEd); }, 60); }
  const first = key + '-01';
  const n = D.daysInMonth(R.y, R.m0);
  // Monatsliste unter denselben Filtern wie das Raster
  const items = E.upcoming(state, first, n).filter((x) => (x.type === 'holiday' ? F.hol
    : x.type === 'birthday' ? F.bday
      : x.type === 'event' ? evVisible(x.item)
        : x.type === 'duty' ? F.duty && (!pf || [x.item.apoId, x.item.ptaId, x.item.driverId].includes(pf))
          : true));
  if (F.note) {
    for (const iso of D.range(first, D.addDays(first, n - 1))) {
      const note = state.dayNotes?.[iso];
      if (note) items.push({ iso, type: 'daynote', title: note });
    }
  }
  const dnFirst = (x) => (x.type === 'daynote' ? 0 : 1);
  items.sort((a, b) => (a.iso < b.iso ? -1 : a.iso > b.iso ? 1 : dnFirst(a) - dnFirst(b)));
  const icon = { holiday: '🎉', birthday: '🎂', event: '📌', duty: '🌙', daynote: '📝' };
  return h('div.pl-below',
    h('div.card.pl-note-card', h('h3', `📝 Monatsnotiz ${D.MONTHS[R.m0]} ${R.y}`), ta, h('small', 'Wird beim Verlassen des Feldes gespeichert und mitgedruckt. Verweis einfügen: Doppelklick auf ein Feld → „📝 In Monatsnotiz verweisen“ (ganzer Tag: Zeile „Info“ anklicken). Klick auf 📍 springt zur Stelle im Planer.')),
    h('div.card.pl-month-list', h('h3', `Im ${D.MONTHS[R.m0]}`),
      items.length ? h('ul', items.map((x) => h('li.pl-ml-' + x.type, x.type === 'daynote' ? {
        tabindex: '0', role: 'button', title: 'Tagesinfo bearbeiten',
        onclick: (e) => editDayNote(state, ctx.store, x.iso, e.currentTarget),
        onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); editDayNote(state, ctx.store, x.iso, e.currentTarget); } },
      } : {},
        h('span.pl-ml-date', D.fmt(x.iso, { short: true })), h('span', icon[x.type] || '•', ' ',
          x.type === 'duty' ? 'Notdienst: ' + dutyNames(state, x.item) : x.type === 'event' && x.item.time ? `${x.item.time} ${x.title}` : x.title))))
        : h('p.muted', 'Keine Feiertage, Termine, Geburtstage, Notdienste oder Tagesinfos.')));
}

// ---------- Suche / Fokus / Scroll ----------
function applySearch() {
  if (!cur?.wrap) return;
  const q = mem.q.trim().toLowerCase();
  const folded = foldGet();   // ab 7.65: eingeklappte Gruppen (bei einer Suche werden Treffer trotzdem gezeigt)
  for (const tr of cur.trs) { tr.classList.toggle('hidden', !!q && !tr.dataset.name.includes(q)); tr.classList.toggle('fold', !q && folded.has(tr.dataset.role)); }
  for (const g of cur.wrap.querySelectorAll('tbody tr.grp[data-role]')) {
    const f = !q && folded.has(g.dataset.role); g.classList.toggle('folded', f);
    const b = g.querySelector('.grp-tog'); if (b) { b.textContent = f ? '▸' : '▾'; b.setAttribute('aria-expanded', String(!f)); const nm = g.querySelector('.grp-name')?.childNodes[1]?.textContent?.trim() || ''; b.title = `${nm} ${f ? 'aufklappen (Namen zeigen)' : 'einklappen (Namen ausblenden)'}`; }
  }
  for (const g of cur.wrap.querySelectorAll('tbody tr.grp')) {
    let el = g.nextElementSibling, any = false;
    while (el && el.classList.contains('srow')) { if (!el.classList.contains('hidden')) any = true; el = el.nextElementSibling; }
    g.classList.toggle('hidden', !any);
  }
}

function dayIndex(iso) { return cur.meta.findIndex((m) => m.iso === iso); }

function scrollToDay(iso, leftAlign = false) {
  const i = dayIndex(iso);
  if (i < 0 || !cur.wrap) return;
  const cell = cur.wrap.querySelector('tr.r-date')?.cells[i + 1];
  if (!cell) return;
  const nameW = cur.wrap.querySelector('tr.r-date th')?.offsetWidth || 150;
  const x = cell.offsetLeft - nameW - (leftAlign ? 4 * cell.offsetWidth : (cur.wrap.clientWidth - nameW) / 2);
  cur.wrap.scrollLeft = Math.max(0, x);
}

function jumpTo(iso) {
  scrollToDay(iso);
  const i = dayIndex(iso);
  const cells = [cur.wrap.querySelector('tr.r-amp')?.cells[i + 1], cur.wrap.querySelector('tr.r-date')?.cells[i + 1]].filter(Boolean);
  for (const c of cells) { c.classList.remove('flash'); void c.offsetWidth; c.classList.add('flash'); }
  cur.wrap.scrollIntoView({ block: 'nearest' });
}

function cellPos(td) {
  if (!td || !cur?.wrap?.contains(td) || !td.classList.contains('c')) return null;
  const tr = td.parentElement;
  const s = Number(tr.dataset.s);
  const d = td.cellIndex - 1;
  if (!(s >= 0) || d < 0 || d >= cur.meta.length) return null;
  return { s, d };
}
function tdAt(p) { return cur.trs[p.s]?.cells[p.d + 1] || null; }
function posToCell(p) { return { st: cur.rows[p.s], iso: cur.meta[p.d].iso, td: tdAt(p) }; }

/** ab 7.62: Fadenkreuz – markierte Zeile (Klasse xr am tr) und Spalte (Klasse xc an jeder Zelle des Tages) */
function markCross() {
  if (!cur?.wrap) return;
  for (const el of cur.wrap.querySelectorAll('.xr, .xc, .xx')) el.classList.remove('xr', 'xc', 'xx');
  const s = mem.cross.sid ? cur.rows.findIndex((r) => r.id === mem.cross.sid) : -1;
  const d = mem.cross.iso ? dayIndex(mem.cross.iso) : -1;
  if (s >= 0) cur.trs[s]?.classList.add('xr');
  if (d >= 0) {
    for (const tr of cur.wrap.querySelectorAll('tr')) {
      if (tr.classList.contains('r-mon') || tr.classList.contains('grp')) continue;
      const c = tr.cells[d + 1]; if (c) c.classList.add('xc');
    }
    if (s >= 0) cur.trs[s]?.cells[d + 1]?.classList.add('xx');
  }
  cur.wrap.classList.toggle('crossing', s >= 0 || d >= 0);
}

/**
 * ab 7.65 (Wunsch des Nutzers): Sprung in den Planer (von überall, #/planer?d=JJJJ-MM-TT[&fs=Mitarbeiter]) – der Tag ist markiert wie eine
 * angeklickte Spalte, eine bestimmte Zelle zusätzlich. Verschwindet beim nächsten Klick irgendwo (mem.jump).
 */
// ---------- ab 7.67: Verweise zwischen Planer und Monatsnotiz ----------
/** 📝 an Feldern/Tagen, auf die eine Monatsnotiz verweist (alle Monate des angezeigten Zeitraums) */
function markRefs() {
  if (!cur?.wrap) return;
  for (const el of cur.wrap.querySelectorAll('.mnr')) el.remove();
  for (const el of cur.wrap.querySelectorAll('.has-ref')) el.classList.remove('has-ref');
  const yms = [...new Set(cur.meta.map((m) => m.iso.slice(0, 7)))];
  const dateRow = cur.wrap.querySelector('tr.r-date');
  for (const ym of yms) {
    for (const r of noteRefs(cur.state, ym)) {
      const d = dayIndex(r.iso); if (d < 0) continue;
      let td;
      if (r.sid) { const s = cur.rows.findIndex((x) => x.id === r.sid); if (s < 0) continue; td = cur.trs[s]?.cells[d + 1]; }
      else td = dateRow?.cells[d + 1];
      if (!td || td.querySelector('.mnr')) continue;
      td.classList.add('has-ref');
      td.append(h('span.mnr', { dataset: { d: r.iso, s: r.sid }, title: `Verweis in der Monatsnotiz ${monthName(ym)}: ${r.label.replace(/^📍\s*/, '')} – klicken zum Ansehen`, 'aria-label': 'Verweis in der Monatsnotiz ansehen' }, '📝'));
    }
  }
}
/** Verweis auf ein Feld (st) bzw. einen ganzen Tag (st = null) in die Monatsnotiz des Tages einfügen und dorthin springen */
function addRef(iso, st) {
  if (!cur) return;
  const { ctx } = cur, ym = iso.slice(0, 7);
  const sid = st?.id || '', other = ym !== cur.R.ym;
  mem.noteFocus = { ym, iso, sid, end: true };   // vor dem Speichern setzen: das Neuzeichnen danach benutzt ihn
  const isNew = insertRef(ctx.store, ctx.store.get?.() || cur.state, ym, iso, st);
  toast(isNew ? `Verweis in die Monatsnotiz ${monthName(ym)} eingefügt – schreiben Sie Ihren Text dahinter.` : 'Diesen Verweis gibt es in der Monatsnotiz schon.', { type: isNew ? 'success' : 'info', timeout: 3500 });
  if (!isNew) mem.noteFocus = { ym, iso, sid, end: false };
  if (other) ctx.setParams({ m: ym, mode: '' });
  else if (!isNew) { mem.noteFocus = null; const box = cur.root.querySelector('.pl-note'); if (box) { box.scrollIntoView({ block: 'center' }); flashRef(box, iso, sid); } }
}
/** 📝 im Planer angeklickt → Monatsnotiz zeigen und den Verweis gelb hervorheben */
function showRef(iso, sid) {
  if (!cur) return;
  const ym = iso.slice(0, 7);
  if (ym === cur.R.ym) { const box = cur.root.querySelector('.pl-note'); if (box) { box.scrollIntoView({ block: 'center', behavior: 'smooth' }); flashRef(box, iso, sid); } return; }
  mem.noteFocus = { ym, iso, sid, end: false };
  cur.ctx.setParams({ m: ym, mode: '' });
}
/** 📍 in der Monatsnotiz angeklickt → im Planer zu Tag (und Feld) springen und markieren */
function gotoRef(r) {
  if (!cur) return;
  const ym = r.iso.slice(0, 7);
  cur.ctx.setParams(ym === cur.R.ym || dayIndex(r.iso) >= 0 ? { d: r.iso, fs: r.sid || '' } : { m: ym, mode: '', d: r.iso, fs: r.sid || '' });
}

function markJump() {
  if (!cur?.wrap) return;
  for (const el of cur.wrap.querySelectorAll('.jc, .jx')) el.classList.remove('jc', 'jx');
  const j = mem.jump; if (!j) return;
  const d = dayIndex(j.iso); if (d < 0) return;
  for (const tr of cur.wrap.querySelectorAll('tr')) {
    if (tr.classList.contains('r-mon')) continue;
    const c = tr.classList.contains('grp') ? null : tr.cells[d + 1]; if (c) c.classList.add('jc');
  }
  if (j.sid) { const s = cur.rows.findIndex((r) => r.id === j.sid); if (s >= 0) cur.trs[s]?.cells[d + 1]?.classList.add('jx'); }
}
/** ab 7.66 (Wunsch des Nutzers): gerade gespeicherte Felder leuchten kurz sanft grün auf (auch über ein Neuzeichnen hinweg) */
const SAVED_MS = 1500;
function flashSaved(targets) {
  mem.saved = { keys: new Set(targets.map((t) => t.st.id + '|' + t.iso)), at: Date.now() };
  setTimeout(() => { if (mem.saved && Date.now() - mem.saved.at >= SAVED_MS - 50) { mem.saved = null; markSaved(); } }, SAVED_MS + 30);
}
function markSaved() {
  if (!cur?.wrap) return;
  for (const el of cur.wrap.querySelectorAll('td.pl-saved')) { el.classList.remove('pl-saved'); el.style.removeProperty('animation-delay'); }
  const f = mem.saved; if (!f) return;
  const gone = Date.now() - f.at; if (gone >= SAVED_MS) { mem.saved = null; return; }
  cur.rows.forEach((st, s) => {
    cur.meta.forEach((m, d) => {
      if (!f.keys.has(st.id + '|' + m.iso)) return;
      const td = cur.trs[s]?.cells[d + 1]; if (!td) return;
      td.style.animationDelay = `-${gone}ms`; td.classList.add('pl-saved');
    });
  });
}
function armJumpClear() {
  if (jumpArmed) return;
  jumpArmed = true;
  const fn = (e) => {
    if (e.target?.closest?.('.modal-backdrop, .popover')) return;   // Fenster über dem Planer: Markierung bleibt
    document.removeEventListener('pointerdown', fn, true); jumpArmed = false;
    mem.jump = null; markJump();
  };
  setTimeout(() => document.addEventListener('pointerdown', fn, true), 300);
}

function markFocus() {
  cur.wrap.querySelector('td.kf')?.classList.remove('kf');
  const p = focusPos(false);
  if (p) tdAt(p)?.classList.add('kf');
}
function focusPos(fallback = true) {
  if (mem.focus) {
    const s = cur.rows.findIndex((r) => r.id === mem.focus.sid);
    const d = dayIndex(mem.focus.iso);
    if (s >= 0 && d >= 0) return { s, d };
  }
  if (!fallback || !cur.rows.length) return null;
  const t = dayIndex(D.today());
  return { s: 0, d: t >= 0 ? t : 0 };
}
function setFocus(p, scroll = false) {
  mem.focus = { sid: cur.rows[p.s].id, iso: cur.meta[p.d].iso };
  markFocus();
  if (scroll) {
    const td = tdAt(p);
    if (!td) return;
    // sichtbar halten trotz fester Kopfzeilen/erster Spalte
    const w = cur.wrap, nameW = w.querySelector('tr.r-date th')?.offsetWidth || 150;
    const sumW = 0, headH = w.querySelector('thead')?.offsetHeight || 0;
    if (td.offsetLeft - w.scrollLeft < nameW) w.scrollLeft = td.offsetLeft - nameW;
    else if (td.offsetLeft + td.offsetWidth - w.scrollLeft > w.clientWidth - sumW) w.scrollLeft = td.offsetLeft + td.offsetWidth - w.clientWidth + sumW;
    if (td.offsetTop - w.scrollTop < headH) w.scrollTop = td.offsetTop - headH;
    else if (td.offsetTop + td.offsetHeight - w.scrollTop > w.clientHeight) w.scrollTop = td.offsetTop + td.offsetHeight - w.clientHeight;
  }
}

// ---------- Auswahl ----------
function rectCells(a, b) {
  const out = [];
  const s0 = Math.min(a.s, b.s), s1 = Math.max(a.s, b.s), d0 = Math.min(a.d, b.d), d1 = Math.max(a.d, b.d);
  for (let s = s0; s <= s1; s++) {
    if (cur.trs[s]?.classList.contains('hidden') || cur.trs[s]?.classList.contains('fold')) continue;
    for (let d = d0; d <= d1; d++) out.push(posToCell({ s, d }));
  }
  return out;
}
function clearSel() { for (const td of selCells) td.classList.remove('sel'); selCells = []; }
function showSel(cells) {
  clearSel();
  for (const c of cells) if (c.td) { c.td.classList.add('sel'); selCells.push(c.td); }
}
function armSelClear() {
  const fn = (e) => {
    if (e.target.closest?.('.popover') || e.target.closest?.('.modal-backdrop')) return;
    document.removeEventListener('pointerdown', fn, true);
    clearSel();
  };
  setTimeout(() => document.addEventListener('pointerdown', fn, true), 0);
}

function onPointerDown(e) {
  lastPointer = e.pointerType || 'mouse';
  if (e.button !== 0) return;
  const p = cellPos(e.target.closest('td'));
  if (!p) return;
  if (lastPointer === 'touch' && !mem.paintOn) return; // Touch: Tippen = click, Wischen = scrollen
  e.preventDefault();
  closePopover();
  cur.wrap.focus({ preventScroll: true });
  // ab 7.66: Klick in eine Mehrfach-Markierung behält sie (damit der Doppelklick sie öffnen kann); erst Ziehen markiert neu
  const td = e.target.closest('td');
  const keep = !mem.paintOn && selCells.length > 1 && selCells.includes(td);
  drag = { a: p, b: p, keep };
  setFocus(p);
  if (!keep) showSel(rectCells(p, p));
}
function onPointerMove(e) {
  if (!drag) return;
  const el = document.elementFromPoint(e.clientX, e.clientY);
  const p = cellPos(el?.closest?.('td'));
  // automatisch weiterscrollen am Rand
  const r = cur.wrap.getBoundingClientRect();
  if (e.clientX > r.right - 30) cur.wrap.scrollLeft += 18;
  else if (e.clientX < r.left + 180 && cur.wrap.scrollLeft > 0) cur.wrap.scrollLeft -= 18;
  if (!p || (p.s === drag.b.s && p.d === drag.b.d)) return;
  drag.b = p; drag.keep = false;
  showSel(rectCells(drag.a, drag.b));
}
function onPointerUp() {
  if (!drag || !cur) return;
  const d = drag;
  drag = null;
  if (d.keep) return;   // Klick in die Markierung: bleibt markiert
  const cells = rectCells(d.a, d.b);
  if (!cells.length) { clearSel(); return; }
  if (mem.paintOn) {
    if (mem.paintMark !== null) { applyMark(cells, mem.paintMark); return; }
    if (mem.paintCode === null) { clearSel(); toast('Bitte zuerst oben ein Kürzel, eine Markierung oder den Radiergummi wählen.', { type: 'warn' }); return; }
    applyCode(cells, mem.paintCode);
    return;
  }
  // ab 7.66 (Wunsch des Nutzers): ein Klick markiert nur – das Fenster öffnet ein Doppelklick (oder Enter)
  if (cells.length > 1) toast(`${cells.length} Felder markiert – Doppelklick in die Markierung (oder Enter) öffnet das Fenster, ein Buchstabe trägt das Kürzel in alle ein.`, { timeout: 4000 });
}
function onDblClick(e) {
  if (mem.paintOn || !cur) return;
  const td = e.target.closest('td');
  const p = cellPos(td);
  if (!p) return;
  e.preventDefault();
  const sel = selCells.length > 1 && selCells.includes(td) ? selCells.map((x) => cellPos(x)).filter(Boolean).map(posToCell) : null;
  setFocus(p);
  if (sel) { openPicker(sel, td); return; }
  const c = posToCell(p); showSel([c]); openPicker([c], c.td);
}
/** markierte Felder (Mehrfach-Markierung) oder nur das Feld mit dem Fokus */
function selOr(cell) {
  return selCells.length > 1 ? selCells.map((td) => cellPos(td)).filter(Boolean).map(posToCell) : [cell];
}

function onClick(e) {
  const t = e.target;
  const ref = t.closest('.mnr');   // ab 7.67: 📝 am Feld/Tag → Stelle in der Monatsnotiz
  if (ref) { e.preventDefault(); showRef(ref.dataset.d, ref.dataset.s || ''); return; }
  // ab 7.60: Gruppe im Planer nach oben/unten
  const gm = t.closest('.grp-mv button');
  if (gm) { moveGroup(gm.dataset.role, Number(gm.dataset.mv)); return; }
  const gt = t.closest('.grp-tog');
  if (gt) { foldToggle(gt.dataset.role); return; }
  const gd = t.closest('td.drv-gap');
  if (gd) { const i = Number(gd.dataset.i); if (cur.meta[i]) driverPopover(gd, cur.meta[i].iso, gd.closest('tr')?.dataset.role); return; }
  // Name: 👤 -> Mitarbeiter-Daten; sonst Zeile markieren (ab 7.62)
  const pn = t.closest('th.pn');
  if (pn) {
    const st = cur.rows[Number(pn.parentElement.dataset.s)]; if (!st) return;
    if (t.closest('.pn-open')) { cur.ctx.nav('personal', { id: st.id }); return; }
    mem.cross.sid = mem.cross.sid === st.id ? '' : st.id; markCross(); return;
  }
  // Datum / Wochentag: Spalte markieren (ab 7.62)
  const dh = t.closest('td.dh, td.wh');
  if (dh) { const m = cur.meta[Number(dh.dataset.i)]; if (m) { mem.cross.iso = mem.cross.iso === m.iso ? '' : m.iso; markCross(); } return; }
  const mon = t.closest('th.mon');
  if (mon) { cur.ctx.setParams({ m: mon.dataset.ym, mode: '' }); return; }
  const dn = t.closest('td.nh');
  if (dn) { const i = Number(dn.dataset.i); if (cur.meta[i]) editDayNote(cur.state, cur.ctx.store, cur.meta[i].iso, dn, { onRef: () => addRef(cur.meta[i].iso, null) }); return; }
  const evc = t.closest('td.eh');   // ab 7.65: Ereignisse des Tages als Liste
  if (evc) { const i = Number(evc.dataset.i); if (cur.meta[i]) eventsPopover(evc, i); return; }
  const info = t.closest('td.ah, td.bc');
  if (info) { const i = Number(info.dataset.i); if (cur.meta[i]) dayPopover(info, cur.meta[i].iso); return; }
  // Touch: Tippen auf eine Zelle
  if (lastPointer === 'touch' && !mem.paintOn) {
    const p = cellPos(t.closest('td'));
    if (p) { setFocus(p); const c = posToCell(p); showSel([c]); }   // ab 7.66: Doppeltippen öffnet das Fenster
  }
}

/** ab 7.65 (Wunsch des Nutzers): Was sind die Ereignisse? – Liste mit Erklärung der Punkte; Termine lassen sich öffnen */
function eventsPopover(anchor, i) {
  const { state, ctx } = cur;
  const m = cur.meta[i], iso = m.iso;
  const sec = (k, title, items) => items.length ? h('div.pl-evsec', { dataset: { k } }, h('div.pl-evh', h('i.mk.mk-' + k), ' ', title), h('ul', items)) : null;
  const parts = [
    sec('ho', 'Feiertag', m.legal.map((x) => h('li', x.name))),
    sec('cu', 'Besonderer Tag / Brauchtum', m.custom.map((x) => h('li', x.name))),
    sec('ev', 'Termine', m.events.map((e) => h('li', h('button.pl-evopen', { type: 'button', title: 'Termin öffnen', onclick: () => { closePopover(); openEventDialog(ctx, e, { date: iso }); } },
      (e.time ? e.time + (e.endTime ? '–' + e.endTime : '') + ' ' : 'ganztägig · ') + (e.title || 'Termin'))))),
    sec('bd', 'Geburtstage', m.birthdays.map((b) => h('li', '🎂 ' + b.name + (b.age ? ` (${b.age})` : '')))),
    sec('du', 'Notdienst', m.duties.map((d) => h('li', '🌙 ' + dutyNames(state, d)))),
    m.school ? h('div.pl-evsec', { dataset: { k: 'sf' } }, h('div.pl-evh', '🏫 Schulferien'), h('ul', h('li', m.school.name || 'Schulferien'))) : null,
    m.note ? h('div.pl-evsec', { dataset: { k: 'dn' } }, h('div.pl-evh', '📝 Tagesinfo'), h('ul', h('li', m.note))) : null,
  ].filter(Boolean);
  popover(anchor, h('div.pl-ev-pop',
    h('div.pl-evtitle', '📌 Ereignisse · ', D.fmt(iso, { weekday: true })),
    parts.length ? parts : h('p.muted', 'An diesem Tag gibt es keine Ereignisse.'),
    h('p.pl-evleg.muted', 'Die Punkte in der Zeile „Ereignisse“: ', h('i.mk.mk-ho'), ' Feiertag ', h('i.mk.mk-cu'), ' besonderer Tag ', h('i.mk.mk-ev'), ' Termin ', h('i.mk.mk-bd'), ' Geburtstag ', h('i.mk.mk-du'), ' Notdienst'),
    h('div.pl-evfoot',
      h('button.btn.btn-small', { type: 'button', onclick: () => { closePopover(); openEventDialog(ctx, null, { date: iso }); } }, '＋ Termin an diesem Tag'),
      h('button.btn.btn-small.btn-ghost', { type: 'button', onclick: () => { closePopover(); dayPopover(anchor, iso); } }, 'Ganzen Tag ansehen'))));
}

/** ab 7.65: Fahrer-Warnung anklicken – wer fehlt, wer springt ein */
function driverPopover(anchor, iso, roleId) {
  const { state } = cur;
  const drivers = cur.rows.filter((st) => st.roleId === roleId);
  const gap = driverGap(state, drivers, iso);
  if (!gap) return;
  const HN = { vm: 'Vormittag', nm: 'Nachmittag' };
  popover(anchor, h('div.pl-drv-pop',
    h('div.pl-evtitle', '🚗 Fahrt nicht ersetzt · ', D.fmt(iso, { weekday: true })),
    gap.halves.map((x) => h('div.pl-evsec', h('div.pl-evh', `${HN[x.h]}: ${x.da} von ${x.plan} ${x.plan === 1 ? 'Fahrer' : 'Fahrern'} da`),
      h('ul', x.miss.map((mm) => h('li', `Fehlt: ${mm.st.name || mm.st.short} (${mm.why})`)), x.extra.map((st) => h('li', `Springt ein: ${st.name || st.short}`))))),
    h('p.muted', 'Damit die Fahrt nicht ausfällt: Bei einem anderen Fahrer an diesem Tag „💼 Arbeitet“ (Vormittag/Nachmittag) eintragen. Dann verschwindet die Warnung.')));
}

function dayPopover(anchor, iso) {
  const { state } = cur;
  const info = E.dayInfo(state, iso);
  const extra = [];
  for (const d of info.duties) extra.push(h('p.pl-pop-duty', '🌙 Notdienst: ', dutyNames(state, d)));
  for (const b of info.birthdays) if (b.wishes) extra.push(h('p.muted', `🎁 ${b.name}: ${b.wishes}`));
  popover(anchor, h('div.pl-day-pop', dayDetails(state, iso, cur.pid, { onEditNote: () => editDayNote(state, cur.ctx.store, iso, anchor, { onRef: () => addRef(iso, null) }) }), extra));
}

// ---------- Picker / Bearbeiten ----------
function reposition(pop, anchor) {
  const r = anchor.getBoundingClientRect();
  const pw = pop.offsetWidth, ph = pop.offsetHeight;
  let left = r.left, top = r.bottom + 6;
  if (left + pw > innerWidth - 8) left = innerWidth - pw - 8;
  if (left < 8) left = 8;
  if (top + ph > innerHeight - 8) top = Math.max(8, r.top - ph - 6);
  pop.style.left = left + 'px';
  pop.style.top = top + 'px';
}

function openPicker(cells, anchor, { focus = null, initial = null } = {}) {
  // ab 7.60: großes Eintrage-Fenster (Wunsch des Nutzers) statt der kleinen Kürzel-Liste
  if (!cells.length) return;
  const { state, ctx } = cur;
  const multi = cells.length > 1;
  let title, sub;
  if (multi) {
    const persons = new Set(cells.map((c) => c.st.id)).size;
    const days = new Set(cells.map((c) => c.iso)).size;
    title = `${cells.length} Felder markiert`;
    sub = `${persons} ${persons === 1 ? 'Person' : 'Personen'}, ${days} ${days === 1 ? 'Tag' : 'Tage'}`;
  } else {
    const c = cells[0];
    const ds = E.dayStatus(state, c.st, c.iso);
    title = c.st.name || c.st.short;
    sub = D.fmt(c.iso, { weekday: true }) + (ds.planned ? ` · Plan: ${ds.planned}` : ' · laut Plan frei') + (!E.isEmployed(c.st, c.iso) ? ' · ⚠ an diesem Tag nicht beschäftigt' : '');
  }
  const pharmacy = ctx.multiPharmacy ? {
    options: [{ value: '', label: 'Stamm-Apotheke (Standard)' }, ...state.pharmacies.filter((p) => p.active !== false).map((p) => ({ value: p.id, label: p.name }))],
    value: common(cells, (e) => e.pharmacyId || '') || '',
  } : null;
  closePopover();
  const keep = cells.map((c) => ({ st: c.st, iso: c.iso }));
  cellDialog({
    state, cells, title, sub, focus, initial, pharmacy,
    entryOf: (c) => E.entryFor(state, c.st.id, c.iso),
    plannedOf: (c) => E.plannedCode(state, c.st, c.iso),
    onRef: !multi,
    skip: multi ? { value: mem.skip, onChange: (v) => { mem.skip = v; const g = cur?.root?.querySelector('.pl-skip input'); if (g) g.checked = v; } } : null,
  }).then((r) => {
    if (!cur) return;
    mem.refocus = true;
    if (r?.action === 'save') applyPatch(keep, r.patch);
    else if (r?.action === 'ref') { clearSel(); addRef(keep[0].iso, keep[0].st); return; }
    else if (r?.action === 'clear') clearCells(keep, r.what);
    else clearSel();
    requestAnimationFrame(() => cur?.wrap?.focus({ preventScroll: true }));
  });
}

// ---------- ab 7.62: Urlaub/Fortbildung/Krank aus dem Urlaubskalender im Planer ändern oder löschen ----------
// Wunsch des Nutzers: einmal fragen, ob die Änderung auch im Urlaubskalender erfolgen soll. „Ja“ nimmt genau diese Tage aus dem
// genehmigten Antrag (die übrigen bleiben genehmigt; ohne Tage ist der Antrag weg) – das macht das Hauptprogramm (KCHEF.vacChange).
const VAC_KN = { u: 'Urlaub', uv: 'Urlaub (vormittags)', un: 'Urlaub (nachmittags)', s: 'Fortbildung', k: 'Krank' };
/** Zellen, in denen ein entschiedener Eintrag aus dem Urlaubskalender steht, der sich durch newCode ändern würde */
export function vacTouched(state, cells, newCode) {
  const out = [];
  for (const c of cells) {
    if (!c?.st?.shared) continue;
    const e = E.entryFor(state, c.st.id, c.iso);
    if (e?.shared && e.code && e.code !== '?' && e.code !== (newCode || '')) out.push({ ...c, code: e.code });
  }
  return out;
}
/** Fragt einmal nach. Ergebnis: 'yes' (auch im Urlaubskalender), 'no' (nur im Planer), 'cancel' – oder null, wenn es nichts zu fragen gibt */
async function askVac(touched, del) {
  const host = vacHost();
  if (!touched.length || !host || typeof host.vacChange !== 'function') return null;
  const by = new Map();
  for (const t of touched) { const k = t.st.name || t.st.short; (by.get(k) || by.set(k, []).get(k)).push(t); }
  const lines = [...by].map(([n, l]) => {
    const isos = l.map((t) => t.iso).sort(), kinds = [...new Set(l.map((t) => VAC_KN[t.code] || t.code))].join(', ');
    return h('li', h('b', n), ` – ${kinds}: ${isos.length === 1 ? D.fmt(isos[0], { weekday: true }) : `${isos.length} Tage (${D.fmt(isos[0], { short: true })}–${D.fmt(isos.at(-1), { short: true })})`}`);
  });
  const v = await modal({
    title: '🏖️ Auch im Urlaubskalender ändern?',
    body: h('div.vac-ask',
      h('p', del ? 'Hier steht ein Eintrag aus dem Urlaubskalender:' : 'Sie ändern einen Eintrag aus dem Urlaubskalender:'), h('ul', lines),
      h('p', 'Soll die Änderung auch im Urlaubskalender erfolgen? Dann werden genau diese Tage aus dem Antrag genommen. Die übrigen Tage bleiben genehmigt. Sind keine Tage mehr übrig, ist der Antrag weg.'),
      h('p.muted', 'Der Mitarbeiter sieht die Änderung unter „📬 Meine Meldungen“ (bei Krank nicht).'),
      del ? h('p.muted', 'Ohne Änderung im Urlaubskalender kann der Eintrag hier nicht gelöscht werden – er kommt aus dem Urlaubskalender.')
        : h('p.muted', '„Nur im Planer“: Ihr Kürzel steht dann über dem Eintrag aus dem Urlaubskalender; dort bleibt alles, wie es ist.')),
    actions: [
      { label: 'Abbrechen', kind: 'ghost', value: 'cancel' },
      ...(del ? [] : [{ label: 'Nur im Planer', kind: 'ghost', value: 'no' }]),
      { label: del ? 'Ja, im Urlaubskalender löschen' : 'Ja, auch im Urlaubskalender', kind: 'primary', value: 'yes' },
    ],
  });
  return v === 'yes' || v === 'no' ? v : 'cancel';
}
async function vacApply(touched) {
  const host = vacHost();
  let ok = false;
  try { ok = await host.vacChange(touched.map((t) => ({ name: t.st.shared, iso: t.iso }))); } catch (e) { console.warn('Urlaubskalender ändern', e); }
  if (ok) toast(`Auch im Urlaubskalender geändert (${touched.length} ${touched.length === 1 ? 'Tag' : 'Tage'}).`, { type: 'success' });
  else toast('Im Urlaubskalender konnte nichts geändert werden (Antrag schon geändert oder Laufwerk X: nicht erreichbar).', { type: 'warn', timeout: 5000 });
  return ok;
}

/** Ergebnis des Eintrage-Fensters speichern (ein Schritt, rückgängig möglich) */
async function applyPatch(cells, patch) {
  const { state, ctx } = cur;
  if (!Object.keys(patch).length) { clearSel(); return; }
  const multi = cells.length > 1;
  let targets = cells.filter((c) => E.isEmployed(c.st, c.iso) || !multi);
  const notEmployed = cells.length - targets.length;
  let skipped = 0;
  const def = patch.code ? E.getCode(state, patch.code) : null;
  if (multi && def?.absent && mem.skip && 'code' in patch) {
    const before = targets.length;
    targets = targets.filter((c) => !skipDay(c));
    skipped = before - targets.length;
  }
  if (!targets.length) { clearSel(); toast('Keine passenden Tage – alle markierten Tage sind frei, Sonn-/Feiertage oder außerhalb der Beschäftigung.', { type: 'warn' }); return; }
  const touched = 'code' in patch ? vacTouched(state, targets, patch.code) : [];
  const ans = await askVac(touched, !patch.code);
  if (ans === 'cancel' || !cur) { clearSel(); return; }
  const parts = [];
  if ('code' in patch) parts.push(patch.code ? `${def?.label || patch.code}` : 'Wochenplan');
  if ('hours' in patch) parts.push(patch.hours ? formatDuration(patch.hours, { signed: true }) : 'Stunden entfernt');
  if ('note' in patch) parts.push(patch.note ? 'Notiz' : 'Notiz gelöscht');
  if ('title' in patch) parts.push(patch.title ? `„${patch.title}“` : 'Terminname gelöscht');
  if ('mark' in patch) parts.push(patch.mark ? 'Markierung' : 'Markierung entfernt');
  ctx.store.update((draft) => {
    for (const t of targets) setEntry(draft, t.st.id, t.iso, (e) => {
      if ('code' in patch) { if (patch.code) e.code = patch.code; else delete e.code; }
      if ('hours' in patch) e.hours = patch.hours;
      if ('note' in patch) e.note = patch.note;
      if ('title' in patch) e.title = patch.title;
      if ('mark' in patch) e.mark = patch.mark;
      if ('pharmacyId' in patch) e.pharmacyId = patch.pharmacyId;
    });
  }, `${parts.join(', ')}: ${whoWhen(targets)}`);
  flashSaved(targets);
  const extra = [skipped ? `${skipped} freie Tage übersprungen` : '', notEmployed ? `${notEmployed} außerhalb der Beschäftigung` : ''].filter(Boolean).join(', ');
  toast(`Gespeichert${targets.length > 1 ? ` (${targets.length} Felder)` : ''}${extra ? ' – ' + extra : ''}.`, { type: 'success', timeout: 2500, action: { label: 'Rückgängig', run: () => ctx.store.undo() } });
  if (ans === 'yes') await vacApply(touched);
}

/** Aufräumen: Markierungen / Stunden / Notizen / alles (der Wochenplan bleibt immer) */
async function clearCells(cells, what) {
  const { state, ctx } = cur;
  const keys = { mark: ['mark'], hours: ['hours'], note: ['note'], title: ['title'], all: ['code', 'hours', 'note', 'mark', 'pharmacyId', 'title'] }[what];
  if (!keys) return;
  const has = (c) => { const e = state.entries?.[c.st.id]?.[c.iso]; return e && keys.some((k) => e[k]); };
  const targets = cells.filter(has);
  const NAMES = { mark: 'Markierungen', hours: 'Stunden', note: 'Notizen', title: 'Terminnamen', all: 'Einträge' };
  // ab 7.62: „Alles löschen“ fragt bei Urlaub aus dem Urlaubskalender nach (nur Tage ohne eigenes Kürzel – das eigene wird ohnehin gelöscht)
  const touched = what === 'all' ? vacTouched(state, cells.filter((c) => !state.entries?.[c.st.id]?.[c.iso]?.code), '') : [];
  if (!targets.length && !touched.length) { clearSel(); toast(`Hier gibt es keine ${NAMES[what]} zu löschen.`, { timeout: 2500 }); return; }
  const ans = await askVac(touched, true);
  if (ans === 'cancel' || !cur) { clearSel(); return; }
  if (!targets.length) { clearSel(); if (ans === 'yes') await vacApply(touched); return; }
  ctx.store.update((draft) => {
    for (const t of targets) setEntry(draft, t.st.id, t.iso, (e) => { for (const k of keys) delete e[k]; });
  }, `${NAMES[what]} gelöscht: ${whoWhen(targets)}`);
  toast(`${NAMES[what]} gelöscht (${targets.length} ${targets.length === 1 ? 'Feld' : 'Felder'}). Der Wochenplan gilt weiter.`, { type: 'success', action: { label: 'Rückgängig', run: () => ctx.store.undo() } });
  if (ans === 'yes') await vacApply(touched);
}

/** Gemeinsamer Wert aller Felder (oder null, wenn unterschiedlich) */
function common(cells, get) {
  const vals = new Set(cells.map((c) => get(E.entryFor(cur.state, c.st.id, c.iso) || {})));
  return vals.size === 1 ? [...vals][0] : null;
}

/** Stunden & Notiz direkt im Auswahlfenster (codePicker → entryEditor) */
function entryConfig(cells, { focus, initial }) {
  const { state, ctx } = cur;
  const multi = cells.length > 1;
  // Wie im alten Dialog: bei Mehrfachauswahl nur Tage innerhalb der Beschäftigung
  const targets = () => cells.filter((c) => E.isEmployed(c.st, c.iso) || !multi);
  const save = (fn, label) => {
    const t = targets();
    if (!t.length) { toast('Die markierten Tage liegen außerhalb der Beschäftigung.', { type: 'warn' }); return; }
    const inPop = !!document.activeElement?.closest?.('.popover');
    mem.refocus = !inPop && (document.activeElement === cur.wrap || document.activeElement === document.body);
    ctx.store.update((draft) => { for (const c of t) setEntry(draft, c.st.id, c.iso, fn); }, `${label}: ${whoWhen(t)}`);
    flashSaved(t);
    reselectLater(cells);
  };
  const cfg = {
    multi: cells.length,
    hours: common(cells, (e) => Number(e.hours) || 0),
    note: common(cells, (e) => e.note || ''),
    focus, initial,
    onHours: (v) => save((e) => { e.hours = v; }, v ? `${v > 0 ? 'Überstunden' : 'Minusstunden'} ${formatDuration(v, { signed: true })}` : 'Stunden entfernt'),
    onNote: (text) => save((e) => { e.note = text; }, text ? 'Notiz gespeichert' : 'Notiz gelöscht'),
    onDone: () => { mem.refocus = true; clearSel(); cur.wrap?.focus({ preventScroll: true }); },
  };
  if (ctx.multiPharmacy) {
    cfg.pharmacy = {
      options: [{ value: '', label: 'Stamm-Apotheke (Standard)' }, ...state.pharmacies.filter((p) => p.active !== false).map((p) => ({ value: p.id, label: p.name }))],
      value: common(cells, (e) => e.pharmacyId || '') || '',
      onChange: (v) => save((e) => { e.pharmacyId = v; }, 'Einsatz-Apotheke'),
    };
  }
  return cfg;
}

/** Nach dem Neu-Zeichnen die Auswahl wieder anzeigen, solange das Fenster offen ist */
function reselectLater(cells) {
  requestAnimationFrame(() => requestAnimationFrame(() => {
    if (!cur?.wrap || !document.querySelector('.popover')) return;
    const fresh = cells.map((c) => {
      const s = cur.rows.findIndex((r) => r.id === c.st.id), d = dayIndex(c.iso);
      return s >= 0 && d >= 0 ? posToCell({ s, d }) : null;
    }).filter(Boolean);
    showSel(fresh);
  }));
}

function skipDay(c) {
  const { state } = cur;
  return D.weekday(c.iso) === 6 || E.isClosedHoliday(state, c.iso) || !E.plannedCode(state, c.st, c.iso);
}

async function applyCode(cells, code) {
  const { state, ctx } = cur;
  const def = code ? E.getCode(state, code) : null;
  let targets = cells.filter((c) => E.isEmployed(c.st, c.iso));
  const notEmployed = cells.length - targets.length;
  let skipped = 0;
  if (cells.length > 1 && def?.absent && mem.skip) {
    const before = targets.length;
    targets = targets.filter((c) => !skipDay(c));
    skipped = before - targets.length;
  }
  // nichts zu tun? (gleiches Kürzel bzw. schon leer)
  targets = targets.filter((c) => (E.entryFor(state, c.st.id, c.iso)?.code || '') !== (code || ''));
  if (!targets.length) {
    clearSel();
    if (notEmployed && cells.length === 1) toast('Die Person ist an diesem Tag nicht beschäftigt (Eintritt/Austritt).', { type: 'warn' });
    else if (skipped || notEmployed) toast('Keine passenden Tage – alle markierten Tage sind frei, Sonn-/Feiertage oder außerhalb der Beschäftigung.', { type: 'warn' });
    return;
  }
  const refocus = document.activeElement === cur.wrap || cur.wrap.contains(document.activeElement) || !!document.activeElement?.closest?.('.popover');
  // ab 7.62: Urlaub aus dem Urlaubskalender → einmal nachfragen
  const touched = vacTouched(state, targets, code);
  const ans = await askVac(touched, !code);
  if (ans === 'cancel' || !cur) { clearSel(); if (cur && refocus) cur.wrap.focus({ preventScroll: true }); return; }
  if (!code) targets = targets.filter((t) => !touched.some((x) => x.st.id === t.st.id && x.iso === t.iso));   // dort steht kein eigenes Kürzel
  if (!targets.length) { clearSel(); if (ans === 'yes') await vacApply(touched); if (cur && refocus) cur.wrap.focus({ preventScroll: true }); return; }
  const label = code ? `${def?.label || code} eingetragen: ${whoWhen(targets)}` : `Eintrag gelöscht: ${whoWhen(targets)}`;
  mem.refocus = refocus;
  ctx.store.update((draft) => {
    for (const t of targets) setEntry(draft, t.st.id, t.iso, (e) => { if (code) e.code = code; else delete e.code; });
  }, label);
  flashSaved(targets);
  if (targets.length > 1 || skipped || notEmployed) {
    const extra = [skipped ? `${skipped} freie Tage übersprungen` : '', notEmployed ? `${notEmployed} außerhalb der Beschäftigung` : ''].filter(Boolean).join(', ');
    toast(`${targets.length} ${targets.length === 1 ? 'Tag' : 'Tage'} ${code ? 'eingetragen' : 'gelöscht'}${extra ? ' (' + extra + ')' : ''}.`, { type: 'success', action: { label: 'Rückgängig', run: () => ctx.store.undo() } });
  }
  if (ans === 'yes') await vacApply(touched);
}

/** Markierung (Person + Tag) setzen/entfernen – gilt für jede markierte Zelle, auch Sonn-/Feiertage. */
function applyMark(cells, markId) {
  const { state, ctx } = cur;
  const def = markId ? markColors(state).find((m) => m.id === markId) : null;
  if (markId && !def) return;
  const targets = cells.filter((c) => (E.entryFor(state, c.st.id, c.iso)?.mark || '') !== (markId || ''));
  if (!targets.length) {
    clearSel();
    if (!markId) toast('Hier ist keine Markierung gesetzt.', { timeout: 2000 });
    return;
  }
  const name = def ? `„${def.label || markId}“` : '';
  const label = markId ? `Markierung ${name}: ${whoWhen(targets)}` : `Markierung entfernt: ${whoWhen(targets)}`;
  mem.refocus = document.activeElement === cur.wrap || cur.wrap.contains(document.activeElement) || !!document.activeElement?.closest?.('.popover');
  ctx.store.update((draft) => {
    for (const t of targets) setEntry(draft, t.st.id, t.iso, (e) => { if (markId) e.mark = markId; else delete e.mark; });
  }, label);
  flashSaved(targets);
  if (targets.length > 1) {
    toast(`${targets.length} Felder ${markId ? 'markiert (' + (def.label || markId) + ')' : 'entmarkiert'}.`, { type: 'success', action: { label: 'Rückgängig', run: () => ctx.store.undo() } });
  }
}

// ---------- Tastatur ----------
function onGridKey(e) {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (!cur.rows.length) return;
  if (document.querySelector('.popover')) { // offene Auswahl zuerst schließen
    closePopover();
    if (e.key === 'Escape') { e.stopPropagation(); clearSel(); return; }
  }
  let p = focusPos();
  const visible = (s) => !cur.trs[s]?.classList.contains('hidden') && !cur.trs[s]?.classList.contains('fold');
  const moves = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0], Home: [0, -999], End: [0, 999] };
  if (moves[e.key]) {
    e.preventDefault(); e.stopPropagation();
    const [ds, dd] = moves[e.key];
    let s = p.s, d = Math.max(0, Math.min(cur.meta.length - 1, p.d + dd));
    if (ds) { let n = s + ds; while (n >= 0 && n < cur.rows.length && !visible(n)) n += ds; if (n >= 0 && n < cur.rows.length) s = n; }
    clearSel();
    setFocus({ s, d }, true);
    return;
  }
  if (e.key === 'PageUp' || e.key === 'PageDown') { e.preventDefault(); goMonth(cur.ctx, cur.R, e.key === 'PageUp' ? -1 : 1); return; }
  if (e.key === 'Escape') { clearSel(); return; }
  const cell = posToCell(p);
  if (e.key === 'Enter' || e.key === ' ' || e.key === 'F2') { e.preventDefault(); setFocus(p); const sel = selOr(cell); if (sel.length === 1) showSel(sel); openPicker(sel, cell.td); return; }
  if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); applyCode([cell], ''); return; }
  if (e.shiftKey && /^(Digit|Numpad)[0-6]$/.test(e.code || '')) {
    e.preventDefault(); e.stopPropagation();
    const nr = Number(e.code.slice(-1));
    setFocus(p);
    applyMark([cell], nr ? (markColors(cur.state)[nr - 1]?.id || '') : '');
    return;
  }
  if (/^[0-9+\-,.]$/.test(e.key) || e.key === '−') {
    // Ziffer / + → Überstunden, − → Minusstunden: Auswahlfenster mit Stundenfeld öffnen (bei Mehrfachauswahl für alle)
    e.preventDefault(); e.stopPropagation(); setFocus(p);
    const sel = selOr(cell);
    if (sel.length === 1) showSel(sel);
    const init = e.key === '−' ? '-' : e.key === '.' || e.key === ',' ? '0,' : e.key;
    openPicker(sel, cell.td, { focus: 'hours', initial: init });
    return;
  }
  if (e.key.length === 1) {
    const ids = cur.state.codes.map((c) => c.id);
    const lower = (x) => x.toLowerCase();
    let buf = mem.typeBuf + lower(e.key);
    let matches = ids.filter((id) => lower(id).startsWith(buf));
    if (!matches.length) { buf = lower(e.key); matches = ids.filter((id) => lower(id).startsWith(buf)); }
    if (!matches.length) { mem.typeBuf = ''; return; } // nicht verbraucht -> App-Tastenkürzel
    e.preventDefault(); e.stopPropagation();
    clearTimeout(mem.typeTimer);
    const exact = ids.find((id) => lower(id) === buf);
    const sel = selOr(cell);   // ab 7.66: bei Mehrfach-Markierung in alle markierten Felder
    if (exact && matches.length === 1) { mem.typeBuf = ''; applyCode(sel, exact); return; }
    mem.typeBuf = buf;
    if (sel.length === 1) showSel([cell]);
    mem.typeTimer = setTimeout(() => { const b = mem.typeBuf; mem.typeBuf = ''; const ex = ids.find((id) => lower(id) === b); if (ex && cur) applyCode(sel.length > 1 ? sel : [posToCell(focusPos())], ex); else clearSel(); }, 650);
  }
}

// ---------- Dokument-weite Listener (einmalig) ----------
document.addEventListener('pointerup', onPointerUp);
document.addEventListener('pointercancel', () => { drag = null; clearSel(); });
document.addEventListener('keydown', (e) => {
  if (!cur || !cur.wrap || !document.body.contains(cur.wrap)) return;
  if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
  const tag = (e.target.tagName || '').toLowerCase();
  if (tag === 'input' || tag === 'textarea' || tag === 'select' || e.target.isContentEditable) return;
  if (document.querySelector('.modal-backdrop, .popover')) { if (e.key === 'Escape') clearSel(); return; }
  if (e.target === cur.wrap) return; // Raster bedient Pfeile selbst
  if (e.key === 'ArrowLeft') { e.preventDefault(); goMonth(cur.ctx, cur.R, -1); }
  else if (e.key === 'ArrowRight') { e.preventDefault(); goMonth(cur.ctx, cur.R, 1); }
});
