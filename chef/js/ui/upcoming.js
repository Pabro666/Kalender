// Ab 7.52: Leiste „📌 Anstehende Termine“ rechts im Chefkalender und im Arbeitsplaner (Wunsch des Nutzers).
// Zeigt die Termine der nächsten Tage (auch Serien, jedes Vorkommen einzeln), mit Abhaken und Bearbeiten.
// Abgehakt wird je Vorkommen: ev.done = { 'JJJJ-MM-TT': Zeitpunkt } (nur Ergänzung im Datenformat).
// Die Leiste lässt sich einklappen (je PC gemerkt, localStorage).
import { h } from './dom.js';
import * as D from '../core/dates.js';
import { STORAGE_PREFIX } from '../core/store.js';
import { nextOccurrence } from '../views/events.js';
import { openEventDialog } from '../views/calendar.js';
import { checklistView, checklistOf, checkedOn } from './evextra.js';

export const UPC_DAYS = 30;
const CLOSED_KEY = STORAGE_PREFIX + 'upc_closed';
const PAST_DAYS = 7; // nicht abgehakte Termine der letzten 7 Tage bleiben sichtbar („noch nicht abgehakt“)

export function upcClosed() { try { return localStorage.getItem(CLOSED_KEY) === '1'; } catch { return false; } }
function setClosed(on) { try { if (on) localStorage.setItem(CLOSED_KEY, '1'); else localStorage.removeItem(CLOSED_KEY); } catch { /* egal */ } }

export const isDone = (ev, iso) => !!(ev && ev.done && typeof ev.done === 'object' && ev.done[iso]);

/** Alle Vorkommen (Startdatum) der Termine zwischen from und to, sortiert. */
export function occurrences(state, from, to) {
  const out = [];
  for (const ev of state.events || []) {
    if (!ev || !ev.date) continue;
    const len = Math.max(0, ev.endDate && ev.endDate > ev.date ? D.diffDays(ev.date, ev.endDate) : 0);
    let probe = from;
    for (let guard = 0; guard < 400; guard++) {
      const at = nextOccurrence(ev, probe, state);
      if (!at || at > to) break;
      if (!(Array.isArray(ev.exDates) && ev.exDates.includes(at))) out.push({ ev, at, end: len ? D.addDays(at, len) : at });
      probe = D.addDays(at, len + 1);
    }
  }
  out.sort((a, b) => a.at.localeCompare(b.at) || (a.ev.time || '99').localeCompare(b.ev.time || '99') || String(a.ev.title || '').localeCompare(String(b.ev.title || ''), 'de'));
  return out;
}

/** Offene (nicht abgehakte) anstehende Termine: letzte 7 Tage + heute + 30 Tage. */
export function upcomingList(state, today = D.today()) {
  const all = occurrences(state, D.addDays(today, -PAST_DAYS), D.addDays(today, UPC_DAYS));
  // Vergangene nur, wenn sie ganz vorbei und nicht abgehakt sind
  return {
    open: all.filter((o) => !isDone(o.ev, o.at) && (o.end >= today || o.at >= D.addDays(today, -PAST_DAYS))),
    done: all.filter((o) => isDone(o.ev, o.at)),
  };
}

export function toggleDone(ctx, ev, iso, on) {
  ctx.store.update((s) => {
    const x = (s.events || []).find((e) => e.id === ev.id);
    if (!x) return;
    const d = x.done && typeof x.done === 'object' && !Array.isArray(x.done) ? { ...x.done } : {};
    if (on) d[iso] = new Date().toISOString(); else delete d[iso];
    // Alte Haken (älter als 400 Tage) aufräumen
    const old = D.addDays(D.today(), -400);
    for (const k of Object.keys(d)) if (!/^\d{4}-\d{2}-\d{2}$/.test(k) || k < old) delete d[k];
    if (Object.keys(d).length) x.done = d; else delete x.done;
  }, on ? `Termin „${ev.title || ''}“ abgehakt` : `Haken bei „${ev.title || ''}“ zurückgenommen`);
}

function relText(iso, today) {
  const n = D.diffDays(today, iso);
  if (n === 0) return 'heute';
  if (n === 1) return 'morgen';
  if (n === -1) return 'gestern';
  if (n < 0) return `vor ${-n} Tagen`;
  if (n < 7) return D.WEEKDAYS_LONG[D.weekday(iso)];
  return `in ${n} Tagen`;
}

function row(ctx, o, today, done) {
  const ev = o.ev;
  const time = ev.time ? ev.time + (ev.endTime ? '–' + ev.endTime : '') : 'ganztägig';
  const past = o.end < today;
  const priv = ev.private || ev.category === 'privat';
  const label = ev.title || '(ohne Titel)';
  const cl = checklistOf(ev), clDone = cl.filter((c) => checkedOn(ev, o.at)[c.id]).length;
  return [h('div.upc-row' + (done ? '.is-done' : '') + (past && !done ? '.is-late' : '') + (o.at === today ? '.is-today' : ''), { 'data-ev': ev.id, 'data-d': o.at },
    h('button.upc-check', {
      type: 'button', role: 'checkbox', 'aria-checked': String(done),
      title: done ? 'Haken zurücknehmen' : 'Abhaken (erledigt)', 'aria-label': (done ? 'Haken zurücknehmen: ' : 'Abhaken: ') + label,
      onclick: (e) => { e.stopPropagation(); toggleDone(ctx, ev, o.at, !done); },
    }, done ? '✓' : ''),
    h('button.upc-main', {
      type: 'button', title: 'Termin ansehen und bearbeiten', onclick: () => openEventDialog(ctx, ev, { date: o.at }),
    },
      h('span.upc-title', priv ? '🔒 ' : '', (ev.repeat && ev.repeat !== 'none') ? '↻ ' : '', label, cl.length ? h('small.upc-clp', ` ✅ ${clDone}/${cl.length}`) : null),
      h('span.upc-meta', h('b', D.fmt(o.at, { weekday: true })), ' · ', time, ' · ', h('span.upc-rel', past && !done ? 'noch nicht abgehakt' : relText(o.at, today))),
      ev.note ? h('span.upc-note', ev.note) : null),
    h('button.upc-edit', { type: 'button', title: 'Bearbeiten', 'aria-label': 'Bearbeiten: ' + label, onclick: () => openEventDialog(ctx, ev, { date: o.at }) }, '✎')),
  done ? null : checklistView(ctx, ev, o.at)];   // ab 7.63: Stichpunkte zum Abhaken, mit 📘 Arbeitsanweisung
}

/** Die Leiste. onToggle: wird nach dem Ein-/Ausklappen aufgerufen (Seite neu zeichnen). */
export function upcomingPanel(ctx, { onToggle } = {}) {
  const today = D.today();
  const { open, done } = upcomingList(ctx.state, today);
  const toggle = (on) => { setClosed(on); if (onToggle) onToggle(); };
  if (upcClosed()) {
    return h('aside.upc.upc-mini', { 'aria-label': 'Anstehende Termine (eingeklappt)' },
      h('button.upc-open', { type: 'button', title: 'Anstehende Termine aufklappen', onclick: () => toggle(false) },
        h('span.upc-arrow', '‹'), h('span.upc-count', String(open.length)), h('span.upc-vert', '📌 Anstehende Termine')));
  }
  const groups = [];
  let cur = null;
  for (const o of open) {
    const key = o.end < today ? 'late' : o.at === today || (o.at < today && o.end >= today) ? 'today' : o.at <= D.addDays(today, 6) ? 'week' : 'later';
    if (!cur || cur.key !== key) { cur = { key, items: [] }; groups.push(cur); }
    cur.items.push(o);
  }
  const GL = { late: '⚠️ Noch nicht abgehakt', today: 'Heute', week: 'Diese Woche', later: 'Später (bis 30 Tage)' };
  return h('aside.upc', { 'aria-label': 'Anstehende Termine' },
    h('div.upc-head',
      h('h2', '📌 Anstehende Termine'),
      h('span.pill', String(open.length)),
      h('span.grow'),
      h('button.icon-btn.upc-close', { type: 'button', title: 'Leiste einklappen', 'aria-label': 'Leiste einklappen', onclick: () => toggle(true) }, '›')),
    h('button.btn.btn-small.btn-primary.upc-add', { type: 'button', onclick: () => openEventDialog(ctx, null, { date: today }) }, '＋ Termin'),
    open.length ? groups.map((g) => h('section.upc-group.upc-' + g.key, h('h3', GL[g.key]), g.items.map((o) => row(ctx, o, today, false))))
      : h('p.muted.upc-empty', `Keine offenen Termine in den nächsten ${UPC_DAYS} Tagen.`),
    done.length ? h('details.upc-done', h('summary', `✓ Abgehakt (${done.length})`), done.map((o) => row(ctx, o, today, true))) : null,
    h('p.muted.upc-hint', 'Haken = erledigt (bei Serien nur dieser Tag). Klick auf einen Termin öffnet ihn.'));
}
