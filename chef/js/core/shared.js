// ab 7.44 – EIN gemeinsames Einstellungsmenü (Wunsch des Nutzers):
// Mitarbeiter (Name, Kürzel, Berufsgruppe), Arbeitszeiten (Wochenplan mit Rhythmus), Mindestbesetzung (gesamt, davon PTA/PKA,
// davon Apotheker – Sommer/Winter und besondere Zeiträume/Ferien) und Ferien stehen NUR im Hauptprogramm „Kalender Apotheke“
// (Datei auf X:, für alle PCs lesbar – der Urlaubskalender braucht sie). Der Chefkalender liest sie von dort
// (window.parent.KCHEF.shared/minFor) und legt sie im Arbeitsspeicher über seine eigenen Daten (apply):
//   – Personal: je gemeinsamer Person ein Eintrag mit st.shared = Name (Kennung bleibt, damit Planer-Einträge erhalten bleiben).
//   – Wochenplan: aus dem gemeinsamen Plan (eine Fassung, gültig ab immer).
//   – Soll-Besetzung der Hauptapotheke: über targetFor → KCHEF.minFor(Tag).
//   – Schulferien: die gemeinsamen Ferien.
// Eigene Daten des Chefkalenders (Geburtstag, Notizen, Urlaubskonten, Planer, Notdienste, Filialen …) bleiben unberührt.
// Ein-/Umstieg über die Liste zum Abhaken (views/shared-setup.js), danach state.settings.sharedOn = {at}.
import { newStaff, emptyWeek } from './model.js';

const host = (() => { try { return window.parent && window.parent !== window && window.parent.KCHEF && window.parent.KCHEF.shared ? window.parent.KCHEF : null; } catch { return null; } })();
export const available = () => !!host;
export const on = (state) => !!(host && state && state.settings && state.settings.sharedOn);
export const mainPharmacy = (state) => (state.pharmacies && state.pharmacies[0] ? state.pharmacies[0].id : null);

let snap = null;
export function snapshot() {
  if (!host) return null;
  try { const r = host.sharedRev(); if (!snap || snap.rev !== r) snap = host.shared(); } catch (e) { console.warn('Gemeinsame Einstellungen nicht lesbar', e); }
  return snap;
}
export function rev() { try { return host ? host.sharedRev() : null; } catch { return null; } }
export function open(sec) { try { if (host && host.openShared) host.openShared(sec); } catch (e) { console.warn(e); } }
export function applyPlan(plan) { return host && host.applyShared ? host.applyShared(plan) : Promise.resolve(false); }

const hash = (s) => { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return (h >>> 0).toString(36); };
export const sharedStaffId = (name) => 'st_sh_' + hash(String(name).toLowerCase());

/** Berufsgruppe (Hauptprogramm) → Rolle (Chefkalender). Sonstige: eigene Rolle behalten, wenn sie nicht zur Besetzung zählt. */
export const GRP_ROLES = ['apo', 'phip', 'pta', 'ptaa', 'pka', 'pkaa', 'prakt'];   // ab 7.73: Berufsgruppen mit gleichnamiger Rolle
export function roleFor(state, grp, cur, anyGrp) {
  if (GRP_ROLES.includes(grp) && state.roles.some((x) => x.id === grp)) return grp;
  if (grp === 'fahrer' && state.roles.some((x) => x.id === 'fahrer')) return 'fahrer';   // ab 7.60
  const r = state.roles.find((x) => x.id === cur);
  if (!anyGrp && r) return cur;   // noch niemand hat eine Berufsgruppe: wie bisher
  if (r && !r.staffing && !r.inTotal) return cur;
  return state.roles.some((x) => x.id === 'sonst') ? 'sonst' : (state.roles.find((x) => !x.staffing && !x.inTotal) || {}).id || cur;
}
/** gemeinsamer Plan {w: [[V,N] × 6], r: {Wochentag: {n, from}}} → Wochenplan des Chefkalenders */
export function weekFrom(sc) {
  const week = emptyWeek();
  if (!sc || !Array.isArray(sc.w)) return week;
  for (let d = 0; d < 6; d++) {
    const a = sc.w[d] || [0, 0], r = sc.r && sc.r[d];
    week[d] = { code: a[0] && a[1] ? 't' : a[0] ? 'v' : a[1] ? 'n' : '', every: r && r.n > 1 ? r.n : 1, anchor: r && r.n > 1 ? r.from : null };
  }
  return week;
}
/** Wochenplan des Chefkalenders → gemeinsamer Plan (für die Übernahme) */
export function schedFrom(week, monday) {
  const w = [], r = {};
  for (let d = 0; d < 6; d++) {
    const x = (week && week[d]) || {}, c = x.code;
    w.push([c === 't' || c === 'v' ? 1 : 0, c === 't' || c === 'n' ? 1 : 0]);
    const n = Math.round(+x.every) || 1;
    if (c && n > 1 && n <= 4) r[d] = { n, from: monday(x.anchor || null) };
  }
  return { w, r };
}

/* ab 7.73: Wer zur Besetzung zählt, stellt das Chef-Büro unter ⚙️ → 👥 → 🧩 Berufsgruppen ein (EIN Einstellungsmenü).
   Neue Gruppen (PhiP, PTA/PKA in Ausbildung, Praktikant*in) folgen immer dieser Einstellung, die bisherigen nur, wenn dort etwas umgestellt wurde. */
const CNT_ROLE = { apo: ['apo', true], pta: ['pta', true], all: [null, true], no: [null, false] };
const NEW_GRPS = new Set(['phip', 'ptaa', 'pkaa', 'prakt']);
export function syncRoles(state, sh) {
  const gc = (sh && sh.grpCnt) || {}, set = new Set((sh && sh.grpSet) || []);
  for (const r of state.roles) {
    if (!r || !Object.prototype.hasOwnProperty.call(gc, r.id) || !(NEW_GRPS.has(r.id) || set.has(r.id))) continue;
    const [st, tot] = CNT_ROLE[gc[r.id]] || CNT_ROLE.no;
    if (r.staffing !== st) r.staffing = st;
    if (r.inTotal !== tot) r.inTotal = tot;
  }
}
const applied = new WeakMap();
/** ab 7.46: eigene Urlaubs-/Fortbildungs-Einträge des Chefs im Planer (für den Urlaubskalender). Krank bleibt privat. */
const VAC_CODES = new Set(['u', 'uv', 'un', 'ul', 's', '?']);   // ab 7.65 auch '?' = Urlaubsanfrage (wird im Urlaubskalender ein offener Antrag)
export function ownVacList(state, fromIso, toIso) {
  const out = [];
  if (!on(state)) return out;
  for (const st of state.staff) {
    if (!st.shared) continue;
    for (const [iso, e] of Object.entries(state.entries?.[st.id] || {})) if (e && VAC_CODES.has(e.code) && iso >= fromIso && iso <= toIso) out.push({ name: st.shared, iso, code: e.code });
  }
  return out;
}
/** Gemeinsame Daten über den Zustand legen (im Arbeitsspeicher; gespeichert wird es mit der nächsten Änderung). true = geändert */
export function apply(state) {
  if (!on(state)) return false;
  const sh = snapshot(); if (!sh) return false;
  if (applied.get(state) === sh.rev) return false;
  applied.set(state, sh.rev);
  syncRoles(state, sh);
  const names = new Set(sh.people.map((p) => p.name));
  for (const p of sh.people) {
    let st = state.staff.find((x) => x.shared === p.name);
    if (!st && p.short) st = state.staff.find((x) => x.shared && !names.has(x.shared) && x.short && x.short.toLowerCase() === p.short.toLowerCase());   // umbenannt: am Kürzel wiedererkennen
    if (!st) { const id = sharedStaffId(p.name); st = state.staff.find((x) => x.id === id) || null; if (!st) { const ph = mainPharmacy(state); st = newStaff({ id, name: p.name, ...(ph ? { pharmacyIds: [ph], homePharmacyId: ph } : {}) }); st.sortOrder = state.staff.length; state.staff.push(st); } }
    st.shared = p.name; st.name = p.name; if (p.short) st.short = p.short;
    st.roleId = roleFor(state, p.grp, st.roleId, sh.anyGrp);
    if (st.sharedGone) { delete st.sharedGone; st.active = true; }
    st.schedules = [{ id: 'sc_shared', validFrom: '', week: weekFrom(sh.sched[p.name]), note: 'Aus den gemeinsamen Einstellungen (⚙️ → 🏖️ Urlaubsplanung)' }];
  }
  for (const st of state.staff) if (st.shared && !names.has(st.shared) && !st.sharedGone) { st.sharedGone = true; st.active = false; }   // nicht mehr in der gemeinsamen Liste
  // ab 7.46: Urlaub/Fortbildung/Krank/offene Anträge aus dem Urlaubskalender als eigene Ebene (nicht gespeichert, eigene Kürzel gehen vor)
  const sv = {};
  for (const st of state.staff) if (st.shared && sh.vac && sh.vac[st.shared]) sv[st.id] = sh.vac[st.shared];
  Object.defineProperty(state, 'sharedVac', { value: sv, enumerable: false, writable: true, configurable: true });
  state.schoolHolidays = sh.ferien.map((f) => ({ id: 'sf_' + f.from + '_' + hash(f.name), name: f.name, start: f.from, end: f.to, shared: true }));
  return true;
}

/** Soll-Besetzung der Hauptapotheke aus den gemeinsamen Einstellungen (null = keine Vorgabe) */
const cacheMin = new Map();
export function target(iso, metric) {
  if (!host) return null;
  const key = (snap && snap.rev) + '|' + iso;
  let m = cacheMin.get(key);
  if (!m) { try { m = host.minFor(iso) || {}; } catch { m = {}; } if (cacheMin.size > 4000) cacheMin.clear(); cacheMin.set(key, m); }
  const v = m[metric];
  return v > 0 ? v : null;
}
