// Verbindung zum Hauptprogramm „Kalender Apotheke“: Termine und Geburtstage von heute und morgen werden dem
// Hauptprogramm gemeldet, damit es zur richtigen Zeit erinnert (Bereich 👔 Chefkalender in den Benachrichtigungen).
// Es wird NUR gemeldet, solange der Chefkalender entsperrt ist; gespeichert wird davon nichts auf X:.
import { EMBED } from './embed.js';
import { suggestType } from '../views/duties.js';
import * as SH from './shared.js';
import * as store from './store.js';
import * as D from './dates.js';
import { dayInfo, accounts, getCode, dayStatus, plannedCode, WORK_REPEATS } from './engine.js';
import { nextOccurrence } from '../views/events.js';

const host = store.hostApi();
let last = '';

function collect() {
  const s = store.get();
  if (!s) return null;
  const out = [];
  const t = D.today();
  // ab 7.63: drei Tage (Erinnerung „1 Tag vorher“ bzw. „2 Tage vorher“ je Termin), dazu die eigene Erinnerung des Termins
  const remOf = (v) => (v === undefined || v === null || v === '' ? null : Number.isFinite(Number(v)) ? Number(v) : null);
  for (let i = 0; i <= 2; i++) {
    const iso = D.addDays(t, i);
    let info;
    try { info = dayInfo(s, iso); } catch (e) { console.warn('Chefkalender: Tag nicht lesbar', e); continue; }
    for (const e of info.events || []) {
      if (e.date !== iso && e.endDate && e.repeat === 'none') continue;   // mehrtägig: nur am ersten Tag erinnern
      const cl = Array.isArray(e.checklist) ? e.checklist.filter((c) => c && c.text) : [];
      const ck = (e.checks && e.checks[iso]) || {};
      out.push({ kind: 'ev', id: String(e.id || ''), iso, time: /^\d{1,2}:\d{2}$/.test(e.time || '') ? e.time.padStart(5, '0') : '', title: String(e.title || 'Termin').slice(0, 200), note: String(e.note || '').slice(0, 300), imp: /wichtig/i.test(e.title || '') && !/unwichtig/i.test(e.title || ''),
        rem: remOf(e.remind), rem2: remOf(e.remind2), cl: cl.length, clOpen: cl.filter((c) => !ck[c.id]).length, done: !!(e.done && e.done[iso]) });
    }
    if (i > 1) continue;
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
  const one = (e) => ({
    cid: String(e.id), title: String(e.title || ''), date: e.date, endDate: e.endDate || '', time: e.time || '', endTime: e.endTime || '',
    note: String(e.note || ''), repeat: e.repeat || 'none', repeatUntil: e.repeatUntil || '', exDates: Array.isArray(e.exDates) ? e.exDates : [], for: Array.isArray(e.mainFor) ? e.mainFor : [] });
  const out = [];
  for (const e of s.events.filter((e) => e && e.toMain && !e.private && e.category !== 'privat' && e.id && e.date).slice(0, 500)) {
    if (!WORK_REPEATS.has(e.repeat)) { out.push(one(e)); continue; }
    // ab 7.63: „erster/letzter Werktag im Monat“ kennt der Personalkalender nicht – jedes Vorkommen (60 Tage zurück bis 400 Tage voraus) einzeln
    const t = D.today(), to = D.addDays(t, 400);
    let p = D.addDays(t, -60);
    for (let g = 0; g < 20; g++) {
      const at = nextOccurrence(e, p, s); if (!at || at > to) break;
      if (!(Array.isArray(e.exDates) && e.exDates.includes(at))) out.push({ ...one(e), cid: String(e.id) + '|' + at, date: at, endDate: '', repeat: 'none', repeatUntil: '', exDates: [] });
      p = D.addDays(at, 1);
    }
  }
  return out.slice(0, 1000);
}
function pushShare(force) {
  if (!host || typeof host.share !== 'function' || store.needsUnlock() || store.security.isReadOnly()) return;
  const list = shareList(); if (!list) return;
  const sig = JSON.stringify(list);
  if (sig === lastShare && !force) return;
  lastShare = sig;
  try { host.share(list); } catch (e) { console.warn('Chefkalender: Termine an den Personalkalender', e); }
}

/* ab 7.46: Urlaub/Fortbildung, die der Chef im Planer einträgt, in den Urlaubskalender (Krank nie) */
let lastVac = '';
function pushVac(force) {
  if (!host || typeof host.vacFromChef !== 'function' || store.needsUnlock() || store.security.isReadOnly()) return;
  const s = store.get(); if (!s || !SH.on(s)) return;
  const t = new Date(), iso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const list = SH.ownVacList(s, iso(new Date(t.getTime() - 400 * 864e5)), iso(new Date(t.getTime() + 730 * 864e5)));
  const sig = JSON.stringify(list);
  if (sig === lastVac && !force) return;
  lastVac = sig;
  try { host.vacFromChef(list); } catch (e) { console.warn('Chefkalender: Urlaub an den Urlaubskalender', e); }
}

/* ab 7.46: Notdienste der Hauptapotheke gemeinsam mit den 💊 Apothekenaufgaben (Abgleich im Hauptprogramm, hier nur ausführen) */
let lastDuty = '';
function pushDuty(force) {
  if (!host || typeof host.duties !== 'function' || store.needsUnlock() || store.security.isReadOnly()) return;
  const s = store.get(); if (!s || !SH.on(s)) return;
  const ph = SH.mainPharmacy(s), nameOf = (id) => { const st = id ? s.staff.find((x) => x.id === id) : null; return st ? st.shared || st.name || '' : ''; };
  const list = (s.duties || []).filter((d) => d && d.date && (d.pharmacyId || ph) === ph).map((d) => ({ date: d.date, apo: nameOf(d.apoId) }));
  const sig = JSON.stringify(list);
  if (sig === lastDuty && !force) return;
  lastDuty = sig;
  let plan = null;
  try { plan = host.duties(list); } catch (e) { console.warn('Chefkalender: Notdienste abgleichen', e); return; }
  if (plan && plan.busy) { lastDuty = ''; setTimeout(() => pushDuty(true), 800); return; }
  if (!plan || (!plan.add?.length && !plan.del?.length && !plan.apo?.length)) return;
  const idOf = (st0, name) => { if (!name) return ''; const st = st0.staff.find((x) => x.shared === name) || st0.staff.find((x) => x.name === name); return st ? st.id : ''; };
  store.update((d) => {
    d.duties ||= [];
    const del = new Set(plan.del || []);
    if (del.size) d.duties = d.duties.filter((x) => !(x && del.has(x.date) && (x.pharmacyId || ph) === ph));
    for (const a of plan.add || []) {
      if (d.duties.some((x) => x && x.date === a.date && (x.pharmacyId || ph) === ph)) continue;
      d.duties.push({ id: 'du_' + Math.random().toString(36).slice(2, 10), date: a.date, pharmacyId: ph, typeId: suggestType(d, a.date), apoId: idOf(d, a.apo), ptaId: '', driverId: '', note: '', shared: true });
    }
    for (const a of plan.apo || []) for (const x of d.duties) if (x && x.date === a.date && (x.pharmacyId || ph) === ph) x.apoId = idOf(d, a.apo);
  }, 'Notdienste aus den Apothekenaufgaben übernommen');
}

/* ab 7.55: EINE Zahl für die Urlaubstage (Wunsch des Nutzers) – verfügbare Tage je Person und Jahr (Anspruch + Vorjahr + Tausch)
   an den Urlaubskalender des Personals (nur Chef-Büro, nur im Arbeitsspeicher bzw. Zwischenspeicher dieses PCs) */
let lastDays = '';
function pushDays(force) {
  if (!host || typeof host.vacDays !== 'function' || store.needsUnlock()) return;
  const s = store.get(); if (!s || !SH.on(s)) return;
  const y = Number(D.today().slice(0, 4)), out = {};
  for (const st of s.staff) {
    if (!st.shared || st.sharedGone) continue;
    const o = {};
    for (const yy of [y - 1, y, y + 1]) {
      try { const a = accounts(s, st, yy); o[yy] = { av: Math.round((a.vacAvailable || 0) * 100) / 100, ent: a.entitlement || 0, carry: a.carryOver || 0, swap: a.vacSwap || 0 }; } catch (e) { /* Jahr nicht berechenbar */ }
    }
    out[st.shared] = o;
  }
  const sig = JSON.stringify(out);
  if (sig === lastDays && !force) return;
  lastDays = sig;
  try { host.vacDays(out); } catch (e) { console.warn('Chefkalender: Urlaubstage an den Urlaubskalender', e); }
}

/* ab 7.56: Wer ist an welchen GANZEN Tagen nicht da (Urlaub, Krank, Frei, Schule …) – ohne Grund – an das Hauptprogramm,
   damit dort bei den 🧹 Arbeitsbereichen automatisch die Vertretung zuständig ist (Wunsch des Nutzers; halbe Tage zählen als „da“).
   Nur verbundene Mitarbeiter, nur eigene Einträge des Chefkalenders, von vor 7 Tagen bis 400 Tage voraus. */
let lastAbs = '';
function pushAbs(force) {
  if (!host || typeof host.absent !== 'function' || store.needsUnlock()) return;
  const s = store.get(); if (!s || !SH.on(s)) return;
  const t = D.today(), from = D.addDays(t, -7), to = D.addDays(t, 400), out = {};
  for (const st of s.staff) {
    if (!st.shared || st.sharedGone) continue;
    const days = [];
    for (const [iso, e] of Object.entries(s.entries?.[st.id] || {})) {
      if (!e || !e.code || iso < from || iso > to) continue;
      const c = getCode(s, e.code);
      if (c && c.absent === 'full' && !c.request && c.vacation !== 0.5 && c.sick !== 0.5) days.push(iso);
    }
    if (days.length) out[st.shared] = days.sort();
  }
  const sig = JSON.stringify(out);
  if (sig === lastAbs && !force) return;
  lastAbs = sig;
  try { host.absent(out); } catch (e) { console.warn('Chefkalender: Fehltage an die Arbeitsbereiche', e); }
}

/* ab 7.60 (Wunsch des Nutzers): Abweichungen vom Wochenplan (z. B. „v“ außerplanmäßig, Krank, Frei, fehlt nur V/N) – OHNE Grund –
   an das Hauptprogramm, damit der Urlaubskalender dieselbe Besetzung zeigt. Je Tag 'w' + V + N (arbeitet genau so) bzw. 'a' + V + N
   (fehlt in diesen Hälften). Urlaub/Fortbildung (u, uv, un, ul, s) laufen weiter als Anträge über pushVac, Anfragen „?“ zählen nicht.
   Nur verbundene Mitarbeiter, nur eigene Einträge des Chefkalenders, von vor 60 Tagen bis 400 Tage voraus. */
let lastDay = '';
const VAC_SENT = new Set(['u', 'uv', 'un', 'ul', 's']);
function pushDayAdj(force) {
  if (!host || typeof host.dayAdj !== 'function' || store.needsUnlock()) return;
  const s = store.get(); if (!s || !SH.on(s)) return;
  const t = D.today(), from = D.addDays(t, -60), to = D.addDays(t, 400), out = {};
  const half = (c) => c === 't' ? [1, 1] : c === 'v' ? [1, 0] : c === 'n' ? [0, 1] : [0, 0];
  for (const st of s.staff) {
    if (!st.shared || st.sharedGone) continue;
    const days = {};
    for (const [iso, e] of Object.entries(s.entries?.[st.id] || {})) {
      if (!e || !e.code || iso < from || iso > to || VAC_SENT.has(e.code)) continue;
      const c = getCode(s, e.code);
      if (!c || c.request) continue;
      const plan = half(plannedCode(s, st, iso));
      if (c.work) {
        const ds = dayStatus(s, st, iso), now = [ds.vm ? 1 : 0, ds.nm ? 1 : 0];
        if (now[0] !== plan[0] || now[1] !== plan[1]) days[iso] = 'w' + now.join('');
      } else if (c.absent) {
        const off = c.absent === 'full' || !s.settings.partialAbsenceKeepsRest ? [1, 1] : c.absent === 'vm' ? [1, 0] : [0, 1];
        const hit = [off[0] & plan[0], off[1] & plan[1]];
        if (hit[0] || hit[1]) days[iso] = 'a' + hit.join('');
      }
    }
    if (Object.keys(days).length) out[st.shared] = days;
  }
  const sig = JSON.stringify(out);
  if (sig === lastDay && !force) return;
  lastDay = sig;
  try { host.dayAdj(out, from); } catch (e) { console.warn('Chefkalender: Abweichungen an den Urlaubskalender', e); }
}

if (host && !EMBED) {
  store.subscribe((st, meta) => setTimeout(() => { const f = !!(meta && meta.shared); push(); pushShare(); pushVac(f); pushDuty(f); pushDays(f); pushAbs(f); pushDayAdj(f); }, 0));   // shared = im Hauptprogramm hat sich etwas Gemeinsames geändert
  setInterval(() => { push(); pushShare(true); pushVac(true); pushDuty(true); pushDays(true); pushAbs(true); pushDayAdj(true); }, 60000);   // Tageswechsel; Abgleich, falls ein anderer PC etwas verändert hat
}
