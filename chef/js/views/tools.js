// Rechner (bis 7.51 Seite „Werkzeuge“). Ab 7.52 gibt es die Seite nicht mehr (Wunsch des Nutzers):
// der Urlaubsanspruch-Rechner steht unter „Überstunden & Urlaube“, der Notdienst-Vergütungsrechner im Notdienstplaner.
// Kasse-Waage und Datumsrechner wurden entfernt (ihre alten Einstellungen in settings.tools bleiben in der Datei unberührt).
// Jeder Rechner hat einen Bereich „⚙ Anpassen“: dort legt der Chef fest, WIE gerechnet wird (gespeichert in state.settings,
// neue Felder unter settings.tools.<rechner> bzw. settings.dutyComp – Standardwerte in js/core/model.js).
import { h, input, select, field, num, modal, toast, confirmDialog } from '../ui/dom.js';
import * as D from '../core/dates.js';
import * as E from '../core/engine.js';
import { DEFAULT_TOOL_SETTINGS, DEFAULT_DUTY_COMP, normalizeToolSettings, normalizeDutyComp } from '../core/model.js';
import { dutyCredit, dutyCreditForDate, dutyOverview, fmtMin, DUTY_ROW_LABELS, ROUNDING_OPTIONS } from '../core/dutycomp.js';
import { formatDuration, formatHoursDec, parseDuration } from '../core/duration.js';

const ROUNDINGS = [
  { value: 'floor05', label: 'Auf halbe Tage abrunden (wie Excel)' },
  { value: 'nearest05', label: 'Auf halbe Tage runden' },
  { value: 'up1', label: 'Auf ganze Tage aufrunden' },
  { value: 'law', label: 'Gesetzlich (BUrlG §5)' },
  { value: 'none', label: 'Nicht runden' },
];

// Eingaben überleben ein Neu-Zeichnen der Ansicht (nur bis zum Neuladen der Seite)
const mem = {
  open: { vac: false, duty: false }, // „⚙ Anpassen“ aufgeklappt?
  vac: { base: null, dpw: null, months: 12, rounding: null },
  duty: { date: '', wd: '', staffId: '' },
};

const toolCfg = (ctx) => normalizeToolSettings(ctx.state.settings.tools);
function saveTool(ctx, key, patch, label) {
  ctx.store.update((s) => { s.settings.tools = normalizeToolSettings(s.settings.tools); Object.assign(s.settings.tools[key], patch); }, label);
}

/** Aufklappbarer Bereich „⚙ Anpassen“ mit „↺ Standard“ */
function adjustBox(key, body, onReset) {
  const d = h('details.tools-adjust', { open: !!mem.open[key] },
    h('summary', h('span', '⚙ Anpassen'), h('small.muted', ' – bestimmen, wie gerechnet wird')),
    h('div.tools-adjust-body', body,
      h('div.row.tools-adjust-foot',
        h('button.btn.btn-small', { type: 'button', title: 'Alle Werte dieses Rechners auf die Standardwerte zurücksetzen', onclick: async () => {
          if (await confirmDialog('Alle Einstellungen dieses Rechners auf die Standardwerte zurücksetzen? (Rückgängig mit Strg+Z möglich)', { ok: '↺ Standard' })) onReset();
        } }, '↺ Standard'))));
  d.addEventListener('toggle', () => { mem.open[key] = d.open; });
  return d;
}
/** „So wird gerechnet: …“ */
const formula = (...text) => h('p.tools-formula', h('strong', 'So wird gerechnet: '), ...text);
const dec = (v) => String(v ?? '').replace('.', ',');

const euro = (v) => v.toLocaleString('de-DE', { style: 'currency', currency: 'EUR' });
const parseNum = (s) => { const v = Number(String(s ?? '').replace(/\s/g, '').replace(',', '.')); return Number.isFinite(v) ? v : NaN; };

// =====================================================================================
// Urlaubsanspruch
// =====================================================================================
/** Urlaubsanspruch nach den Einstellungen des Rechners (ungerundet) */
export function vacationRaw({ base, dpw, months = 12, basisDays = 6, prorate = true }) {
  const full = (base * dpw) / (basisDays || 6);
  return prorate ? (full * months) / 12 : full;
}

export function vacationCard(ctx) {
  const cfg = toolCfg(ctx).vacation;
  const v = mem.vac;
  if (v.base === null) v.base = cfg.base;
  if (v.dpw === null) v.dpw = cfg.dpw;
  if (!v.rounding) v.rounding = ctx.state.settings.vacationRounding || 'floor05';
  const base = input({ type: 'text', inputmode: 'decimal', value: dec(v.base), 'aria-label': 'Basis-Urlaub' });
  const dpw = input({ type: 'text', inputmode: 'decimal', value: dec(v.dpw), 'aria-label': 'Arbeitstage pro Woche' });
  const months = select(Array.from({ length: 12 }, (_, i) => ({ value: i + 1, label: `${i + 1} ${i ? 'volle Monate' : 'voller Monat'}` })), v.months);
  const rnd = select(ROUNDINGS, v.rounding);
  const res = h('div.tools-result');
  const all = h('table.mini-table.tools-alltable');
  const recalc = () => {
    v.base = parseNum(base.value); v.dpw = parseNum(dpw.value); v.months = Number(months.value); v.rounding = rnd.value;
    if (!(v.base >= 0) || !(v.dpw >= 0) || v.dpw > 7) { res.replaceChildren(h('span.danger-text', 'Bitte gültige Zahlen eingeben (Tage/Woche 0–7).')); all.replaceChildren(); return; }
    const raw = vacationRaw({ base: v.base, dpw: v.dpw, months: v.months, basisDays: cfg.basisDays, prorate: cfg.prorate });
    const partial = cfg.prorate && v.months < 12;
    res.replaceChildren(
      h('div.tools-big', num(E.roundVacation(raw, v.rounding), 2), h('small', ' Tage')),
      h('div.muted.tools-small', `${num(v.base, 2)} × ${num(v.dpw, 2)} ÷ ${num(cfg.basisDays, 2)}${partial ? ` × ${v.months}/12` : ''} = ${num(raw, 3)} (ungerundet)`));
    all.replaceChildren(h('tbody', ROUNDINGS.map((r) => h('tr' + (r.value === v.rounding ? '.tools-sel' : ''), h('td', r.label), h('td.num', num(E.roundVacation(raw, r.value), 2))))));
  };
  for (const el of [base, dpw]) el.addEventListener('input', recalc);
  for (const el of [months, rnd]) el.addEventListener('change', recalc);
  recalc();

  // ⚙ Anpassen
  const numIn = (val, label, key, min, max, msg) => {
    const el = input({ type: 'text', inputmode: 'decimal', value: dec(val), 'aria-label': label, class: 'tools-short' });
    el.addEventListener('change', () => {
      const x = parseNum(el.value);
      if (!(x >= min && x <= max)) { toast(msg, { type: 'warn' }); el.value = dec(val); return; }
      if (key === 'base') v.base = x;
      if (key === 'dpw') v.dpw = x;
      saveTool(ctx, 'vacation', { [key]: x }, `Urlaubsrechner: ${label} geändert`);
    });
    return el;
  };
  const prorate = h('input', { type: 'checkbox', checked: !!cfg.prorate, onchange: (e) => saveTool(ctx, 'vacation', { prorate: e.target.checked }, 'Urlaubsrechner: anteilige Berechnung geändert') });
  const gRnd = select(ROUNDINGS, ctx.state.settings.vacationRounding || 'floor05', { 'aria-label': 'Rundung' });
  gRnd.addEventListener('change', () => { v.rounding = gRnd.value; ctx.store.update((s) => { s.settings.vacationRounding = gRnd.value; }, 'Urlaubs-Rundung geändert'); });
  const adjust = adjustBox('vac', h('div.stack',
    h('div.form-grid',
      field('Grundanspruch (Tage)', numIn(cfg.base, 'Grundanspruch', 'base', 0, 60, 'Bitte 0–60 Tage eingeben.'), 'Wird im Rechner vorausgefüllt.'),
      field('… bezogen auf eine Woche mit (Tagen)', numIn(cfg.basisDays, 'Tage-Woche', 'basisDays', 1, 7, 'Bitte 1–7 Tage eingeben.'), 'Excel/Tarif: 6-Tage-Woche (Mo–Sa). Bei Anspruch in einer 5-Tage-Woche: 5.'),
      field('Arbeitstage pro Woche (Vorgabe)', numIn(cfg.dpw, 'Arbeitstage pro Woche', 'dpw', 0, 7, 'Bitte 0–7 eingeben.')),
      field('Rundung (gilt auch für die Urlaubskonten)', gRnd)),
    h('label.check', prorate, h('span', 'Bei Eintritt/Austritt im Jahr anteilig rechnen (1/12 je vollem Monat)')),
    h('p.muted.tools-small', 'Hinweis: Die Urlaubskonten der Mitarbeiter rechnen wie die Excel mit der 6-Tage-Woche; Basis-Woche und Vorgaben hier gelten nur für diesen Rechner. Die Rundung gilt für beide.')),
  () => {
    v.base = DEFAULT_TOOL_SETTINGS.vacation.base; v.dpw = DEFAULT_TOOL_SETTINGS.vacation.dpw; v.rounding = 'floor05';
    ctx.store.update((s) => { s.settings.tools = normalizeToolSettings(s.settings.tools); s.settings.tools.vacation = { ...DEFAULT_TOOL_SETTINGS.vacation }; s.settings.vacationRounding = 'floor05'; }, 'Urlaubsrechner auf Standard zurückgesetzt');
  });
  const rLabel = ROUNDINGS.find((r) => r.value === (ctx.state.settings.vacationRounding || 'floor05'))?.label || '';
  const rText = rLabel ? rLabel[0].toLowerCase() + rLabel.slice(1) : '';

  return h('section.card.tools-card',
    h('h2', '🏖️ Urlaubsanspruch-Rechner'),
    h('p.tools-intro', `Basis-Urlaub (bei ${num(cfg.basisDays, 2)}-Tage-Woche) × Arbeitstage pro Woche ÷ ${num(cfg.basisDays, 2)}.`),
    h('div.form-grid.tools-form',
      field(`Basis (Tage bei ${num(cfg.basisDays, 2)}-Tage-Woche)`, base, 'z.B. 34, 33 oder 24'),
      field('Arbeitstage pro Woche', dpw, 'z.B. 5 · 2,5 · 4,25 (jeden 4. Sa = 0,25)'),
      cfg.prorate ? field('Beschäftigt im Jahr', months) : null,
      field('Rundung', rnd)),
    res,
    h('details.tools-details', h('summary', 'Alle Rundungsarten vergleichen'), all),
    formula(`Anspruch = Grundanspruch × Arbeitstage pro Woche ÷ ${num(cfg.basisDays, 2)}`,
      cfg.prorate ? ' × volle Beschäftigungsmonate ÷ 12' : ' (immer voller Jahresanspruch)', `; danach ${rText}.`),
    adjust);
}

// =====================================================================================
// Notdienst-Vergütung
// =====================================================================================
const dutyRules = (ctx) => normalizeDutyComp(ctx.state.settings.dutyComp);
function saveDuty(ctx, fn, label) {
  ctx.store.update((s) => { s.settings.dutyComp = normalizeDutyComp(s.settings.dutyComp); fn(s.settings.dutyComp); }, label);
}
const fmtH = (x) => formatDuration(x);
const pad = (t) => { const m = String(t || '').match(/^(\d{1,2}):(\d{2})$/); return m ? `${m[1].padStart(2, '0')}:${m[2]}` : ''; };
const spanText = (res) => `${fmtMin(res.start)} – ${fmtMin(res.end)}${res.end > 1440 ? ' (Folgetag)' : ''}`;

function partsTable(res) {
  return h('div.table-wrap', h('table.mini-table.tools-duty-parts',
    h('thead', h('tr', h('th', 'Posten'), h('th', 'Zeit / Rechnung'), h('th.num', 'Stunden'))),
    h('tbody', res.parts.map((p) => h('tr' + (p.info ? '.tools-muted-row' : ''),
      h('td', p.label), h('td', p.detail, p.info && p.minutes ? ` (${fmtH(p.minutes / 60)})` : ''),
      h('td.num.nowrap', p.info ? '–' : (p.hours < 0 ? '' : p.label === 'Rundung' ? '+' : '') + formatDuration(p.hours))))),
    h('tfoot', h('tr', h('th', { colspan: 2 }, 'Gutschrift'), h('td.num.nowrap', h('strong', fmtH(res.hours)))))));
}

export function dutyCard(ctx) {
  const { state } = ctx;
  const R = dutyRules(ctx);
  const m = mem.duty;
  if (!m.date) {
    const next = (state.duties || []).filter((d) => d.date >= D.today()).sort((a, b) => a.date.localeCompare(b.date))[0];
    m.date = next?.date || D.today();
  }
  // ---------- Einzelrechnung ----------
  const dateIn = input({ type: 'date', value: m.date, 'aria-label': 'Notdienst beginnt am' });
  const wdSel = select([{ value: '', label: '– nach Datum –' }, ...DUTY_ROW_LABELS.map((l, i) => ({ value: String(i), label: l })), { value: 'hol', label: 'Feiertag → Folgetag' }], m.wd, { 'aria-label': 'oder Wochentag' });
  const people = E.staffList(state, { year: ctx.year });
  const stSel = select([{ value: '', label: '– ohne –' }, ...people.map((p) => ({ value: p.id, label: p.name }))], m.staffId, { 'aria-label': 'Mitarbeiter/in' });
  const theirDuties = m.staffId ? (state.duties || []).filter((d) => [d.apoId, d.ptaId, d.driverId].includes(m.staffId) && String(d.date).startsWith(String(ctx.year))).sort((a, b) => a.date.localeCompare(b.date)) : [];
  const dutySel = theirDuties.length ? select([{ value: '', label: `– Notdienst ${ctx.year} wählen (${theirDuties.length}) –` }, ...theirDuties.map((d) => ({ value: d.date, label: D.fmt(d.date, { weekday: true }) }))], theirDuties.some((d) => d.date === m.date) ? m.date : '', { 'aria-label': 'Notdienst aus der Liste' }) : null;
  const out = h('div.tools-duty-result');
  const calc = () => {
    m.date = dateIn.value; m.wd = wdSel.value; m.staffId = stSel.value;
    dateIn.disabled = !!m.wd;
    let res, title, badges = [];
    if (m.wd === 'hol') { res = dutyCredit(R, { weekday: 0, isHoliday: true }); title = 'Notdienst an einem Feiertag'; }
    else if (m.wd !== '') { res = dutyCredit(R, { weekday: Number(m.wd) }); title = `Notdienst ${DUTY_ROW_LABELS[Number(m.wd)]}`; }
    else if (m.date) {
      res = dutyCreditForDate(R, m.date, state.settings);
      title = `Notdienst ab ${D.fmt(m.date, { weekday: true })}`;
      if (res.isHoliday) badges.push(h('span.pill.tools-hol', `Feiertag: ${res.holidays.join(', ')}`));
      if (res.nextIsHoliday) badges.push(h('span.pill.tools-hol', `Folgetag Feiertag: ${res.nextHolidays.join(', ')}`));
    } else { out.replaceChildren(h('p.muted', 'Bitte ein Datum oder einen Wochentag wählen.')); return; }
    const who = people.find((p) => p.id === m.staffId);
    out.replaceChildren(
      h('div.tools-duty-title', h('strong', title), who ? h('span.muted', ` · ${who.name}`) : null, ' ', ...badges),
      h('div.muted.tools-small', `Dienstzeit ${spanText(res)}${res.rowKey === 'hol' ? ' · Regel „Feiertag“' : ''}`),
      h('div.tools-big', fmtH(res.hours), h('small', ` Gutschrift (${formatHoursDec(res.hours)})`)),
      h('details.tools-details', { open: true }, h('summary', 'So kommt es zustande'), partsTable(res)));
  };
  dateIn.addEventListener('change', calc);
  wdSel.addEventListener('change', calc);
  stSel.addEventListener('change', () => { m.staffId = stSel.value; ctx.refresh(); });
  dutySel?.addEventListener('change', () => { if (dutySel.value) { m.date = dutySel.value; m.wd = ''; ctx.refresh(); } });
  calc();

  // ---------- Übersicht ----------
  const rows = dutyOverview(R);
  const overview = h('div.table-wrap.tools-duty-ovwrap', h('table.table.tools-duty-ov',
    h('thead', h('tr', h('th', 'Notdienst'), h('th', 'Dienstzeit'), h('th.num.tools-ovd', 'Regulär'), h('th.num.tools-ovd', 'Aktiv'), h('th.num.tools-ovd', 'Bereitschaft'), h('th.num.tools-ovd', 'Zuschläge'), h('th.num', 'Gutschrift'))),
    h('tbody', rows.map((r) => {
      const x = r.res;
      const pick = () => { m.wd = r.key === 'pre' ? '' : r.key; if (r.key === 'pre') toast('Für „Vortag Feiertag“ bitte oben ein Datum wählen, z. B. den Tag vor Christi Himmelfahrt.'); ctx.refresh(); };
      return h('tr.tools-duty-ovrow', { tabindex: 0, title: 'Anklicken: oben im Detail ansehen', onclick: pick, onkeydown: (e) => { if (e.key === 'Enter') pick(); } },
        h('th', { scope: 'row' }, r.label),
        h('td.nowrap', spanText(x)),
        x.flat !== null ? h('td.muted.tools-ovd', { colspan: 4 }, 'Pauschale') : [
          h('td.num.nowrap.muted.tools-ovd', x.totals.regular ? fmtH(x.totals.regular) : '–'),
          h('td.num.nowrap.tools-ovd', x.totals.active ? fmtH(x.totals.active) : '–'),
          h('td.num.nowrap.tools-ovd', x.totals.standby ? `${fmtH(x.totals.standby)} → ${fmtH(x.totals.standby * R.standbyPct / 100)}` : '–'),
          h('td.num.nowrap.tools-ovd', x.totals.surcharge ? '+' + fmtH(x.totals.surcharge) : '–')],
        h('td.num.nowrap', h('strong', fmtH(x.hours))));
    }))));

  const printBtn = h('button.btn.btn-small', { type: 'button', title: 'Übersicht drucken', onclick: () => {
    document.body.classList.add('print-tools-duty');
    const off = () => { document.body.classList.remove('print-tools-duty'); window.removeEventListener('afterprint', off); };
    window.addEventListener('afterprint', off);
    window.print();
    setTimeout(off, 2000);
  } }, '🖨 Drucken');

  const rLabel = ROUNDING_OPTIONS.find((o) => o.value === R.rounding)?.label || '';
  const surText = [R.night.pct ? `Nacht ${R.night.from}–${R.night.to} +${num(R.night.pct)} %` : '', R.satPct ? `Samstag +${num(R.satPct)} %` : '', R.sunPct ? `Sonntag +${num(R.sunPct)} %` : '', R.holPct ? `Feiertag +${num(R.holPct)} %` : ''].filter(Boolean).join(', ') || 'keine';

  return h('section.card.tools-card.tools-duty',
    h('div.card-head', h('h2', '💶 Notdienst-Vergütung (Stunden-Gutschrift)'), h('div.row', printBtn)),
    h('p.tools-intro', 'Wie viele Stunden bekommt jemand für einen Notdienst gutgeschrieben (z. B. als Freizeitausgleich)? Wählen Sie das Datum, an dem der Notdienst beginnt – Feiertage (NRW bzw. Ihr Bundesland) werden automatisch erkannt.'),
    h('p.tools-note.tools-duty-warn', '⚠️ ', h('strong', 'Beispielwerte – bitte an Tarif/Arbeitsvertrag anpassen. '), 'Die voreingestellten Zeiten, Prozente und Zuschläge sind nur ein Vorschlag und keine Tarif- oder Rechtsauskunft. Unter „⚙ Anpassen“ können Sie alles ändern.'),
    h('div.tools-duty-grid',
      h('div.tools-duty-single',
        h('h3', 'Einzelrechnung'),
        h('div.form-grid.tools-form', field('Notdienst beginnt am', dateIn), field('oder Wochentag', wdSel), field('Mitarbeiter/in (optional)', stSel), dutySel ? field('Notdienst aus der Liste', dutySel) : null),
        out),
      h('div.tools-duty-overview',
        h('div.print-only.tools-print-head', h('strong', 'Notdienst-Vergütung – Übersicht'), h('span', ` Stand ${D.fmt(D.today())} · Beispielwerte, an Tarif/Arbeitsvertrag anpassen`)),
        h('h3', 'Übersicht je Wochentag und Feiertag'),
        overview,
        h('p.muted.tools-small', 'Bereitschaft: Zeit → bewertete Zeit. Zeile anklicken = oben im Detail.'))),
    formula(`Gezählt wird die Zeit des Notdienstes außerhalb der Öffnungszeit. Aktiver Dienst zählt 100 %, Bereitschaft ${num(R.standbyPct)} %. `,
      `Zuschläge: ${surText}${R.stack === 'sum' ? ' (addiert)' : ' (nur der höchste)'}${R.surchargeStandby ? ', auch auf Bereitschaft' : ', nur auf aktiven Dienst'}. `,
      `Danach ${rLabel}. An Feiertagen entfällt die Öffnungszeit. Ist eine Pauschale eingetragen, gilt nur sie.`),
    dutyAdjust(ctx, R),
    dutyTransfer(ctx, R));
}

function dutyAdjust(ctx, R) {
  const pctIn = (val, label, set) => {
    const el = input({ type: 'text', inputmode: 'decimal', value: dec(val), 'aria-label': label, class: 'tools-short' });
    el.addEventListener('change', () => {
      const x = parseNum(el.value);
      if (!(x >= 0 && x <= 500)) { toast('Bitte eine Zahl zwischen 0 und 500 eingeben', { type: 'warn' }); el.value = dec(val); return; }
      saveDuty(ctx, (r) => set(r, x), `Notdienst-Rechner: ${label} geändert`);
    });
    return el;
  };
  const timeIn = (val, label, set, allowEmpty = false) => {
    const el = input({ type: 'time', value: pad(val), 'aria-label': label, class: 'tools-time' });
    el.addEventListener('change', () => {
      if (!el.value && !allowEmpty) { toast('Bitte eine Uhrzeit eingeben', { type: 'warn' }); el.value = pad(val); return; }
      saveDuty(ctx, (r) => set(r, el.value), `Notdienst-Rechner: ${label} geändert`);
    });
    return el;
  };
  const flatIn = (val, label, set) => {
    const el = input({ type: 'text', value: val === null || val === undefined || val === '' ? '' : formatDuration(val), placeholder: 'rechnen', 'aria-label': label, class: 'tools-flat', title: 'Leer = berechnen. Sonst feste Stunden, z. B. 9,5 oder 9 h 30 min' });
    el.addEventListener('change', () => {
      const t = el.value.trim();
      const x = t ? parseDuration(t) : null;
      if (t && !(x >= 0 && x <= 48)) { toast('Pauschale bitte als Stunden eingeben, z. B. 9,5 oder 9 h 30 min – leer = berechnen', { type: 'warn' }); el.value = val ?? ''; return; }
      saveDuty(ctx, (r) => set(r, x), `Notdienst-Rechner: ${label} geändert`);
    });
    return el;
  };
  const stack = select([{ value: 'max', label: 'nur den höchsten Zuschlag' }, { value: 'sum', label: 'alle Zuschläge addieren' }], R.stack, { 'aria-label': 'Zuschläge kombinieren' });
  stack.addEventListener('change', () => saveDuty(ctx, (r) => { r.stack = stack.value; }, 'Notdienst-Rechner: Zuschläge kombinieren'));
  const rnd = select(ROUNDING_OPTIONS, R.rounding, { 'aria-label': 'Rundung' });
  rnd.addEventListener('change', () => saveDuty(ctx, (r) => { r.rounding = rnd.value; }, 'Notdienst-Rechner: Rundung geändert'));
  const sb = h('input', { type: 'checkbox', checked: !!R.surchargeStandby, onchange: (e) => saveDuty(ctx, (r) => { r.surchargeStandby = e.target.checked; }, 'Notdienst-Rechner: Zuschläge auf Bereitschaft') });

  const rowsDays = R.days.map((d, i) => h('tr',
    h('th', { scope: 'row' }, DUTY_ROW_LABELS[i]),
    h('td', timeIn(d.start, `Beginn ${DUTY_ROW_LABELS[i]}`, (r, v) => { r.days[i].start = v; })),
    h('td', timeIn(d.end, `Ende ${DUTY_ROW_LABELS[i]}`, (r, v) => { r.days[i].end = v; })),
    h('td', timeIn(d.openFrom, `Öffnung ${D.WEEKDAYS_SHORT[i]} von`, (r, v) => { r.days[i].openFrom = v; }, true)),
    h('td', timeIn(d.openTo, `Öffnung ${D.WEEKDAYS_SHORT[i]} bis`, (r, v) => { r.days[i].openTo = v; }, true)),
    h('td', timeIn(d.standbyFrom, `Bereitschaft ${DUTY_ROW_LABELS[i]} von`, (r, v) => { r.days[i].standbyFrom = v; }, true)),
    h('td', timeIn(d.standbyTo, `Bereitschaft ${DUTY_ROW_LABELS[i]} bis`, (r, v) => { r.days[i].standbyTo = v; }, true)),
    h('td', flatIn(d.flat, `Pauschale ${DUTY_ROW_LABELS[i]}`, (r, v) => { r.days[i].flat = v; }))));
  const hd = R.holiday;
  rowsDays.push(h('tr.tools-hol-row',
    h('th', { scope: 'row' }, 'Feiertag → Folgetag'),
    h('td', timeIn(hd.start, 'Beginn Feiertag', (r, v) => { r.holiday.start = v; })),
    h('td', timeIn(hd.end, 'Ende Feiertag', (r, v) => { r.holiday.end = v; })),
    h('td.muted', { colspan: 2 }, 'geschlossen'),
    h('td', timeIn(hd.standbyFrom, 'Bereitschaft Feiertag von', (r, v) => { r.holiday.standbyFrom = v; }, true)),
    h('td', timeIn(hd.standbyTo, 'Bereitschaft Feiertag bis', (r, v) => { r.holiday.standbyTo = v; }, true)),
    h('td', flatIn(hd.flat, 'Pauschale Feiertag', (r, v) => { r.holiday.flat = v; }))));

  return adjustBox('duty', h('div.stack',
    h('p.tools-note.tools-duty-warn', 'Beispielwerte – bitte an Tarif/Arbeitsvertrag anpassen. Jede Änderung wirkt sofort auf Einzelrechnung und Übersicht (Rückgängig mit Strg+Z).'),
    h('h3', 'Bewertung und Zuschläge'),
    h('div.form-grid.tools-duty-globals',
      field('Bereitschaft zählt zu (%)', pctIn(R.standbyPct, 'Bereitschaft %', (r, x) => { r.standbyPct = x; }), 'z. B. 25 % oder 50 %. Aktiver Dienst zählt immer 100 %.'),
      field('Nachtzuschlag (%)', pctIn(R.night.pct, 'Nachtzuschlag %', (r, x) => { r.night.pct = x; })),
      field('Nacht von', timeIn(R.night.from, 'Nacht von', (r, v) => { r.night.from = v; })),
      field('Nacht bis', timeIn(R.night.to, 'Nacht bis', (r, v) => { r.night.to = v; })),
      field('Samstagszuschlag (%)', pctIn(R.satPct, 'Samstagszuschlag %', (r, x) => { r.satPct = x; })),
      field('Sonntagszuschlag (%)', pctIn(R.sunPct, 'Sonntagszuschlag %', (r, x) => { r.sunPct = x; })),
      field('Feiertagszuschlag (%)', pctIn(R.holPct, 'Feiertagszuschlag %', (r, x) => { r.holPct = x; })),
      field('Mehrere Zuschläge gleichzeitig', stack),
      field('Rundung der Gutschrift', rnd)),
    h('label.check', sb, h('span', 'Zuschläge auch auf Bereitschaftszeit rechnen')),
    h('h3', 'Zeiten je Notdienst'),
    h('p.muted.tools-small', 'Zeile = Tag, an dem der Notdienst beginnt. Öffnung = reguläre Arbeitszeit an diesem Wochentag (zählt nicht extra; leer = geschlossen). Die Öffnung des Folgetags wird automatisch abgezogen. Bereitschaft = Zeitfenster, in dem nur Bereitschaft ist (z. B. 22:00–9:00), sonst zählt die Zeit als aktiver Dienst. Pauschale = feste Stunden statt Berechnung.'),
    h('div.table-wrap', h('table.table.tools-duty-rules',
      h('thead', h('tr', h('th', 'Notdienst'), h('th', 'Beginn'), h('th', 'Ende'), h('th', 'Öffnung von'), h('th', 'Öffnung bis'), h('th', 'Bereitschaft von'), h('th', 'Bereitschaft bis'), h('th', 'Pauschale'))),
      h('tbody', rowsDays)))),
  () => saveDuty(ctx, (r) => { Object.assign(r, structuredClone(DEFAULT_DUTY_COMP)); }, 'Notdienst-Rechner auf Standard zurückgesetzt'));
}

/** Ergebnis als Stunden in die Notdienst-Liste übernehmen (nur Notdienste ohne eigene Stunden) */
function dutyTransfer(ctx, R) {
  const { state } = ctx;
  const year = String(ctx.year);
  const typeOf = (id) => (state.settings.dutyTypes || []).find((t) => t.id === id) || null;
  const noOwn = (d) => d.hours === undefined || d.hours === null || d.hours === '';
  const list = (state.duties || []).filter((d) => String(d.date).startsWith(year) && noOwn(d) && (ctx.pharmacyId === 'all' || d.pharmacyId === ctx.pharmacyId))
    .sort((a, b) => a.date.localeCompare(b.date));
  const open = () => {
    const rows = list.map((d) => ({ d, res: dutyCreditForDate(R, d.date, state.settings), t: typeOf(d.typeId), on: true }));
    const body = h('div.stack',
      h('p', `${rows.length === 1 ? 'Dieser Notdienst' : `Diese ${rows.length} Notdienste`} ${year} ${rows.length === 1 ? 'hat' : 'haben'} noch keine eigenen Stunden (es gilt bisher die Stundenzahl des Notdienst-Typs). Angehakte Zeilen bekommen die berechnete Gutschrift als eigene Stunden.`),
      h('p.warn.tools-small', 'Der Rechner geht vom kompletten Notdienst laut Ihren Regeln aus. Notdienste mit Teil-Typen (z. B. nur Abend) bitte abhaken.'),
      h('div.table-wrap.tools-transfer-wrap', h('table.mini-table.tools-transfer',
        h('thead', h('tr', h('th', ''), h('th', 'Datum'), h('th', 'Typ'), h('th.num', 'bisher'), h('th.num', 'neu'))),
        h('tbody', rows.map((r) => h('tr',
          h('td', h('input', { type: 'checkbox', checked: true, 'aria-label': 'übernehmen', onchange: (e) => { r.on = e.target.checked; } })),
          h('td.nowrap', D.fmt(r.d.date, { weekday: true }), r.res.isHoliday ? ' 🎉' : ''),
          h('td', r.t?.label || '–'),
          h('td.num.nowrap', formatHoursDec(Number(r.t?.hours) || 0)),
          h('td.num.nowrap', h('strong', formatHoursDec(r.res.hours)))))))),
      h('p.muted.tools-small', state.settings.dutyCreditsOvertime
        ? 'Die Notdienst-Stunden werden automatisch auf die Überstundenkonten gebucht (Notdienste → Stunden & Einstellungen).'
        : 'Hinweis: Auf die Überstundenkonten wirken die Stunden erst, wenn unter Notdienste → „Stunden & Einstellungen“ die automatische Gutschrift eingeschaltet ist.'));
    modal({
      title: 'Gutschrift in die Notdienst-Liste übernehmen', wide: true, body,
      actions: [
        { label: 'Abbrechen', kind: 'ghost' },
        { label: 'Übernehmen', kind: 'primary', onClick: () => {
          const pick = new Map(rows.filter((r) => r.on).map((r) => [r.d.id, Math.round(r.res.hours * 100) / 100]));
          if (!pick.size) { toast('Keine Zeile ausgewählt.', { type: 'warn' }); return false; }
          ctx.store.update((s) => { for (const d of s.duties || []) if (pick.has(d.id) && noOwn(d)) d.hours = pick.get(d.id); }, `Notdienst-Gutschrift bei ${pick.size} Notdiensten übernommen`);
          toast(`Stunden bei ${pick.size} Notdiensten eingetragen (Rückgängig mit Strg+Z).`, { type: 'success' });
          return true;
        } },
      ],
    });
  };
  return h('div.tools-transfer-box',
    h('h3', 'Als Stunden-Gutschrift nutzen'),
    h('p.tools-small', list.length
      ? `${list.length} ${list.length === 1 ? 'Notdienst' : 'Notdienste'} ${year} ${list.length === 1 ? 'hat' : 'haben'} noch keine eigenen Stunden. Sie können die berechnete Gutschrift dort eintragen – mit Vorschau, nichts wird ohne Bestätigung geändert.`
      : `Alle Notdienste ${year} haben bereits eigene Stunden (oder es gibt keine). Einzelne Notdienste ändern Sie im „Notdienstplaner“.`),
    h('div.row',
      h('button.btn.btn-small', { type: 'button', disabled: !list.length, onclick: open }, 'Vorschau & übernehmen …'),
      h('a.btn.btn-small.btn-ghost', { href: '#/notdienste' }, 'Zu den Notdiensten')));
}
