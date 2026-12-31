// ab 7.44: 🤝 Gemeinsame Einstellungen mit dem Kalender Apotheke – Kachel in ⚙️ Einstellungen und Liste zum Abhaken (Umstieg).
// Mitarbeiter, Arbeitszeiten, Mindestbesetzung und Ferien gibt es danach nur noch EINMAL: im Kalender Apotheke unter ⚙️ → 👥 / 🏖️.
// Diese Seite öffnet genau diese Einstellungen (KCHEF.openShared). Vor dem Umstieg zeigt sie alle Unterschiede zum Abhaken.
import { h, modal, toast, confirmDialog } from '../ui/dom.js';
import * as D from '../core/dates.js';
import * as E from '../core/engine.js';
import * as SH from '../core/shared.js';
import { METRICS } from '../core/model.js';

const WD = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'];
const GRP = { apo: 'Apotheker', phip: 'PhiP', pta: 'PTA', ptaa: 'PTA in Ausbildung', pka: 'PKA', pkaa: 'PKA in Ausbildung', prakt: 'Praktikant*in', '': 'Sonstige' };   // ab 7.73 mehr Berufsgruppen
const norm = (s) => String(s || '').trim().toLowerCase();
const codeOf = (a) => (a && a[0] && a[1] ? 't' : a && a[0] ? 'v' : a && a[1] ? 'n' : '');
const SHOW = { t: 'ganztags', v: 'vormittags', n: 'nachmittags', '': 'frei' };

function weekTxt(week) { return WD.map((d, i) => { const x = (week && week[i]) || {}; return x.code ? d + ' ' + x.code.toUpperCase() + (x.every > 1 ? ' (jede ' + x.every + '.)' : '') : null; }).filter(Boolean).join(' · ') || 'kein Wochenplan'; }
function chefWeek(st) { const sc = E.scheduleFor(st, D.today()); return sc ? sc.week : null; }
function sameWeek(a, b) { for (let i = 0; i < 6; i++) { const x = (a && a[i]) || {}, y = (b && b[i]) || {}; if ((x.code || '') !== (y.code || '') || (x.code && (+x.every || 1) !== (+y.every || 1))) return false; } return true; }
const monday = (iso) => D.mondayOf(iso && /^\d{4}-\d{2}-\d{2}$/.test(iso) ? iso : D.today());

/** Alle Unterschiede zwischen Chefkalender und Kalender Apotheke */
export function compare(state) {
  const sh = SH.snapshot(); if (!sh) return null;
  const ph = SH.mainPharmacy(state);
  const today = D.today();
  const staff = state.staff.filter((s) => s.active !== false && !(s.endDate && s.endDate < today));
  const used = new Set(), match = [], chefOnly = [];
  for (const st of staff) {
    const p = sh.people.find((x) => !used.has(x.name) && norm(x.name) === norm(st.name)) || (st.short ? sh.people.find((x) => !used.has(x.name) && x.short && norm(x.short) === norm(st.short)) : null);
    if (!p) { chefOnly.push(st); continue; }
    used.add(p.name);
    const mw = SH.weekFrom(sh.sched[p.name]), cw = chefWeek(st);
    const role = SH.GRP_ROLES.includes(st.roleId) ? st.roleId : '';
    match.push({ st, p, mw, cw, schedDiff: !sameWeek(mw, cw), mainOwn: !!(sh.sched[p.name] && sh.sched[p.name].own), grpDiff: role !== p.grp && !!role, role });
  }
  const mainOnly = sh.people.filter((p) => !used.has(p.name));
  // Soll-Besetzung: Chefkalender-Tabelle der Hauptapotheke gegen Winter-Werte des Kalenders Apotheke (mit Gruppen)
  const t = (state.targets && state.targets[ph]) || {};
  const val = (m, wd) => Math.round(+((t[m] || [])[wd]) || 0);
  const mainVal = (m, wd) => { const half = m === 'vm' || m === 'vPta' || m === 'vApo' ? 0 : 1, g = m.endsWith('Pta') ? 'pta' : m.endsWith('Apo') ? 'apo' : '';
    if (!g) { const a = (sh.min.winter || {})[wd]; return Array.isArray(a) ? +a[half] || 0 : 0; }
    const r = ((sh.minR.winter || {})[wd] || {})[g]; return Array.isArray(r) ? +r[half] || 0 : 0; };
  const rows = METRICS.map((m) => ({ m, chef: WD.map((_, wd) => val(m.id, wd)), main: WD.map((_, wd) => mainVal(m.id, wd)) }));
  const minDiff = rows.some((r) => r.chef.some((v, i) => v !== r.main[i]));
  const chefHasMin = rows.some((r) => r.chef.some((v) => v > 0));
  // Ferien, die nur im Chefkalender stehen (und noch nicht vorbei sind)
  const extraFer = (state.schoolHolidays || []).filter((f) => f && f.start && f.end && f.end >= today && !sh.ferien.some((x) => x.from <= f.end && x.to >= f.start));
  return { sh, match, chefOnly, mainOnly, rows, minDiff, chefHasMin, extraFer };
}

/** Liste zum Abhaken. Ergebnis: true, wenn umgestellt wurde */
export async function setupDialog(ctx) {
  const c = compare(ctx.state);
  if (!c) { toast('Die gemeinsamen Einstellungen sind nur im Kalender Apotheke (Reiter 👔 Chefkalender) verfügbar.', { type: 'warn' }); return false; }
  const sel = { grp: {}, sched: {}, add: {}, min: !c.sh.hasMin && c.chefHasMin ? 'chef' : 'main', fer: {} };
  const box = (on, onchange, cls) => h('input', { type: 'checkbox', checked: on, class: cls || null, onchange: (e) => onchange(e.target.checked) });
  const radio = (name, value, cur, set, label) => h('label.check', h('input', { type: 'radio', name, value, checked: cur === value, onchange: () => set(value) }), h('span', label));
  const parts = [];
  parts.push(h('p', 'Ab jetzt gibt es Mitarbeiter, Arbeitszeiten, Mindestbesetzung und Ferien nur noch ', h('strong', 'einmal'), ' – gemeinsam mit dem Personalkalender (Kalender Apotheke, ⚙️ → 👥 und 🏖️). Prüfen Sie hier, was übernommen werden soll. Nur Angehaktes wird geändert.'));
  parts.push(h('p.muted', 'Geburtstage, Notizen, Urlaubskonten, Planer-Einträge, Notdienste und Filialen bleiben nur im Chefkalender.'));

  const sec = (title, ...ch) => h('section.shared-sec', h('h3', title), ...ch);
  // 1) Mitarbeiter in beiden
  const mRows = c.match.filter((x) => x.schedDiff || x.grpDiff);
  parts.push(sec('👥 Mitarbeiter in beiden Kalendern (' + c.match.length + ')',
    c.match.length ? h('p.muted', 'Gleicher Name (oder gleiches Kürzel): ' + c.match.map((x) => x.p.name + (norm(x.p.name) !== norm(x.st.name) ? ' (im Chefkalender „' + x.st.name + '“)' : '')).join(', ') + '.') : h('p.muted', 'Keine.'),
    ...mRows.map((x) => {
      const k = x.p.name;
      if (x.schedDiff) sel.sched[k] = x.mainOwn || !x.cw || !x.cw.some((d) => d.code) ? 'main' : 'chef';
      if (x.grpDiff) sel.grp[k] = !x.p.grp;
      return h('div.shared-row', { 'data-name': k },
        h('strong', k),
        x.grpDiff ? h('label.check', box(sel.grp[k], (v) => { sel.grp[k] = v; }, 'sh-grp'), h('span', 'Berufsgruppe „' + GRP[x.role] + '“ aus dem Chefkalender übernehmen (Personalkalender: „' + GRP[x.p.grp || ''] + '“)')) : null,
        x.schedDiff ? h('div.shared-choice',
          h('span', 'Arbeitszeiten unterschiedlich – welche sollen gelten?'),
          radio('sc_' + k, 'main', sel.sched[k], (v) => { sel.sched[k] = v; }, 'Personalkalender: ' + weekTxt(x.mw)),
          radio('sc_' + k, 'chef', sel.sched[k], (v) => { sel.sched[k] = v; }, 'Chefkalender: ' + weekTxt(x.cw))) : null);
    })));
  // 2) nur im Chefkalender
  parts.push(sec('➕ Nur im Chefkalender (' + c.chefOnly.length + ')',
    c.chefOnly.length ? h('p.muted', 'Angehakte werden in die gemeinsame Mitarbeiter-Liste aufgenommen. Nicht angehakte bleiben im Chefkalender, werden aber nicht mehr bei der Besetzung gezählt.') : h('p.muted', 'Keine.'),
    ...c.chefOnly.map((st) => { sel.add[st.id] = true; const r = SH.GRP_ROLES.includes(st.roleId) ? st.roleId : '';
      return h('label.check.shared-row', { 'data-add': st.id }, box(true, (v) => { sel.add[st.id] = v; }, 'sh-add'), h('span', h('strong', st.name || '(ohne Name)'), (st.short ? ' (' + st.short + ')' : '') + ' – ' + GRP[r] + ' · ' + weekTxt(chefWeek(st)))); })));
  // 3) nur im Personalkalender
  parts.push(sec('📋 Nur im Personalkalender (' + c.mainOnly.length + ')',
    h('p.muted', c.mainOnly.length ? c.mainOnly.map((p) => p.name).join(', ') + ' – erscheinen danach auch im Chefkalender (mit den Arbeitszeiten aus dem Personalkalender).' : 'Keine.')));
  // 4) Mindestbesetzung
  const tbl = h('table.shared-min', h('thead', h('tr', h('th', ''), ...WD.map((d) => h('th', d)))),
    h('tbody', ...c.rows.map((r) => h('tr', h('th', r.m.label || r.m.id), ...r.chef.map((v, i) => h('td' + (v !== r.main[i] ? '.diff' : ''), String(v) + ' / ' + String(r.main[i])))))));
  parts.push(sec('📊 Mindestbesetzung (Soll)',
    c.minDiff ? h('div',
      h('p.muted', 'Je Feld: Chefkalender / Personalkalender (Winter). Rot = unterschiedlich.'), tbl,
      h('div.shared-choice',
        radio('shmin', 'main', sel.min, (v) => { sel.min = v; }, 'Personalkalender behalten'),
        radio('shmin', 'chef', sel.min, (v) => { sel.min = v; }, 'Werte aus dem Chefkalender übernehmen (für Sommer und Winter)'))) : h('p.muted', 'Gleich – nichts zu tun.')));
  // 5) Ferien
  parts.push(sec('🏫 Ferien (' + c.extraFer.length + ' nur im Chefkalender)',
    ...(c.extraFer.length ? c.extraFer.map((f) => { sel.fer[f.id] = true; return h('label.check.shared-row', box(true, (v) => { sel.fer[f.id] = v; }, 'sh-fer'), h('span', (f.name || 'Ferien') + ': ' + D.fmt(f.start) + ' – ' + D.fmt(f.end))); }) : [h('p.muted', 'Keine – die Ferien des Personalkalenders gelten.')])));

  const ok = await modal({ title: '🤝 Gemeinsame Einstellungen – Unterschiede prüfen', wide: true, body: h('div.shared-setup', parts),
    actions: [{ label: 'Abbrechen', value: false }, { label: '✓ Übernehmen und verbinden', kind: 'primary', value: true }] });
  if (!ok) return false;

  const plan = { add: [], grp: {}, sched: {}, ferien: [] };
  for (const x of c.match) {
    if (x.grpDiff && sel.grp[x.p.name]) plan.grp[x.p.name] = x.role;
    if (x.schedDiff && sel.sched[x.p.name] === 'chef') plan.sched[x.p.name] = SH.schedFrom(x.cw, monday);
  }
  for (const st of c.chefOnly) if (sel.add[st.id] && st.name) plan.add.push({ name: st.name, short: st.short || '', grp: SH.GRP_ROLES.includes(st.roleId) ? st.roleId : '', sched: SH.schedFrom(chefWeek(st), monday) });
  if (sel.min === 'chef' && c.minDiff) { const t = {}; for (const r of c.rows) t[r.m.id] = r.chef; plan.min = { mode: 'chef', t }; }
  for (const f of c.extraFer) if (sel.fer[f.id]) plan.ferien.push({ name: f.name || 'Ferien', from: f.start, to: f.end });
  const saved = await SH.applyPlan(plan);
  if (saved === false) { toast('Der Personalkalender konnte nicht speichern – bitte später noch einmal versuchen.', { type: 'error' }); return false; }
  const link = {}; for (const x of c.match) link[x.st.id] = x.p.name; for (const st of c.chefOnly) if (sel.add[st.id] && st.name) link[st.id] = st.name.trim().slice(0, 25);
  ctx.store.update((d) => {
    for (const st of d.staff) if (link[st.id]) st.shared = link[st.id];
    if (!d.roles.some((r) => r.id === 'sonst')) d.roles.push({ id: 'sonst', name: 'Sonstige', short: 'Sonst.', staffing: null, inTotal: false, color: '#6b7280' });
    d.settings.sharedOn = { at: Date.now() };
  }, 'Gemeinsame Einstellungen verbunden');
  toast('✓ Verbunden – Mitarbeiter, Arbeitszeiten, Mindestbesetzung und Ferien kommen jetzt aus den gemeinsamen Einstellungen.', { timeout: 6000 });
  return true;
}

/** Hinweis-Kasten für Seiten, deren Inhalt jetzt in den gemeinsamen Einstellungen steht */
export function sharedNote(ctx, what, sec = 'work') {
  if (!SH.available()) return null;
  if (!SH.on(ctx.state)) return h('div.shared-note', h('strong', '🤝 Gemeinsame Einstellungen: '), what + ' kann künftig für Personal- und Chefkalender gemeinsam gepflegt werden.',
    h('div.row', h('button.btn.btn-primary', { type: 'button', onclick: () => setupDialog(ctx) }, '🤝 Unterschiede prüfen und verbinden …')));
  return h('div.shared-note', h('strong', '🤝 Gemeinsam mit dem Personalkalender: '), what + ' wird nur noch an einer Stelle eingestellt – im Kalender Apotheke. Dort gilt es für beide Kalender.',
    h('div.row', h('button.btn.btn-primary.shared-open', { type: 'button', onclick: () => SH.open(sec) }, { team: '👥 Mitarbeiter & Berufsgruppen öffnen', work: '🕐 Arbeitszeiten & Urlaubstage öffnen', min: '📊 Mindestbesetzung öffnen', ferien: '🏫 Ferien & Feiertage öffnen' }[sec] || '⚙️ Einstellungen öffnen')));
}

/** Seite ⚙️ → 🤝 Gemeinsame Einstellungen */
export function renderShared(root, ctx) {
  if (!SH.available()) { root.append(h('p.set-explain', 'Nur im Kalender Apotheke verfügbar.')); return; }
  const on = SH.on(ctx.state);
  root.append(
    h('section.card', h('h2', on ? '✓ Verbunden' : 'Noch nicht verbunden'),
      h('p.set-explain', 'Ein Einstellungsmenü für beide Kalender: Mitarbeiter (Name, Kürzel, Berufsgruppe), Arbeitszeiten, Mindestbesetzung (gesamt, davon PTA/PKA, davon Apotheker – Sommer/Winter und besondere Zeiträume) und Ferien. Was Sie dort ändern, gilt sofort im Personalkalender (Urlaubsplanung) und im Chefkalender.'),
      h('p.set-explain', 'Nur im Chefkalender bleiben: Geburtstage, Notizen, Urlaubskonten, Planer, Notdienste, Filialen, Kürzel und Farben.'),
      on ? h('div.row',
        h('button.btn.btn-primary.shared-open', { type: 'button', 'data-sec': 'team', onclick: () => SH.open('team') }, '👥 Mitarbeiter & Berufsgruppen'),
        h('button.btn.btn-primary.shared-open', { type: 'button', 'data-sec': 'work', onclick: () => SH.open('work') }, '🕐 Arbeitszeiten & Urlaubstage'),
        h('button.btn.btn-primary.shared-open', { type: 'button', 'data-sec': 'min', onclick: () => SH.open('min') }, '📊 Mindestbesetzung'),
        h('button.btn.btn-primary.shared-open', { type: 'button', 'data-sec': 'ferien', onclick: () => SH.open('ferien') }, '🏫 Ferien & Feiertage'))
        : h('div.row', h('button.btn.btn-primary', { type: 'button', id: 'sharedSetupBtn', onclick: async () => { if (await setupDialog(ctx)) ctx.refresh(); } }, '🤝 Unterschiede prüfen und verbinden …'))),
    on ? h('section.card', h('h2', 'Verbindung lösen'),
      h('p.set-explain', 'Nur falls nötig: Der Chefkalender behält den letzten Stand und lässt sich dann wieder selbst einstellen. Der Personalkalender bleibt unverändert.'),
      h('button.btn', { type: 'button', onclick: async () => {
        if (!(await confirmDialog('Mitarbeiter, Arbeitszeiten, Mindestbesetzung und Ferien werden danach wieder getrennt gepflegt.', { title: 'Verbindung lösen?', ok: 'Lösen' }))) return;
        ctx.store.update((d) => { for (const st of d.staff) { delete st.shared; delete st.sharedGone; } for (const f of d.schoolHolidays || []) delete f.shared; delete d.settings.sharedOn; }, 'Gemeinsame Einstellungen getrennt');
      } }, 'Verbindung lösen')) : null);
}
