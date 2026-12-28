// ab 7.44: Kästchen „📅 Auch im Personalkalender anzeigen“ im Termin-Fenster des Chefkalenders.
// Gespeichert am Termin: toMain (true/false) und mainFor (Arbeitsplätze; leer = alle). Die Übertragung macht core/bridge.js.
import { h } from './dom.js';

const host = (() => { try { return window.parent && window.parent !== window && window.parent.KCHEF ? window.parent.KCHEF : null; } catch { return null; } })();

export function shareBox(e, privInput) {
  if (!host || typeof host.share !== 'function') return { el: null, read: () => ({}) };
  const roles = (() => { try { return host.roles(); } catch { return []; } })();
  const sel = new Set(Array.isArray(e.mainFor) && e.mainFor.length ? e.mainFor : roles.map((r) => r[0]));
  const cb = h('input.share-main', { type: 'checkbox', checked: !!e.toMain });
  const boxes = roles.map(([k, name]) => { const i = h('input.share-role', { type: 'checkbox', checked: sel.has(k), 'data-role': k }); return { k, i, el: h('label.check.share-rl', i, h('span', name)) }; });
  const warn = h('p.muted.share-warn', '🔒 Private Termine werden nie in den Personalkalender übertragen.');
  const who = h('div.share-who', h('span.field-label', 'Für welche Arbeitsplätze?'), h('div.row', boxes.map((b) => b.el)));
  const sync = () => {
    const priv = !!(privInput && privInput.checked);
    cb.disabled = priv; warn.classList.toggle('hidden', !priv);
    who.classList.toggle('hidden', !cb.checked || priv);
  };
  cb.addEventListener('change', sync); if (privInput) privInput.addEventListener('change', sync);
  const el = h('div.share-box.cal-span',
    h('label.check.share-lbl', cb, h('span', h('strong', '📅 Auch im Personalkalender anzeigen'), ' (normaler Kalender „Kalender & Aufgaben“, nicht der Urlaubskalender)')),
    h('p.muted.share-hint', 'Ändern oder löschen Sie den Termin hier, ändert bzw. verschwindet er dort automatisch. Dort kann er nur angesehen und abgehakt werden.'),
    who, warn);
  sync();
  return {
    el,
    read: () => {
      const on = cb.checked && !(privInput && privInput.checked);
      const f = boxes.filter((b) => b.i.checked).map((b) => b.k);
      return { toMain: on, mainFor: on && f.length && f.length < roles.length ? f : [] };
    },
    valid: () => !cb.checked || (privInput && privInput.checked) || boxes.some((b) => b.i.checked),
  };
}
