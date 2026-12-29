// Ab 7.57: Excel-Datei des Chefs mit den vorhandenen Daten ZUSAMMENFÜHREN (nichts wird gelöscht).
//
// Ablauf: importExcelAll liest jedes Jahres-Blatt in einen eigenen, frischen Zustand (wie der alte Import).
// excelNames sammelt die Namen aus der Excel (Wochenplan + Namen, die nur in Sondereintragungen,
// Resturlaub oder Notdiensten stehen). Der Nutzer ordnet sie vorhandenen Mitarbeitern zu (suggestMap
// schlägt vor, gemerkt in settings.xlsMap). mergeInto(x, years, map, sel) überträgt dann je gewähltem Jahr:
// Kalendereinträge (Excel gewinnt am selben Tag), Überstunden-Sondereintragungen (ohne Doppelte),
// Urlaubsanspruch, Resturlaub Vorjahr, Notdienste, Termine, Geburtstage, Notizen.
// NICHT übernommen: Wochenpläne, Soll-Besetzung, Schulferien, Notdienst-Arten (kommen aus den gemeinsamen
// Einstellungen bzw. sind im Programm schon eingerichtet).
import { normName } from './xlsx-import.js';
import { uid } from './model.js';

const ROLE_NAME = { apo: 'Apotheker', pta: 'PTA', pka: 'PKA', reinigung: 'Reinigung', fahrer: 'Fahrer', azubi: 'Azubi', praktikant: 'Praktikant', sonst: 'Sonstige' };
export const roleName = (r) => ROLE_NAME[r] || r || '';
export const nameKey = (n) => normName(String(n || ''));

/** Alle Namen der Excel mit kurzer Beschreibung, was zu ihnen gehört. */
export function excelNames(years) {
  const map = new Map();
  const get = (name, token) => {
    const k = nameKey(name);
    if (!k) return null;
    if (!map.has(k)) map.set(k, { key: k, name: String(name).trim(), token, role: '', years: new Set(), days: 0, hours: 0, ot: 0, duty: 0, carry: 0 });
    const o = map.get(k);
    if (!token) o.token = false;
    return o;
  };
  for (const y of years) {
    for (const st of y.state.staff) {
      const o = get(st.name, false);
      o.role = o.role || st.roleId;
      o.years.add(y.year);
      const ent = y.state.entries[st.id] || {};
      for (const iso in ent) { if (ent[iso].code) o.days++; if (ent[iso].hours) o.hours++; }
      o.ot += y.state.overtimeExtra.filter((e) => e.staffId === st.id).length;
      o.duty += y.state.duties.filter((d) => d.apoId === st.id || d.ptaId === st.id).length;
      if (st.vacation?.carryOver?.[y.year]) o.carry++;
    }
    for (const u of y.unmatched || []) {
      const o = get(u.tok, true);
      if (!o) continue;
      o.years.add(y.year);
      if (u.kind === 'ot') o.ot++;
      else if (u.kind === 'carry') o.carry++;
      else o.duty++;
    }
  }
  return [...map.values()].map((o) => ({ ...o, years: [...o.years].sort() })).sort((a, b) => (a.token - b.token));
}

/** Vorschlag: gemerkte Zuordnung, sonst gleicher Name / Kürzel / Name im Personalkalender, „Chef“ = Inhaber. */
export function suggestMap(names, staff, remembered = {}) {
  const ok = new Set(staff.map((s) => s.id));
  const out = {};
  for (const n of names) {
    const r = remembered[n.key];
    if (r === '' || (r && ok.has(r))) { out[n.key] = r; continue; }
    let hit = staff.find((s) => [s.name, s.shared, s.short].some((v) => v && nameKey(v) === n.key));
    if (!hit) {
      const parts = (s) => [s.name, s.shared].filter(Boolean).flatMap((v) => nameKey(v).split(' '));
      const c = staff.filter((s) => parts(s).includes(n.key));
      if (c.length === 1) hit = c[0];
    }
    if (!hit && /^(chef|ich|inhaber)$/.test(n.key)) hit = staff.find((s) => s.isOwner);
    out[n.key] = hit ? hit.id : '';
  }
  return out;
}

/** Zählt, was beim Zusammenführen passiert (für die Vorschau) – verändert nichts. */
export function mergePreview(cur, years, map, sel) {
  const x = structuredClone(cur);
  return mergeInto(x, years, map, sel);
}

/**
 * Überträgt die gewählten Jahre in den Zustand x (wird direkt verändert).
 * map: {nameKey: staffId | ''}; sel: Set der Jahre (Zahl). Rückgabe: Zählwerte.
 */
export function mergeInto(x, years, map, sel) {
  const n = { days: 0, overwritten: 0, ot: 0, otSkip: 0, vac: 0, carry: 0, duty: 0, dutyUpd: 0, events: 0, bdays: 0, infos: 0, codes: 0, people: new Set(), skipped: new Set() };
  x.entries ||= {}; x.overtimeExtra ||= []; x.duties ||= []; x.events ||= []; x.birthdays ||= []; x.infos ||= []; x.codes ||= [];
  const staffById = new Map(x.staff.map((s) => [s.id, s]));
  const target = (name) => { const id = map[nameKey(name)]; return id && staffById.get(id) ? id : null; };
  const ph = x.pharmacies?.find((p) => p.main)?.id || x.pharmacies?.[0]?.id || '';
  const codeIds = new Set(x.codes.map((c) => c.id));
  const otKeys = new Set(x.overtimeExtra.map((e) => e.xls).filter(Boolean));
  const evKey = (e) => e.date + '|' + nameKey(e.title);
  const evKeys = new Set(x.events.map(evKey));
  const bdKeys = new Set(x.birthdays.map((b) => nameKey(b.name) + '|' + b.date));
  const inKeys = new Set(x.infos.map((i) => i.from + '|' + nameKey(i.text)));
  for (const y of years) {
    if (!sel.has(y.year)) continue;
    const S = y.state, Y = String(y.year);
    const idOf = new Map();   // Excel-staffId → Ziel-staffId
    for (const st of S.staff) {
      const t = target(st.name);
      if (t) { idOf.set(st.id, t); n.people.add(t); } else n.skipped.add(st.name);
    }
    // Kürzel, die es noch nicht gibt (z. B. „bwl“), mitnehmen
    const usedCodes = new Set();
    for (const [sid, ent] of Object.entries(S.entries || {})) if (idOf.has(sid)) for (const e of Object.values(ent)) if (e.code) usedCodes.add(e.code);
    for (const c of S.codes || []) if (usedCodes.has(c.id) && !codeIds.has(c.id)) { x.codes.push(structuredClone(c)); codeIds.add(c.id); n.codes++; }
    // Kalendereinträge: Excel gewinnt am selben Tag
    for (const [sid, ent] of Object.entries(S.entries || {})) {
      const t = idOf.get(sid);
      if (!t) continue;
      const dst = (x.entries[t] ||= {});
      for (const [iso, e] of Object.entries(ent)) {
        if (!iso.startsWith(Y)) continue;
        if (dst[iso] && JSON.stringify(dst[iso]) !== JSON.stringify(e)) n.overwritten++;
        dst[iso] = structuredClone(e);
        n.days++;
      }
    }
    // Überstunden-Sondereintragungen (ohne Doppelte beim zweiten Einlesen)
    const addOt = (staffId, e, who) => {
      const key = ['xls', Y, nameKey(who), e.date, e.hours, e.note || ''].join('|');
      if (otKeys.has(key)) { n.otSkip++; return; }
      otKeys.add(key);
      x.overtimeExtra.push({ id: uid('ue'), staffId, date: e.date, hours: e.hours, note: e.note || 'Sondereintragung aus Excel', xls: key });
      n.ot++;
    };
    for (const e of S.overtimeExtra || []) {
      const t = idOf.get(e.staffId);
      if (t) addOt(t, e, S.staff.find((s) => s.id === e.staffId)?.name || '');
    }
    // Urlaubsanspruch, Resturlaub, Geburtstag, notdienstfähig
    for (const st of S.staff) {
      const t = idOf.get(st.id);
      if (!t) continue;
      const T = staffById.get(t);
      T.vacation ||= { base: 34, daysPerWeek: null, override: {}, carryOver: {}, selfDeclared: {} };
      T.vacation.override ||= {}; T.vacation.carryOver ||= {}; T.vacation.selfDeclared ||= {};
      const vd = y.vacDays?.[st.id];
      if (vd !== undefined && vd !== null) { T.vacation.override[Y] = vd; n.vac++; }
      const co = st.vacation?.carryOver?.[Y];
      if (co) { T.vacation.carryOver[Y] = co; n.carry++; }
      const sd = st.vacation?.selfDeclared?.[Y];
      if (sd) T.vacation.selfDeclared[Y] = sd;
      if (st.birthday && !T.birthday) T.birthday = st.birthday;
      if (st.canDoDuty && st.roleId === 'apo') T.canDoDuty = true;
    }
    // Namen, die nur außerhalb des Wochenplans stehen
    const extraDuty = new Map();   // Datum → {apoId, ptaId}
    for (const u of y.unmatched || []) {
      const t = target(u.tok);
      if (!t) { n.skipped.add(u.tok); continue; }
      n.people.add(t);
      const T = staffById.get(t);
      if (u.kind === 'ot') addOt(t, u, u.tok);
      else if (u.kind === 'carry') {
        T.vacation ||= { base: 34, daysPerWeek: null, override: {}, carryOver: {}, selfDeclared: {} };
        T.vacation.carryOver ||= {}; T.vacation.selfDeclared ||= {};
        if (u.v) { T.vacation.carryOver[Y] = u.v; n.carry++; }
        if (u.sv) T.vacation.selfDeclared[Y] = u.sv;
      } else if (u.kind === 'dutyApo' || u.kind === 'dutyPta') {
        const d = extraDuty.get(u.date) || {};
        d[u.kind === 'dutyApo' ? 'apoId' : 'ptaId'] = t;
        extraDuty.set(u.date, d);
        if (u.kind === 'dutyApo') T.canDoDuty = true;
      }
    }
    // Notdienste: gleiches Datum → Personen aus der Excel eintragen, sonst neu anlegen
    for (const d of S.duties || []) {
      if (!d.date?.startsWith(Y)) continue;
      const ex = extraDuty.get(d.date) || {};
      const apoId = idOf.get(d.apoId) || ex.apoId || '';
      const ptaId = idOf.get(d.ptaId) || ex.ptaId || '';
      const note = (ex.apoId || ex.ptaId) ? '' : d.note;
      const have = x.duties.find((q) => q.date === d.date && (q.pharmacyId || ph) === ph);
      if (have) {
        let ch = false;
        if (apoId && have.apoId !== apoId) { have.apoId = apoId; ch = true; }
        if (ptaId && have.ptaId !== ptaId) { have.ptaId = ptaId; ch = true; }
        if (ch) n.dutyUpd++;
      } else {
        x.duties.push({ id: uid('nd'), date: d.date, pharmacyId: ph, typeId: d.typeId, apoId, ptaId, driverId: '', note: note || '' });
        n.duty++;
      }
    }
    // Termine, weitere Geburtstage, Notizen (ohne Doppelte)
    for (const e of S.events || []) {
      if (!e.date?.startsWith(Y) || evKeys.has(evKey(e))) continue;
      evKeys.add(evKey(e));
      x.events.push({ ...structuredClone(e), id: uid('ev'), staffId: idOf.get(e.staffId) || '' });
      n.events++;
    }
    for (const b of S.birthdays || []) {
      const k = nameKey(b.name) + '|' + b.date;
      if (bdKeys.has(k)) continue;
      bdKeys.add(k);
      x.birthdays.push({ ...structuredClone(b), id: uid('bd') });
      n.bdays++;
    }
    for (const i of S.infos || []) {
      const k = i.from + '|' + nameKey(i.text);
      if (!i.from?.startsWith(Y) || inKeys.has(k)) continue;
      inKeys.add(k);
      x.infos.push({ ...structuredClone(i), id: uid('in'), staffId: idOf.get(i.staffId) || '' });
      n.infos++;
    }
  }
  return n;
}
