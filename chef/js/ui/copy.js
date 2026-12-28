// ab 7.46: Termine zwischen Chefkalender und Personalkalender (Kalender Apotheke) kopieren oder verschieben.
// Kopie = eigener, bearbeitbarer Termin im anderen Kalender mit Verknüpfung (Chef: mainCopy, Personalkalender: chefCopy).
// Wird einer der beiden geändert oder gelöscht, fragt das Programm, ob die Kopie mitgeändert bzw. mitgelöscht werden soll.
import { h, toast, confirmDialog } from './dom.js';
import * as store from '../core/store.js';

const host = (() => { try { return window.parent && window.parent !== window && window.parent.KCHEF && window.parent.KCHEF.copyToMain ? window.parent.KCHEF : null; } catch { return null; } })();
export const available = () => !!host;

export function toX(e) {
  return { cid: String(e.id), title: String(e.title || ''), date: e.date, endDate: e.endDate || '', time: e.time || '', endTime: e.endTime || '', note: String(e.note || ''),
    repeat: e.repeat || 'none', repeatUntil: e.repeatUntil || '', exDates: Array.isArray(e.exDates) ? e.exDates : [], for: [] };
}
const linked = (e) => !!(host && e && e.mainCopy && host.mainHas(e.mainCopy));

/** Knöpfe im Termin-Fenster (nur gespeicherte, nicht private Termine) */
export function copyBox(ev, close) {
  if (!host || !ev || !ev.id || ev.private || ev.category === 'privat') return null;
  const cur = () => (store.get().events || []).find((x) => x.id === ev.id);
  const box = h('div.share-box.copy-box.cal-span');
  const draw = () => {
    box.replaceChildren();
    const e = cur(); if (!e) return;
    box.append(h('strong', '📋 Personalkalender (normaler Kalender)'));
    if (linked(e)) box.append(h('p.muted.copy-linked', '🔗 Es gibt eine Kopie im Personalkalender. Ändern oder löschen Sie diesen Termin, werden Sie gefragt, ob die Kopie mitgeändert wird.'));
    box.append(h('div.row',
      linked(e) ? null : h('button.btn.btn-small.copy-main', { type: 'button', title: 'Gespeicherten Stand als eigenen Termin in den Personalkalender kopieren (mit Verknüpfung)', onclick: () => copy(false) }, '📋 In den Personalkalender kopieren'),
      h('button.btn.btn-small.move-main', { type: 'button', title: 'In den Personalkalender verschieben – hier wird er gelöscht', onclick: () => copy(true) }, '➡️ In den Personalkalender verschieben')),
      h('p.muted.share-hint', 'Es wird der zuletzt gespeicherte Stand übernommen.'));
  };
  async function copy(move) {
    const e = cur(); if (!e) return;
    if (move && !(await confirmDialog(`„${e.title}“ in den Personalkalender verschieben? Im Chefkalender wird der Termin dann gelöscht.`, { title: 'Termin verschieben', ok: 'Verschieben' }))) return;
    let id = null;
    if (move && linked(e)) { id = e.mainCopy; await host.updateMain(id, toX(e), true); }
    else id = await host.copyToMain(toX(e), move);
    if (!id) { toast('Der Personalkalender konnte nicht speichern – bitte noch einmal versuchen.', { type: 'error' }); return; }
    if (move) { store.update((d) => { d.events = d.events.filter((x) => x.id !== e.id); }, `Termin „${e.title}“ in den Personalkalender verschoben`); toast('➡️ In den Personalkalender verschoben', { type: 'success' }); const x = box.closest('.modal')?.querySelector('.modal-head .icon-btn'); if (x) x.click(); else if (close) close(); return; }
    store.update((d) => { const x = d.events.find((y) => y.id === e.id); if (x) x.mainCopy = id; }, `Termin „${e.title}“ in den Personalkalender kopiert`);
    toast('📋 In den Personalkalender kopiert', { type: 'success' });
    draw();
  }
  draw();
  return box;
}

/** Nach dem Speichern: Kopie mitändern? */
export async function afterSave(id) {
  const e = (store.get().events || []).find((x) => x.id === id);
  if (!linked(e)) return;
  if (await confirmDialog(`Diesen Termin gibt es auch als Kopie im Personalkalender. Dort auch ändern?`, { title: '🔗 Kopie im Personalkalender', ok: 'Auch dort ändern' })) {
    const ok = await host.updateMain(e.mainCopy, toX(e));
    toast(ok ? '🔗 Kopie im Personalkalender geändert' : 'Die Kopie im Personalkalender konnte nicht geändert werden.', { type: ok ? 'success' : 'error' });
  }
}
/** Nach dem Löschen: Kopie mitlöschen? (e = gelöschter Termin) */
export async function afterDelete(e) {
  if (!linked(e)) return;
  if (await confirmDialog(`Die Kopie „${e.title}“ im Personalkalender auch löschen?`, { title: '🔗 Kopie im Personalkalender', ok: 'Auch dort löschen', danger: true })) {
    const ok = await host.deleteMain(e.mainCopy);
    toast(ok ? '🗑 Kopie im Personalkalender gelöscht' : 'Die Kopie konnte nicht gelöscht werden.', { type: ok ? 'success' : 'error' });
  }
}
