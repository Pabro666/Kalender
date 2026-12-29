// Ab 7.60: Eintrage-Fenster des Arbeitsplaners (Wunsch des Nutzers).
// Ein Klick auf eine Zelle (Person + Tag) – oder eine markierte Fläche – öffnet dieses Fenster:
//   1. Was ist an dem Tag?  Wie geplant · Arbeitet (V / N / ganzer Tag, auch außerplanmäßig) · Fehlt (ganzer Tag / nur V / nur N)
//      mit Grund (Urlaub, Krank, Schule/Fortbildung, Frei, ohne Grund) · weitere Kürzel (z. B. „Urlaub ohne Berechnung“).
//   2. Über- / Minusstunden (freiwillig) – passend vorbelegt: arbeitet zusätzlich → Plus, fehlt → Minus.
//   3. Notiz und Markierung.
// Ab 7.65 (Wunsch des Nutzers): ganz oben „Terminname (optional)“ – steht im Planer statt des Kürzels (z. B. „bwl“ statt „-“);
//   darunter die Schnellauswahl Urlaub · Krank · Fortbildung · Frei · Urlaubsanfrage (Klick = ganzer Tag, „½ V“/„½ N“ = halber Tag,
//   trägt ein und schließt). „Fehlt“ zeigt nur noch Vormittag / Nachmittag / Ganzer Tag (ohne Grund – den Grund als Terminnamen).
//   Unten rechts „💾 Speichern“ schließt das Fenster. Bei mehreren Feldern zusätzlich „Aufräumen“
//   (Markierungen / Stunden / Notizen / alles löschen – der Wochenplan bleibt immer).
// Das Fenster ändert selbst nichts: es liefert {action:'save', patch} bzw. {action:'clear', what} an den Planer zurück.
// patch enthält nur die Felder, die gesetzt werden sollen (bei mehreren Feldern nur die geänderten).
import { h, modal } from './dom.js';
import { markColors } from './common.js';
import { parseDuration, formatDuration } from '../core/duration.js';

export const REASONS = [
  { id: 'urlaub', label: '🏖️ Urlaub', codes: { full: 'u', vm: 'uv', nm: 'un' }, minus: false },
  { id: 'krank', label: '🤒 Krank', codes: { full: 'k', vm: 'kv', nm: 'kn' }, minus: false },
  { id: 'schule', label: '🎓 Schule / Fortbildung', codes: { full: 's', vm: 'sv', nm: 'sn' }, minus: false },
  { id: 'frei', label: '🌿 Frei / Überstundenabbau', codes: { full: 'f', vm: 'fv', nm: 'fn' }, minus: true },
  { id: 'ohne', label: '➖ Fehlt (Grund in der Notiz)', codes: { full: '-', vm: '-v', nm: '-n' }, minus: true },
];
const WORK = { full: 't', vm: 'v', nm: 'n' };
const PARTS = [['vm', 'Vormittag'], ['nm', 'Nachmittag'], ['full', 'Ganzer Tag']];
const AWAY = REASONS.find((r) => r.id === 'ohne').codes;   // ab 7.65: „Fehlt“ = ohne Grund (-, -v, -n)
const TITLE_MAX = 40;
const WORKS = [['vm', 'Vormittag (v)'], ['nm', 'Nachmittag (n)'], ['full', 'Ganzer Tag (t)']];
const HALF = { t: ['vm', 'nm'], v: ['vm'], n: ['nm'], '': [] };
const QUICK = [[0.25, '+15 min'], [0.5, '+30 min'], [1, '+1 h'], [2, '+2 h'], [4, '+4 h'], [-0.5, '−30 min'], [-1, '−1 h'], [-4, '−4 h']];
const MAX_H = 24;
// ab 7.62: Fenster verschiebbar (an der oberen Leiste ziehen, wie bei Windows) – Stelle je PC gemerkt
const POS_KEY = 'kalchef_cd_pos';
function posGet() { try { const p = JSON.parse(localStorage.getItem(POS_KEY) || 'null'); return p && Number.isFinite(p.x) && Number.isFinite(p.y) ? p : null; } catch { return null; } }
function posSet(p) { try { if (p) localStorage.setItem(POS_KEY, JSON.stringify(p)); else localStorage.removeItem(POS_KEY); } catch { /* egal */ } }
// ab 7.62: Schnellwahl oben im Fenster (ein Klick = eintragen und schließen); ab 7.65 mit Fortbildung, Frei, Urlaubsanfrage und halben Tagen
export const QUICK_CODES = [
  ['u', '🏖️ Urlaub', 'uv', 'un'],
  ['k', '🤒 Krank', 'kv', 'kn'],
  ['s', '🎓 Fortbildung', 'sv', 'sn'],
  ['f', '🌿 Frei', 'fv', 'fn'],
  ['?', '❓ Urlaubsanfrage', '', ''],
];
const QUICK_SET = new Set(QUICK_CODES.flatMap(([a, , b, c]) => [a, b, c]).filter(Boolean));

/** Kürzel → Zustand des Fensters */
function modeOf(code) {
  if (!code) return { mode: 'plan' };
  const w = Object.entries(WORK).find(([, c]) => c === code);
  if (w) return { mode: 'work', work: w[0] };
  const a = Object.entries(AWAY).find(([, c]) => c === code);
  if (a) return { mode: 'away', part: a[0] };
  if (QUICK_SET.has(code)) return { mode: 'q', q: code };   // steht über die Schnellauswahl (z. B. Urlaub)
  return { mode: 'other', other: code };
}

/**
 * @param {object} o
 *   state, cells: [{st, iso}], entryOf(c) → Eintrag|null, plannedOf(c) → 't'|'v'|'n'|'', title (Kopfzeile), sub (zweite Zeile),
 *   skip: {value, onChange} (nur bei mehreren Feldern), pharmacy: {options, value} | null, focus: 'hours'|null, initial: Text fürs Stundenfeld
 * @returns Promise<{action:'save', patch} | {action:'clear', what} | undefined>
 */
export function cellDialog(o) {
  const { state, cells } = o;
  const multi = cells.length > 1;
  const ents = cells.map((c) => o.entryOf(c) || {});
  const same = (get) => { const v = new Set(ents.map((e) => get(e))); return v.size === 1 ? [...v][0] : null; };
  const code0 = same((e) => e.code || ''), hours0 = same((e) => Number(e.hours) || 0), note0 = same((e) => e.note || ''), mark0 = same((e) => e.mark || ''), title0 = same((e) => e.title || '');
  const planned = !multi ? o.plannedOf(cells[0]) || '' : null;
  const shared = !multi && ents[0].shared;   // Urlaub aus dem Urlaubskalender (kein eigener Eintrag)

  // ---- Zustand ----
  const st = code0 === null ? { mode: 'keep' } : modeOf(shared ? '' : code0);
  st.work ||= planned === 't' ? 'full' : planned === 'n' ? 'nm' : 'vm';
  st.part ||= 'full'; st.other ||= ''; st.q ||= '';
  let codeDirty = false, hoursDirty = false, noteDirty = false, markDirty = false, phDirty = false, titleDirty = false;
  let neg = (hours0 || 0) < 0, signTouched = !!hours0;
  let mark = mark0;

  const codeOf = () => {
    if (st.mode === 'keep') return null;
    if (st.mode === 'plan') return '';
    if (st.mode === 'work') { const c = WORK[st.work]; return !multi && c === planned ? '' : c; }
    if (st.mode === 'away') return AWAY[st.part];
    if (st.mode === 'q') return st.q;
    return st.other || '';
  };

  // ---- Bausteine ----
  const seg = (cls, list, cur, onPick) => h('div.cd-seg' + cls, { role: 'group' }, list.map(([v, label]) => h('button.cd-opt', {
    type: 'button', dataset: { v }, 'aria-pressed': String(v === cur), onclick: () => onPick(v),
  }, label)));

  const body = h('div.cd');
  const modeBox = h('div.cd-sec.cd-mode');
  const detail = h('div.cd-detail');
  const info = h('div.cd-info', { 'aria-live': 'polite' });

  // Stunden
  const hIn = h('input.input.cd-hours', { type: 'text', autocomplete: 'off', spellcheck: false, placeholder: 'z. B. 30 min · 1h · 4,5h · 1:15', 'aria-label': 'Über-/Minusstunden', value: hours0 ? formatDuration(Math.abs(hours0)) : '' });
  if (o.initial) hIn.value = o.initial;
  const stripSign = () => { hIn.value = hIn.value.trim().replace(/^(minus\b|-|−|–|plus\b|\+)\s*/i, ''); };
  const plusB = h('button.cd-sign.cd-plus', { type: 'button', onclick: () => { stripSign(); neg = false; signTouched = true; hoursDirty = true; paintHours(); } }, '+ Überstunden');
  const minusB = h('button.cd-sign.cd-minus', { type: 'button', onclick: () => { stripSign(); neg = true; signTouched = true; hoursDirty = true; paintHours(); } }, '− Minusstunden');
  const hMsg = h('div.cd-msg');
  const hDel = h('button.btn.btn-small.btn-ghost.cd-hdel', { type: 'button', title: 'Stunden entfernen', onclick: () => { hIn.value = ''; hoursDirty = true; paintHours(); } }, '🗑');
  const quick = h('div.cd-quick', QUICK.map(([d, label]) => h('button.cd-q' + (d < 0 ? '.neg' : '.pos'), { type: 'button', onclick: () => bump(d) }, label)));
  hIn.addEventListener('input', () => { hoursDirty = true; paintHours(); });
  hIn.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); saveBtn()?.click(); } });

  const readHours = () => {
    let t = hIn.value.trim();
    const sm = t.match(/^(minus\b|-|−|–|plus\b|\+)\s*/i);
    if (sm) { neg = !/^(plus|\+)/i.test(sm[1]); t = t.slice(sm[0].length).trim(); }
    if (!t) return { v: 0, empty: true };
    let v = parseDuration(t.replace(/[.,]$/, ''));
    if (v === null) return { err: 'Nicht lesbar. Beispiele: 30 min · 1h · 4,5h · 1:30' };
    v = Math.abs(v) * (neg ? -1 : 1);
    if (Math.abs(v) > MAX_H) return { err: `Höchstens ${MAX_H} Stunden pro Tag.` };
    return { v: Math.round(v * 10000) / 10000 };
  };
  function bump(d) {
    const r = readHours(); const base = r.err ? 0 : r.v;
    let v = base + d; if (Math.abs(v) > MAX_H) v = Math.sign(v) * MAX_H;
    neg = v < 0; signTouched = true; hoursDirty = true;
    hIn.value = v ? formatDuration(Math.abs(v)) : '';
    paintHours();
  }
  function paintHours() {
    plusB.setAttribute('aria-pressed', String(!neg)); minusB.setAttribute('aria-pressed', String(neg));
    hoursBox.classList.toggle('is-neg', neg);
    const r = readHours();
    hMsg.classList.toggle('err', !!r.err);
    hMsg.textContent = r.err ? r.err
      : r.empty ? (multi && hours0 === null && !hoursDirty ? 'Unterschiedlich – leer lassen = unverändert.' : 'Freiwillig. Leer = keine Stunden.')
        : `= ${formatDuration(r.v, { signed: true })} ${r.v < 0 ? 'Minusstunden' : 'Überstunden'}`;
    hDel.hidden = !hIn.value.trim();
  }
  const hoursBox = h('div.cd-sec.cd-hbox',
    h('div.cd-title', 'Über- / Minusstunden ', h('span.cd-sd', '(freiwillig)')),
    h('div.cd-row', h('div.cd-signs', plusB, minusB), hIn, hDel), quick, hMsg);

  // ab 7.65: Terminname (steht im Planer statt des Kürzels)
  const titleIn = h('input.input.cd-title', { type: 'text', maxlength: TITLE_MAX, autocomplete: 'off', spellcheck: false, 'aria-label': 'Terminname (optional)',
    placeholder: multi && title0 === null ? 'Unterschiedlich – leer lassen = unverändert' : 'z. B. bwl, Berufsschule, Inventur …' });
  titleIn.value = title0 || '';
  titleIn.addEventListener('input', () => { titleDirty = true; });
  titleIn.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); saveBtn()?.click(); } });

  // Notiz
  const noteIn = h('textarea.input.cd-note', { rows: 2, maxlength: 300, placeholder: multi && note0 === null ? 'Unterschiedlich – leer lassen = unverändert' : 'z. B. bwl, Arzttermin, Berufsschule …', 'aria-label': 'Notiz' });
  noteIn.value = note0 || '';
  noteIn.addEventListener('input', () => { noteDirty = true; });

  // Markierung
  const marks = markColors(state);
  const markRow = h('div.cd-marks');
  const paintMarks = () => {
    markRow.replaceChildren(
      ...marks.map((m, i) => h('button.cd-mark', { type: 'button', dataset: { mark: m.id }, style: `--mk:${m.color}`, 'aria-pressed': String(mark === m.id), title: m.label || 'Markierung ' + (i + 1),
        onclick: () => { mark = mark === m.id ? '' : m.id; markDirty = true; paintMarks(); } }, h('i.cd-dot'), m.label || String(i + 1))),
      h('button.cd-mark.cd-nomark', { type: 'button', dataset: { mark: '' }, 'aria-pressed': String(mark === ''), onclick: () => { mark = ''; markDirty = true; paintMarks(); } }, '✕ keine'));
  };
  paintMarks();

  // Einsatz-Apotheke
  let phSel = null;
  if (o.pharmacy) {
    phSel = h('select.input.cd-ph', { 'aria-label': 'Einsatz in Apotheke', onchange: () => { phDirty = true; } },
      o.pharmacy.options.map((x) => h('option', { value: x.value, selected: String(x.value) === String(o.pharmacy.value || '') || null }, x.label)));
  }

  // ---- Teil 1: Was ist an dem Tag? ----
  const MODES = [...(multi ? [['keep', code0 === null ? 'Unverändert lassen' : 'Unverändert lassen']] : []), ['plan', multi ? 'Wie im Wochenplan' : `Wie geplant${planned ? ' (' + planned + ')' : ' (frei)'}`], ['work', '💼 Arbeitet'], ['away', '🚫 Fehlt'], ['other', '… weitere Kürzel']];
  function paintMode() {
    modeBox.replaceChildren(h('div.cd-title', 'Was ist an diesem Tag?'),
      seg('.cd-modes', MODES, st.mode, (v) => { st.mode = v; codeDirty = true; autoSign(); paint(); }));
    detail.replaceChildren();
    if (st.mode === 'work') {
      detail.append(h('div.cd-sub', 'Arbeitet am'), seg('.cd-works', WORKS, st.work, (v) => { st.work = v; codeDirty = true; autoSign(); paint(); }));
    } else if (st.mode === 'away') {
      detail.append(h('div.cd-sub', 'Fehlt am'), seg('.cd-parts', PARTS, st.part, (v) => { st.part = v; codeDirty = true; paint(); }));
    } else if (st.mode === 'other') {
      const known = new Set([...Object.values(WORK), ...Object.values(AWAY), ...QUICK_SET]);
      const list = state.codes.filter((c) => !known.has(c.id));
      detail.append(h('div.cd-sub', 'Kürzel wählen'), list.length ? h('div.cd-codes', list.map((c) => h('button.cd-code', {
        type: 'button', dataset: { code: c.id }, 'aria-pressed': String(st.other === c.id), style: { background: c.color, color: c.text || '#000' }, title: c.label,
        onclick: () => { st.other = c.id; codeDirty = true; paint(); },
      }, h('b', c.id), ' ', c.label))) : h('div.cd-sd', 'Keine weiteren Kürzel angelegt.'));
    }
  }
  function autoSign() {
    // Vorschlag für das Vorzeichen, solange der Nutzer es nicht selbst gewählt hat
    if (signTouched || hIn.value.trim()) return;
    if (st.mode === 'work' && !multi) { const add = HALF[WORK[st.work]].some((x) => !HALF[planned || ''].includes(x)); if (add) neg = false; }
    if (st.mode === 'away') neg = true;
    paintHours();
  }
  function paintInfo() {
    const c = codeOf();
    info.className = 'cd-info';
    if (c === null) { info.textContent = 'Das Kürzel bleibt bei allen markierten Feldern, wie es ist.'; return; }
    if (multi) { info.textContent = c ? `Alle markierten Felder bekommen „${c}“ (${state.codes.find((x) => x.id === c)?.label || c}).` : 'Bei allen markierten Feldern gilt wieder der Wochenplan.'; return; }
    const now = HALF[WORK[st.work]] || [];
    if (st.mode === 'work') {
      const plus = now.filter((x) => !HALF[planned].includes(x)), minus = HALF[planned].filter((x) => !now.includes(x)), nm = { vm: 'Vormittag', nm: 'Nachmittag' };
      if (!plus.length && !minus.length) { info.textContent = '= laut Wochenplan.'; return; }
      info.classList.add('cd-extra');
      info.textContent = [plus.length ? `➕ Außerplanmäßig: arbeitet zusätzlich ${plus.map((x) => nm[x]).join(' und ')}.` : '', minus.length ? `➖ ${minus.map((x) => nm[x]).join(' und ')} frei (laut Plan eingeteilt).` : '', plus.length ? 'Überstunden können Sie unten dazu eintragen.' : ''].filter(Boolean).join(' ');
      return;
    }
    if (st.mode === 'away') {
      info.textContent = !planned ? 'Hinweis: Laut Wochenplan arbeitet die Person an diesem Tag ohnehin nicht.' : 'Den Grund (z. B. „bwl“) können Sie oben als Terminnamen eintragen – er steht dann im Planer. Minusstunden können Sie unten dazu eintragen.';
      return;
    }
    if (st.mode === 'q') {
      const d = state.codes.find((x) => x.id === st.q);
      if (codeDirty) { info.classList.add('cd-pick'); info.textContent = `Ausgewählt: ${d?.label || st.q} („${st.q}“). Zum Eintragen unten auf „💾 Speichern“ klicken.`; return; }
      info.textContent = `Eingetragen: ${d?.label || st.q} („${st.q}“). Ändern über die Schnellauswahl oben oder „Was ist an diesem Tag?“.`;
      return;
    }
    info.textContent = st.mode === 'plan' ? (shared ? 'Hier steht ein Eintrag aus dem Urlaubskalender. Ändern oder löschen Sie ihn hier, fragt das Programm, ob er auch im Urlaubskalender geändert werden soll.' : 'Es gilt der Wochenplan.') : '';
  }
  function paint() { paintMode(); paintInfo(); paintQuick(); }
  // ab 7.66: gedrückter Knopf der Schnellauswahl = was beim Speichern eingetragen wird
  function paintQuick() {
    for (const b of body.querySelectorAll('.cd-qc, .cd-qh')) b.setAttribute('aria-pressed', String(st.mode === 'q' && (codeDirty || !shared) && st.q === b.dataset.code));
    body.closest('.modal')?.querySelector('.cd-save')?.classList.toggle('cd-save-hint', codeDirty);
  }

  // ---- Kopf ----
  const head = h('div.cd-head', h('strong', o.title), o.sub ? h('span.cd-sd', ' · ' + o.sub) : null);
  if (o.skip) {
    const cb = h('input', { type: 'checkbox', checked: o.skip.value || null, onchange: (e) => o.skip.onChange(e.target.checked) });
    head.append(h('label.cd-skip', cb, ' Freie Tage, Sonn- & Feiertage überspringen (bei Urlaub, Krank …)'));
  }

  // Aufräumen (mehrere Felder)
  let closeFn = null;
  const clean = multi ? h('div.cd-sec.cd-clean', h('div.cd-title', 'Aufräumen ', h('span.cd-sd', `(${cells.length} Felder – der Wochenplan bleibt immer)`)),
    h('div.cd-cleanrow',
      h('button.btn.btn-small.cd-clr', { type: 'button', dataset: { what: 'mark' }, onclick: () => closeFn({ action: 'clear', what: 'mark' }) }, '🏷 Alle Markierungen löschen'),
      h('button.btn.btn-small.cd-clr', { type: 'button', dataset: { what: 'hours' }, onclick: () => closeFn({ action: 'clear', what: 'hours' }) }, '⏱ Alle Stunden löschen'),
      h('button.btn.btn-small.cd-clr', { type: 'button', dataset: { what: 'note' }, onclick: () => closeFn({ action: 'clear', what: 'note' }) }, '📝 Alle Notizen löschen'),
      h('button.btn.btn-small.cd-clr', { type: 'button', dataset: { what: 'title' }, onclick: () => closeFn({ action: 'clear', what: 'title' }) }, '🔤 Alle Terminnamen löschen'),
      h('button.btn.btn-small.btn-danger.cd-clr', { type: 'button', dataset: { what: 'all' }, onclick: () => closeFn({ action: 'clear', what: 'all' }) }, '🧹 Alles löschen (Wochenplan gilt)'))) : null;

  // Schnellauswahl: ab 7.66 (Wunsch des Nutzers) wählt ein Klick nur aus – eingetragen wird erst mit „💾 Speichern“
  const quickPick = (c) => { st.mode = 'q'; st.q = c; codeDirty = true; paint(); };
  const has = (c) => !!c && state.codes.some((x) => x.id === c);
  const qBtn = (cls, c, label, tip) => {
    const def = state.codes.find((x) => x.id === c);
    return h('button' + cls, { type: 'button', dataset: { code: c }, title: tip + (multi ? ` (${cells.length} Felder)` : ''), 'aria-pressed': String(!shared && code0 === c),
      style: def ? `--qc:${def.color};--qt:${def.text || '#000'}` : '', onclick: () => quickPick(c) }, label);
  };
  const quickRow = h('div.cd-sec.cd-quickpick', h('div.cd-title', 'Schnellauswahl ', h('span.cd-sd', '(auswählen, dann „💾 Speichern“ · ½ V / ½ N = halber Tag)')),
    h('div.cd-qrow', QUICK_CODES.filter(([c]) => has(c)).map(([c, label, v, n]) => h('div.cd-qg', { dataset: { code: c } },
      qBtn('.cd-qc', c, label, `${label.replace(/^\S+\s/, '')} – ganzer Tag (mit „Speichern“ eintragen)`),
      has(v) || has(n) ? h('div.cd-qhs', has(v) ? qBtn('.cd-qh', v, '½ V', `${label.replace(/^\S+\s/, '')} nur vormittags`) : null, has(n) ? qBtn('.cd-qh', n, '½ N', `${label.replace(/^\S+\s/, '')} nur nachmittags`) : null) : null))));
  const titleBox = h('div.cd-sec.cd-tbox', h('label.cd-title', 'Terminname ', h('span.cd-sd', '(optional – steht im Planer statt des Kürzels)')), titleIn);
  body.append(...[head, titleBox, quickRow, modeBox, detail, info, hoursBox,
    h('div.cd-sec', h('div.cd-title', 'Notiz'), noteIn),
    h('div.cd-sec', h('div.cd-title', 'Markierung'), markRow),
    phSel ? h('div.cd-sec', h('div.cd-title', 'Einsatz in'), phSel) : null,
    clean].filter(Boolean));
  paint(); paintHours();

  const buildPatch = () => {
    const r = readHours();
    if (r.err) { hMsg.classList.add('err'); hIn.focus(); return null; }
    const p = {};
    const c = codeOf();
    if (c !== null && (!multi || codeDirty) && (multi || shared || c !== (code0 || ''))) p.code = c;
    if (!multi || hoursDirty) { if (!(multi && r.empty && hours0 === null && !hoursDirty)) p.hours = r.v; }
    if (!multi || noteDirty) { const t = noteIn.value.trim().slice(0, 300); if (!(multi && !t && note0 === null && !noteDirty)) p.note = t; }
    if (!multi || titleDirty) { const t = titleIn.value.replace(/\s+/g, ' ').trim().slice(0, TITLE_MAX); if (!(multi && !t && title0 === null && !titleDirty)) p.title = t; }
    if (!multi || markDirty) p.mark = mark || '';
    if (phSel && (!multi || phDirty)) p.pharmacyId = phSel.value;
    if (!multi) { // nur Geändertes zurückgeben
      if (p.hours === (hours0 || 0)) delete p.hours;
      if (p.note === (note0 || '')) delete p.note;
      if (p.title === (title0 || '')) delete p.title;
      if (p.mark === (mark0 || '')) delete p.mark;
      if (phSel && p.pharmacyId === String(o.pharmacy.value || '')) delete p.pharmacyId;
    }
    return p;
  };
  let dlgEl = null;
  const saveBtn = () => dlgEl?.querySelector('.cd-save');
  const actions = [
    ...(!multi ? [{ label: '🗑 Eintrag löschen', kind: 'ghost', onClick: () => ({ action: 'clear', what: 'all' }) }] : []),
    ...(!multi && o.onRef ? [{ label: '📝 In Monatsnotiz verweisen', kind: 'ghost', onClick: () => ({ action: 'ref' }) }] : []),   // ab 7.67
    { label: 'Abbrechen', kind: 'ghost', value: undefined },
    { label: '💾 Speichern', kind: 'primary', onClick: () => { const p = buildPatch(); if (!p) return false; return { action: 'save', patch: p }; } },
  ];
  const pr = modal({ title: multi ? `✏️ ${cells.length} Felder bearbeiten` : '✏️ Eintrag bearbeiten', wide: true,
    body: (close) => { closeFn = close; return body; }, actions });
  // Speichern-Knopf kennzeichnen, Fokus setzen
  setTimeout(() => {
    dlgEl = body.closest('.modal');
    if (!dlgEl) return;
    dlgEl.classList.add('cd-modal');
    dlgEl.parentElement?.classList.add('cd-backdrop');   // ab 7.62: Planer dahinter gut sichtbar
    makeMovable(dlgEl);
    const btns = dlgEl.querySelectorAll('.modal-actions .btn');
    btns[btns.length - 1]?.classList.add('cd-save');
    if (!multi) btns[0]?.classList.add('cd-del');
    dlgEl.querySelector('.modal-actions .btn:nth-child(2)')?.classList.toggle('cd-ref', !multi && !!o.onRef);
    if (o.focus === 'hours') { hIn.focus(); hIn.setSelectionRange(hIn.value.length, hIn.value.length); }
    else (dlgEl.querySelector('.cd-modes [aria-pressed="true"]') || dlgEl.querySelector('.cd-qrow [aria-pressed="true"]') || dlgEl.querySelector('.cd-modes .cd-opt'))?.focus();
  }, 40);
  return pr;
}

/** ab 7.62: Fenster an der Kopfzeile ziehen; die Stelle wird gemerkt (Doppelklick auf die Kopfzeile = wieder in die Mitte) */
function makeMovable(dlg) {
  const bar = dlg.querySelector('.modal-head'); if (!bar) return;
  bar.classList.add('cd-drag');
  bar.title = 'Zum Verschieben hier ziehen · Doppelklick: wieder in die Mitte';
  let x = 0, y = 0;
  const clamp = () => {
    const r = dlg.getBoundingClientRect(), bx = r.left - x, by = r.top - y;   // Lage ohne Verschiebung
    const minX = -bx - r.width + 120, maxX = innerWidth - bx - 120, minY = -by, maxY = innerHeight - by - 48;
    x = Math.round(Math.min(maxX, Math.max(minX, x))); y = Math.round(Math.min(maxY, Math.max(minY, y)));
  };
  const set = () => { dlg.style.translate = x || y ? `${x}px ${y}px` : ''; dlg.dataset.pos = `${x},${y}`; };
  const p0 = posGet(); if (p0) { x = p0.x; y = p0.y; set(); clamp(); set(); }
  let drag = null;
  bar.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || e.target.closest('button, input, select, a')) return;
    e.preventDefault();
    drag = { sx: e.clientX - x, sy: e.clientY - y, id: e.pointerId };
    try { bar.setPointerCapture(e.pointerId); } catch { /* egal */ }
    dlg.classList.add('cd-moving');
  });
  bar.addEventListener('pointermove', (e) => { if (!drag) return; x = e.clientX - drag.sx; y = e.clientY - drag.sy; clamp(); set(); });
  const end = () => { if (!drag) return; drag = null; dlg.classList.remove('cd-moving'); posSet(x || y ? { x, y } : null); };
  bar.addEventListener('pointerup', end); bar.addEventListener('pointercancel', end);
  bar.addEventListener('dblclick', (e) => { if (e.target.closest('button')) return; x = 0; y = 0; set(); posSet(null); });
}
