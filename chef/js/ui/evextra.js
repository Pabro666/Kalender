// ab 7.63 (Wunsch des Nutzers): in jedem Termin des Chefkalenders
//  • eine Checkliste (Stichpunkte, z. B. „Steuerberater über Gehälter informieren“), jeder Stichpunkt kann auf eine
//    📘 Arbeitsanweisung verweisen (Verweis, keine Kopie – geändert wird die Anweisung nur an einer Stelle),
//  • eine eigene Erinnerung (und eine zweite) – sonst gilt die Voreinstellung unter ⚙️ → 🔔 → 👔 Chefkalender.
// Daten am Termin (nur Ergänzung): checklist [{id, text, instr}], checks {JJJJ-MM-TT: {Stichpunkt-ID: Zeitpunkt}}, remind, remind2 (Minuten vorher, -1 = keine).
import { h, field, select, toast } from './dom.js';
import * as IN from '../core/instr.js';
import * as D from '../core/dates.js';

export const REMS = [
  ['', '🔔 Wie voreingestellt (⚙️ → 🔔 → 👔)'], ['-1', 'Keine Erinnerung'], ['0', 'Genau zum Zeitpunkt (ganztägig: am Tag zur eingestellten Uhrzeit)'],
  ['5', '5 Minuten vorher'], ['15', '15 Minuten vorher'], ['30', '30 Minuten vorher'], ['60', '1 Stunde vorher'], ['120', '2 Stunden vorher'],
  ['1440', '1 Tag vorher'], ['2880', '2 Tage vorher'],
];
const REM_OK = new Set(REMS.map((r) => r[0]).filter((v) => v !== ''));
export const remOk = (v) => REM_OK.has(String(v));
const MAX_ITEMS = 30;

/** Auswahl-Liste aller Arbeitsanweisungen (nach Ordner-Weg sortiert) */
function instrOptions(state, cur) {
  const docs = IN.I(state).docs.map((d) => ({ value: d.id, label: '📘 ' + d.title + '  (' + IN.pathText(state, d.folder).replace(/^Arbeitsanweisungen ?›? ?/, '') + ')' }));
  docs.sort((a, b) => a.label.localeCompare(b.label, 'de', { numeric: true }));
  const out = [{ value: '', label: '– ohne Arbeitsanweisung –' }, ...docs];
  if (cur && !docs.some((d) => d.value === cur)) out.push({ value: cur, label: '(Anweisung gelöscht)' });
  return out;
}

/** Bereich für die Termin-Fenster: {el, read()} */
export function extraBox(state, e) {
  const items = (Array.isArray(e.checklist) ? e.checklist : []).filter((c) => c && typeof c === 'object').map((c) => ({ id: c.id || IN.newId('ci'), text: String(c.text || ''), instr: String(c.instr || '') }));
  const list = h('div.evx-list');
  const paint = () => {
    list.replaceChildren(...items.map((c, i) => {
      const t = h('input.input.evx-text', { value: c.text, maxlength: '200', placeholder: 'Stichpunkt, z. B. Steuerberater über Gehälter informieren', 'aria-label': 'Stichpunkt ' + (i + 1) });
      t.addEventListener('input', () => { c.text = t.value; });
      const s = select(instrOptions(state, c.instr), c.instr, { class: 'evx-instr', 'aria-label': 'Arbeitsanweisung zu Stichpunkt ' + (i + 1) });
      s.addEventListener('change', () => { c.instr = s.value; });
      const b = (lab, title, fn, dis) => h('button.icon-btn', { type: 'button', title, 'aria-label': title, disabled: !!dis, onclick: fn }, lab);
      return h('div.evx-row', { dataset: { ci: c.id } }, t, s, h('span',
        b('▲', 'Nach oben', () => { [items[i - 1], items[i]] = [items[i], items[i - 1]]; paint(); }, i === 0),
        b('▼', 'Nach unten', () => { [items[i + 1], items[i]] = [items[i], items[i + 1]]; paint(); }, i === items.length - 1),
        b('🗑', 'Stichpunkt entfernen', () => { items.splice(i, 1); paint(); })));
    }));
  };
  paint();
  const add = h('button.btn.btn-small.evx-add', { type: 'button', onclick: () => {
    if (items.length >= MAX_ITEMS) { toast(`Höchstens ${MAX_ITEMS} Stichpunkte.`, { type: 'error' }); return; }
    items.push({ id: IN.newId('ci'), text: '', instr: '' }); paint(); list.querySelector('.evx-row:last-child .evx-text')?.focus();
  } }, '＋ Stichpunkt');
  const r1 = select(REMS.map(([value, label]) => ({ value, label })), e.remind === undefined || e.remind === null || !remOk(e.remind) ? '' : String(e.remind), { class: 'evx-rem1' });
  const r2 = select([{ value: '', label: 'Keine zweite Erinnerung' }, ...REMS.slice(2).map(([value, label]) => ({ value, label }))], e.remind2 === undefined || !remOk(e.remind2) || String(e.remind2) === '-1' ? '' : String(e.remind2), { class: 'evx-rem2' });
  const el = h('div.cal-span.evx',
    h('h3', '✅ Checkliste (Stichpunkte)'),
    h('p.muted', { style: { margin: '0 0 6px' } }, 'Die Punkte erscheinen beim Termin zum Abhaken (bei Wiederholungen jedes Mal neu). Mit „📘“ verweisen Sie auf eine Arbeitsanweisung – ein Klick darauf zeigt, wie es genau geht.'),
    list, add,
    h('h3', { style: { marginTop: '12px' } }, '🔔 Erinnerung'),
    h('div.evx-rem', field('Erinnerung', r1), field('2. Erinnerung', r2)));
  const read = () => {
    const cl = items.map((c) => ({ id: c.id, text: c.text.replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, 200), instr: c.instr })).filter((c) => c.text || c.instr)
      .map((c) => ({ ...c, text: c.text || (IN.docById(state, c.instr)?.title || 'Stichpunkt') })).slice(0, MAX_ITEMS);
    return { checklist: cl.length ? cl : undefined, remind: r1.value === '' ? undefined : Number(r1.value), remind2: r2.value === '' ? undefined : Number(r2.value) };
  };
  return { el, read };
}
/** Ergebnis von read() in einen Termin übernehmen (leere Angaben werden entfernt) */
export function applyExtra(rec, x) {
  for (const k of ['checklist', 'remind', 'remind2']) { if (x[k] === undefined) delete rec[k]; else rec[k] = x[k]; }
  return rec;
}

/* ---------- Abhaken der Stichpunkte (je Vorkommen) ---------- */
export const checklistOf = (ev) => (Array.isArray(ev && ev.checklist) ? ev.checklist.filter((c) => c && c.id && c.text) : []);
export const checkedOn = (ev, iso) => (ev && ev.checks && typeof ev.checks === 'object' && ev.checks[iso] && typeof ev.checks[iso] === 'object' ? ev.checks[iso] : {});

/** Einen Stichpunkt abhaken/zurücknehmen; sind danach alle abgehakt, wird der Termin an diesem Tag mit abgehakt. */
export function toggleItem(ctx, ev, iso, itemId, on) {
  let allDone = false;
  ctx.store.update((s) => {
    const x = (s.events || []).find((e) => e.id === ev.id); if (!x) return;
    const ch = x.checks && typeof x.checks === 'object' && !Array.isArray(x.checks) ? { ...x.checks } : {};
    const day = { ...(ch[iso] || {}) };
    if (on) day[itemId] = new Date().toISOString(); else delete day[itemId];
    if (Object.keys(day).length) ch[iso] = day; else delete ch[iso];
    const old = D.addDays(D.today(), -400);
    for (const k of Object.keys(ch)) if (!/^\d{4}-\d{2}-\d{2}$/.test(k) || k < old) delete ch[k];
    if (Object.keys(ch).length) x.checks = ch; else delete x.checks;
    const items = checklistOf(x);
    if (on && items.length && items.every((c) => day[c.id])) {
      const d = x.done && typeof x.done === 'object' && !Array.isArray(x.done) ? { ...x.done } : {};
      if (!d[iso]) { d[iso] = new Date().toISOString(); x.done = d; allDone = true; }
    }
  }, on ? `Stichpunkt bei „${ev.title || ''}“ abgehakt` : `Stichpunkt bei „${ev.title || ''}“ zurückgenommen`);
  if (allDone) toast(`✓ Alle Punkte erledigt – „${ev.title || 'Termin'}“ ist für diesen Tag abgehakt.`, { type: 'success' });
}

/** Liste der Stichpunkte zum Abhaken (Leiste „Anstehende Termine“, Tagesfenster) */
export function checklistView(ctx, ev, iso) {
  const items = checklistOf(ev);
  if (!items.length) return null;
  const ck = checkedOn(ev, iso), n = items.filter((c) => ck[c.id]).length;
  // Nach dem Abhaken zeichnet sich die Liste selbst neu (z. B. im Tagesfenster, das nicht neu aufgebaut wird)
  const redraw = () => { const s = ctx.store.get(), f = (s.events || []).find((x) => x.id === ev.id); const nx = f ? checklistView({ ...ctx, state: s }, f, iso) : null; if (nx && el.isConnected) el.replaceWith(nx); };
  const el = h('div.upc-cl', { dataset: { ev: ev.id, d: iso } },
    items.map((c) => {
      const on = !!ck[c.id], doc = c.instr ? IN.docById(ctx.state, c.instr) : null;
      return h('div.upc-ci' + (on ? '.is-on' : ''), { dataset: { ci: c.id } },
        h('button.upc-cib', { type: 'button', role: 'checkbox', 'aria-checked': String(on), title: on ? 'Haken zurücknehmen' : 'Abhaken', 'aria-label': (on ? 'Haken zurücknehmen: ' : 'Abhaken: ') + c.text,
          onclick: (e) => { e.stopPropagation(); toggleItem(ctx, ev, iso, c.id, !on); redraw(); } }, on ? '✓' : ''),
        h('span.upc-cit', c.text),
        doc ? h('button.upc-cidoc', { type: 'button', title: 'Arbeitsanweisung öffnen: ' + doc.title, onclick: (e) => { e.stopPropagation(); IN.openDoc(doc.id); } }, '📘 Wie geht das?') : null);
    }),
    h('span.upc-clp', `${n} von ${items.length} erledigt`));
  return el;
}
