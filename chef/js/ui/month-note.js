/**
 * ab 7.67 (Wunsch des Nutzers): Monatsnotiz wie in Word (fett, kursiv, unterstrichen, Farbe, Textmarker, Listen)
 * mit Verweisen auf Felder/Tage im Arbeitsplaner – im Planer, im Chefkalender und in der Übersicht dieselbe Notiz.
 *
 * Daten (nur Ergänzung, rückwärtskompatibel):
 *   monthNotes[JJJJ-MM]      = reiner Text (wie bisher; ältere Stände, Excel-Import, Druck lesen ihn weiter)
 *   monthNotesRich[JJJJ-MM]  = { html, text } – gilt nur, solange text === monthNotes[JJJJ-MM]
 *                              (hat jemand den reinen Text anders geändert, z. B. ein Excel-Import, gilt der Text)
 * Verweis im HTML: <a class="mn-ref" data-d="JJJJ-MM-TT" data-s="<Mitarbeiter-ID oder leer>">📍 …</a>
 */
import { h, esc } from './dom.js';
import * as D from '../core/dates.js';

const ISO = /^\d{4}-\d{2}-\d{2}$/;
const SID = /^[A-Za-z0-9_\-]{1,80}$/;
const COLOR = /^(#[0-9a-f]{3,8}|rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*(,\s*[\d.]+\s*)?\))$/i;
const BLOCK = new Set(['P', 'DIV', 'LI', 'UL', 'OL']);
const KEEP = new Set(['P', 'DIV', 'BR', 'B', 'STRONG', 'I', 'EM', 'U', 'S', 'SPAN', 'UL', 'OL', 'LI', 'A', 'FONT']);
export const NOTE_MAX = 20000;   // Zeichen HTML je Monat

export const TEXT_COLORS = [['#111827', 'Schwarz'], ['#dc2626', 'Rot'], ['#ea580c', 'Orange'], ['#16a34a', 'Grün'], ['#2563eb', 'Blau'], ['#7c3aed', 'Lila']];
export const MARK_COLORS = [['#fef08a', 'Gelb'], ['#bbf7d0', 'Grün'], ['#bfdbfe', 'Blau'], ['#fecaca', 'Rot'], ['', 'Kein Textmarker']];

/** HTML säubern: nur erlaubte Elemente/Attribute, Verweise nur mit gültigem Datum */
export function sanitize(html) {
  const doc = new DOMParser().parseFromString(`<div>${String(html || '')}</div>`, 'text/html');
  const out = document.createElement('div');
  const walk = (src, dst) => {
    for (const n of [...src.childNodes]) {
      if (n.nodeType === 3) { dst.append(document.createTextNode(n.nodeValue)); continue; }
      if (n.nodeType !== 1) continue;
      const tag = n.tagName;
      if (!KEEP.has(tag)) { walk(n, dst); continue; }   // unbekannt: Inhalt behalten, Hülle weg
      if (tag === 'A') {
        const d = n.getAttribute('data-d') || '', s = n.getAttribute('data-s') || '';
        if (!n.classList.contains('mn-ref') || !ISO.test(d) || (s && !SID.test(s))) { walk(n, dst); continue; }
        const a = document.createElement('a');
        a.className = 'mn-ref'; a.setAttribute('data-d', d); if (s) a.setAttribute('data-s', s);
        a.setAttribute('contenteditable', 'false'); a.setAttribute('href', '#');
        a.textContent = (n.textContent || '').slice(0, 120);
        dst.append(a); continue;
      }
      let el;
      if (tag === 'FONT') {   // ältere Befehle der Werkzeugleiste: <font color> → <span style>
        el = document.createElement('span');
        const c = n.getAttribute('color'); if (c && COLOR.test(c)) el.style.color = c;
      } else {
        el = document.createElement(tag === 'STRONG' ? 'b' : tag === 'EM' ? 'i' : tag.toLowerCase());
        if (tag === 'SPAN') {
          const c = n.style?.color, b = n.style?.backgroundColor, fw = n.style?.fontWeight, fs = n.style?.fontStyle, td = n.style?.textDecorationLine || n.style?.textDecoration || '';
          if (c && COLOR.test(c)) el.style.color = c;
          if (b && COLOR.test(b) && b !== 'transparent') el.style.backgroundColor = b;
          if (fw === 'bold' || Number(fw) >= 600) el.style.fontWeight = '700';
          if (fs === 'italic') el.style.fontStyle = 'italic';
          if (/underline/.test(td)) el.style.textDecoration = 'underline';
        }
      }
      walk(n, el);
      if (el.tagName === 'SPAN' && !el.getAttribute('style')) { dst.append(...el.childNodes); continue; }
      dst.append(el);
    }
  };
  walk(doc.body.firstChild || doc.body, out);
  let s = out.innerHTML.replace(/(<br>\s*)+$/i, '');
  if (s.length > NOTE_MAX) s = s.slice(0, NOTE_MAX);
  return s;
}

/** reiner Text aus dem HTML (für monthNotes, Druck, Suche, ältere Programmstände) */
export function toText(html) {
  const doc = new DOMParser().parseFromString(`<div>${String(html || '')}</div>`, 'text/html');
  let t = '';
  const walk = (n) => {
    for (const c of n.childNodes) {
      if (c.nodeType === 3) { t += c.nodeValue.replace(/\u00a0/g, ' '); continue; }
      if (c.nodeType !== 1) continue;
      if (c.tagName === 'BR') { t += '\n'; continue; }
      const block = BLOCK.has(c.tagName);
      if (block && t && !t.endsWith('\n')) t += '\n';
      if (c.tagName === 'LI') t += '• ';
      walk(c);
      if (block && !t.endsWith('\n')) t += '\n';
    }
  };
  walk(doc.body.firstChild || doc.body);
  return t.replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').trim();
}

const cleanCache = new Map();
function clean(html) {
  let v = cleanCache.get(html);
  if (v === undefined) { v = sanitize(html); if (cleanCache.size > 100) cleanCache.clear(); cleanCache.set(html, v); }
  return v;
}
/** gültiges HTML der Notiz (reiner Text früherer Versionen wird in Absätze umgewandelt) */
export function noteHtml(state, ym) {
  const text = state.monthNotes?.[ym] || '';
  const r = state.monthNotesRich?.[ym];
  if (r && typeof r.html === 'string' && r.text === text) return clean(r.html);   // aus der Datei: immer gesäubert anzeigen
  return text ? text.split('\n').map((l) => `<p>${esc(l) || '<br>'}</p>`).join('') : '';
}

/** Speichern (nur, wenn sich etwas geändert hat) – schreibt Text und HTML gemeinsam */
export function saveNote(store, state, ym, html, label) {
  const clean = sanitize(html), text = toText(clean);
  if (clean === noteHtml(state, ym) || (!text && !noteHtml(state, ym))) return false;
  store.update((d) => {
    d.monthNotes ||= {};
    if (text) d.monthNotes[ym] = text; else delete d.monthNotes[ym];
    d.monthNotesRich ||= {};
    if (text) d.monthNotesRich[ym] = { html: clean, text }; else delete d.monthNotesRich[ym];
  }, label || `Monatsnotiz ${monthName(ym)} geändert`);
  return true;
}

export function monthName(ym) { return `${D.MONTHS[Number(ym.slice(5, 7)) - 1]} ${ym.slice(0, 4)}`; }

/** Verweise einer Notiz: [{iso, sid, label}] (zwischengespeichert je HTML) */
const refCache = new Map();
export function noteRefs(state, ym) {
  const html = noteHtml(state, ym);
  if (!html.includes('mn-ref')) return [];
  if (refCache.has(html)) return refCache.get(html);
  const doc = new DOMParser().parseFromString(`<div>${html}</div>`, 'text/html');
  const list = [...doc.querySelectorAll('a.mn-ref')].map((a) => ({ iso: a.getAttribute('data-d'), sid: a.getAttribute('data-s') || '', label: a.textContent })).filter((r) => ISO.test(r.iso));
  if (refCache.size > 200) refCache.clear();
  refCache.set(html, list);
  return list;
}

/** Text des Verweises, z. B. „📍 Mi 12.01. · Pia Pta“ bzw. „📍 Mi 12.01. (ganzer Tag)“ */
export function refLabel(iso, st) {
  const wd = D.WEEKDAYS_SHORT[D.weekday(iso)];
  const dm = `${iso.slice(8, 10)}.${iso.slice(5, 7)}.`;
  return `📍 ${wd} ${dm}${st ? ' · ' + (st.name || st.short || '') : ' (ganzer Tag)'}`;
}

/** Verweis ans Ende der Notiz anhängen und speichern; gibt true zurück, wenn er neu ist */
export function insertRef(store, state, ym, iso, st) {
  const html = noteHtml(state, ym);
  const sid = st?.id || '';
  if (noteRefs(state, ym).some((r) => r.iso === iso && r.sid === sid)) return false;
  const a = `<a class="mn-ref" data-d="${iso}"${sid ? ` data-s="${esc(sid)}"` : ''} contenteditable="false" href="#">${esc(refLabel(iso, st))}</a>`;
  saveNote(store, state, ym, `${html}<p>${a}&nbsp;</p>`, `Verweis in der Monatsnotiz: ${refLabel(iso, st).slice(3)}`);
  return true;
}

/**
 * Editor mit Werkzeugleiste. o: { state, store, ym, onRef(ref), placeholder, focusEnd, compact }
 * Gespeichert wird beim Verlassen des Feldes (wie vorher die Textbox).
 */
export function richNote(o) {
  const { state, store, ym } = o;
  try { document.execCommand('styleWithCSS', false, true); } catch { /* egal */ }
  const ed = h('div.mn-ed', { contenteditable: 'true', role: 'textbox', 'aria-multiline': 'true', 'aria-label': `Monatsnotiz ${monthName(ym)}`, 'data-ph': o.placeholder || 'Wichtige Informationen für diesen Monat …', spellcheck: 'true' });
  ed.innerHTML = noteHtml(state, ym);
  const save = () => saveNote(store, state, ym, ed.innerHTML);
  const cmd = (c, v = null) => { ed.focus(); document.execCommand(c, false, v); upd(); };
  const btn = (label, title, fn, cls = '') => h('button.mn-b' + cls, { type: 'button', title, 'aria-label': title, onmousedown: (e) => e.preventDefault(), onclick: fn }, label);
  const sw = (list, title, fn, cls) => h('span.mn-sws', { role: 'group', 'aria-label': title }, list.map(([c, n]) => h('button.mn-sw' + cls, {
    type: 'button', title: `${title}: ${n}`, 'aria-label': `${title}: ${n}`, dataset: { c }, style: c ? (cls === '.mn-fg' ? `color:${c}` : `background:${c}`) : '',
    onmousedown: (e) => e.preventDefault(), onclick: () => fn(c),
  }, cls === '.mn-fg' ? 'A' : c ? '' : '✕')));
  const bB = btn(h('b', 'F'), 'Fett (Strg+B)', () => cmd('bold'), '.mn-bold');
  const bI = btn(h('i', 'K'), 'Kursiv (Strg+I)', () => cmd('italic'), '.mn-italic');
  const bU = btn(h('u', 'U'), 'Unterstrichen (Strg+U)', () => { cmd('underline'); bU.setAttribute('aria-pressed', String(document.queryCommandState('underline'))); }, '.mn-under');
  const upd = () => {
    const q = (c) => { try { return document.queryCommandState(c); } catch { return false; } };
    const n = document.getSelection()?.anchorNode || null;
    const inEd = ed.contains(n) && document.activeElement === ed;
    // Unterstrichen: am Text selbst prüfen (queryCommandState meldet es neben einem Verweis fälschlich)
    let under = false;
    for (let el = n && (n.nodeType === 1 ? n : n.parentElement); el && el !== ed; el = el.parentElement) {
      if (el.tagName === 'A') { under = false; break; }
      if (el.tagName === 'U' || /underline/.test(el.style?.textDecoration || '')) { under = true; break; }
    }
    bB.setAttribute('aria-pressed', String(inEd && q('bold'))); bI.setAttribute('aria-pressed', String(inEd && q('italic'))); bU.setAttribute('aria-pressed', String(inEd && under));
  };
  const bar = h('div.mn-bar', { role: 'toolbar', 'aria-label': 'Formatieren' },
    bB, bI, bU, h('span.mn-sep'),
    h('span.mn-lbl', 'Farbe'), sw(TEXT_COLORS, 'Schriftfarbe', (c) => cmd('foreColor', c), '.mn-fg'), h('span.mn-sep'),
    h('span.mn-lbl', 'Marker'), sw(MARK_COLORS, 'Textmarker', (c) => cmd('hiliteColor', c || 'inherit'), '.mn-hl'), h('span.mn-sep'),
    btn('• Liste', 'Aufzählung', () => cmd('insertUnorderedList'), '.mn-ul'),
    btn('1. Liste', 'Nummerierte Liste', () => cmd('insertOrderedList'), '.mn-ol'),
    btn('⌫ Format', 'Formatierung entfernen', () => { cmd('removeFormat'); cmd('hiliteColor', 'inherit'); }, '.mn-clr'));
  ed.addEventListener('blur', () => setTimeout(() => { if (!ed.contains(document.activeElement)) { save(); upd(); } }, 0));
  ed.addEventListener('keyup', upd); ed.addEventListener('mouseup', upd);
  ed.addEventListener('keydown', (e) => { if (e.key === 'Escape') ed.blur(); e.stopPropagation(); });
  ed.addEventListener('paste', (e) => {   // Einfügen: nur erlaubte Formatierung übernehmen
    const html = e.clipboardData?.getData('text/html'), txt = e.clipboardData?.getData('text/plain');
    e.preventDefault();
    if (html) document.execCommand('insertHTML', false, sanitize(html));
    else if (txt) document.execCommand('insertText', false, txt);
  });
  // Klick auf einen Verweis: zum Planer springen (nicht den Text bearbeiten)
  const refClick = (e) => {
    const a = e.target.closest?.('a.mn-ref'); if (!a) return;
    e.preventDefault(); e.stopPropagation();
    if (e.type !== 'click') return;
    save();
    o.onRef?.({ iso: a.getAttribute('data-d'), sid: a.getAttribute('data-s') || '' });
  };
  ed.addEventListener('mousedown', refClick); ed.addEventListener('click', refClick);
  const box = h('div.mn-box' + (o.compact ? '.mn-compact' : ''), bar, ed);
  box.mnSave = save; box.mnEd = ed;
  if (o.focusEnd) setTimeout(() => focusEnd(ed), 30);
  return box;
}

export function focusEnd(ed) {
  if (!ed?.isConnected) return;
  ed.focus();
  const r = document.createRange(); r.selectNodeContents(ed); r.collapse(false);
  const s = getSelection(); s.removeAllRanges(); s.addRange(r);
}

/** Verweise im Editor kurz gelb hervorheben (Sprung aus dem Planer) und hinscrollen */
export function flashRef(box, iso, sid) {
  const list = [...(box?.querySelectorAll('a.mn-ref') || [])].filter((a) => a.getAttribute('data-d') === iso && (!sid || (a.getAttribute('data-s') || '') === sid || !a.getAttribute('data-s')));
  if (!list.length) return false;
  list[0].scrollIntoView({ block: 'center', behavior: 'smooth' });
  for (const a of list) { a.classList.remove('mn-flash'); void a.offsetWidth; a.classList.add('mn-flash'); clearTimeout(a.mnT); a.mnT = setTimeout(() => a.classList.remove('mn-flash'), 2500); }
  return true;
}
