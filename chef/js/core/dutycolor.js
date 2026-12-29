// ab 7.62 (Wunsch des Nutzers): Notdienst im Planer so deutlich wie ein Feiertag – die Spalte in der Farbe des Notdienst-Apothekers.
// Farbe je Apotheker unter ⚙️ → 🚑 Notdienst-Arten & Stunden („Farben im Planer“). Gespeichert in state.settings.dutyColors
// = { <Mitarbeiter-ID>: '#rrggbb' } (nur Ergänzung). Ohne eigene Farbe bekommt jeder Apotheker eine feste Farbe aus der Palette.
import * as E from './engine.js';

export const DUTY_PALETTE = ['#d62828', '#1d4ed8', '#16a34a', '#9333ea', '#ea580c', '#0891b2', '#c026d3', '#ca8a04', '#be123c', '#4d7c0f'];
const HEX = /^#[0-9a-f]{6}$/i;

/** Apotheker für Notdienste: Rolle mit Besetzung „Apotheker“ oder „darf Notdienst“, dazu alle, die schon als Notdienst-Apotheker eingeteilt sind */
export function dutyPharmacists(state) {
  const ids = new Set((state.duties || []).map((d) => d.apoId).filter(Boolean));
  const list = (state.staff || []).filter((st) => E.getRole(state, st.roleId)?.staffing === 'apo' || st.canDoDuty || ids.has(st.id));
  return list.slice().sort((a, b) => String(a.name || '').localeCompare(String(b.name || ''), 'de') || String(a.id).localeCompare(String(b.id)));
}
export function dutyColorDefault(state, id) {
  const i = dutyPharmacists(state).findIndex((s) => s.id === id);
  return DUTY_PALETTE[(i < 0 ? 0 : i) % DUTY_PALETTE.length];
}
export function dutyColor(state, id) {
  if (!id) return '#d62828';
  const c = state.settings?.dutyColors?.[id];
  return typeof c === 'string' && HEX.test(c) ? c.toLowerCase() : dutyColorDefault(state, id);
}
/** Gut lesbare Schriftfarbe auf dieser Farbe */
export function dutyText(hex) {
  const n = parseInt(String(hex).slice(1), 16);
  const r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
  return (r * 299 + g * 587 + b * 114) / 1000 > 150 ? '#111' : '#fff';
}
