// Verbindung zum Hauptprogramm „Kalender Apotheke“: Termine und Geburtstage von heute und morgen werden dem
// Hauptprogramm gemeldet, damit es zur richtigen Zeit erinnert (Bereich 👔 Chefkalender in den Benachrichtigungen).
// Es wird NUR gemeldet, solange der Chefkalender entsperrt ist; gespeichert wird davon nichts auf X:.
import * as store from './store.js';
import * as D from './dates.js';
import { dayInfo } from './engine.js';

const host = store.hostApi();
let last = '';

function collect() {
  const s = store.get();
  if (!s) return null;
  const out = [];
  const t = D.today();
  for (let i = 0; i <= 1; i++) {
    const iso = D.addDays(t, i);
    let info;
    try { info = dayInfo(s, iso); } catch (e) { console.warn('Chefkalender: Tag nicht lesbar', e); continue; }
    for (const e of info.events || []) {
      out.push({ kind: 'ev', id: String(e.id || ''), iso, time: /^\d{1,2}:\d{2}$/.test(e.time || '') ? e.time.padStart(5, '0') : '', title: String(e.title || 'Termin').slice(0, 200), note: String(e.note || '').slice(0, 300), imp: /wichtig/i.test(e.title || '') && !/unwichtig/i.test(e.title || '') });
    }
    for (const b of info.birthdays || []) {
      out.push({ kind: 'bd', id: String(b.staffId || b.id || b.name || ''), iso, time: '', title: String(b.name || '') + (b.age ? ` (${b.age})` : ''), note: '', imp: false });
    }
  }
  return out;
}

function push() {
  if (!host || typeof host.events !== 'function') return;
  const list = collect();
  const sig = JSON.stringify(list);
  if (sig === last) return;
  last = sig;
  try { host.events(list); } catch (e) { console.warn('Chefkalender: Meldung an das Hauptprogramm', e); }
}

/* ab 7.44: Termine mit „📅 Auch im Personalkalender anzeigen“ an das Hauptprogramm geben (es gleicht die Liste ab:
   neu → anlegen, geändert → ändern, weg/ausgeschaltet → löschen). Private Termine nie. */
let lastShare = '';
function shareList() {
  const s = store.get();
  if (!s || !Array.isArray(s.events)) return null;
  return s.events.filter((e) => e && e.toMain && !e.private && e.category !== 'privat' && e.id && e.date).slice(0, 500).map((e) => ({
    cid: String(e.id), title: String(e.title || ''), date: e.date, endDate: e.endDate || '', time: e.time || '', endTime: e.endTime || '',
    note: String(e.note || ''), repeat: e.repeat || 'none', repeatUntil: e.repeatUntil || '', exDates: Array.isArray(e.exDates) ? e.exDates : [], for: Array.isArray(e.mainFor) ? e.mainFor : [] }));
}
function pushShare(force) {
  if (!host || typeof host.share !== 'function' || store.needsUnlock() || store.security.isReadOnly()) return;
  const list = shareList(); if (!list) return;
  const sig = JSON.stringify(list);
  if (sig === lastShare && !force) return;
  lastShare = sig;
  try { host.share(list); } catch (e) { console.warn('Chefkalender: Termine an den Personalkalender', e); }
}

if (host) {
  store.subscribe(() => setTimeout(() => { push(); pushShare(); }, 0));
  setInterval(() => { push(); pushShare(true); }, 60000);   // Tageswechsel; Abgleich, falls ein anderer PC etwas verändert hat
}
