// ab 7.63: 📘 Arbeitsanweisungen Chef – Hilfen für Ordner, Dokumente und Verweise aus Terminen.
// Die Angaben stehen in state.instr (Datei des Chefkalenders), die Dokumente auf X: in „Chef-Kalender/Arbeitsanweisungen“.
// Anzeigen, Schreiben und Speichern der Dateien übernimmt das Hauptprogramm (KCHEF.instrShow/instrWrite/instrUpload/instrDel).
import * as store from './store.js';

export const host = () => store.hostApi();
export const ROOT = '';
export const TYPE = {
  docx: { icon: '📝', label: 'Word' }, doc: { icon: '📝', label: 'Word (alt)' }, pdf: { icon: '📕', label: 'PDF' },
  png: { icon: '🖼️', label: 'Bild' }, jpg: { icon: '🖼️', label: 'Bild' }, jpeg: { icon: '🖼️', label: 'Bild' }, gif: { icon: '🖼️', label: 'Bild' }, webp: { icon: '🖼️', label: 'Bild' },
};
export const newId = (p) => p + Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);

export function I(state) {
  const x = state && state.instr;
  return { folders: Array.isArray(x?.folders) ? x.folders : [], docs: Array.isArray(x?.docs) ? x.docs : [] };
}
export const folderById = (state, id) => I(state).folders.find((f) => f.id === id) || null;
export const docById = (state, id) => I(state).docs.find((d) => d.id === id) || null;
export const childFolders = (state, parent) => I(state).folders.filter((f) => (f.parent || '') === (parent || '')).sort((a, b) => a.name.localeCompare(b.name, 'de', { numeric: true }));
export const docsIn = (state, folder) => I(state).docs.filter((d) => (d.folder || '') === (folder || '')).sort((a, b) => a.title.localeCompare(b.title, 'de', { numeric: true }));

/** Weg von oben bis zum Ordner: [{id, name}] (ohne die oberste Ebene) */
export function folderChain(state, id) {
  const out = []; let f = folderById(state, id), n = 0;
  while (f && n++ < 60) { out.unshift(f); f = f.parent ? folderById(state, f.parent) : null; }
  return out;
}
export function pathText(state, folderId) {
  return ['Arbeitsanweisungen', ...folderChain(state, folderId).map((f) => f.name)].join(' › ');
}
/** Ordner samt allen Unterordnern (für Löschen, Zählen und „nicht in sich selbst verschieben“) */
export function subtree(state, id) {
  const out = new Set([id]); let grew = true;
  while (grew) { grew = false; for (const f of I(state).folders) if (f.parent && out.has(f.parent) && !out.has(f.id)) { out.add(f.id); grew = true; } }
  return out;
}
export function countIn(state, id) {
  const t = subtree(state, id);
  return { folders: t.size - 1, docs: I(state).docs.filter((d) => t.has(d.folder)).length };
}
/** Termine, deren Checkliste auf das Dokument verweist */
export function usedBy(state, docId) {
  return (state.events || []).filter((e) => Array.isArray(e.checklist) && e.checklist.some((c) => c && c.instr === docId));
}
export function canEdit() { return !!store.get() && !store.needsUnlock() && !store.needsPassword() && !store.security.isReadOnly(); }

/** Dokument anzeigen (im Fenster des Hauptprogramms). Bei im Programm geschriebenen Word-Dateien: „✍️ Inhalt bearbeiten“. */
export async function openDoc(docId) {
  const H = host(), s = store.get(), d = docById(s, docId);
  if (!d) return false;
  if (!H || typeof H.instrShow !== 'function') return false;
  const used = usedBy(s, d.id).map((e) => e.title || 'Termin');
  return H.instrShow({ title: d.title, file: d.file, ext: d.ext, path: pathText(s, d.folder), used, editable: canEdit() && d.made === 'editor', onEdit: () => editDoc(d.id) });
}
/** Inhalt im Schreib-Fenster ändern (dieselbe Datei – alle Verweise zeigen sofort den neuen Stand) */
export async function editDoc(docId) {
  const H = host(), s = store.get(), d = docById(s, docId);
  if (!d || !H || !canEdit()) return null;
  const r = await H.instrWrite({ title: d.title, file: d.file, path: pathText(s, d.folder) });
  if (!r) return null;
  store.update((x) => { const y = (x.instr?.docs || []).find((z) => z.id === docId); if (y) Object.assign(y, { title: r.title, size: r.size, updatedAt: new Date().toISOString() }); }, `Arbeitsanweisung „${r.title}“ geändert`);
  return r;
}
/** Neue Anweisung schreiben (im Ordner folder) */
export async function writeNew(folder) {
  const H = host(), s = store.get();
  if (!H || !canEdit()) return null;
  const r = await H.instrWrite({ title: '', path: pathText(s, folder) });
  if (!r) return null;
  const id = newId('ia'), now = new Date().toISOString();
  store.update((x) => { x.instr ||= { folders: [], docs: [] }; (x.instr.docs ||= []).push({ id, title: r.title, folder: folder || '', file: r.file, ext: 'docx', size: r.size, name: '', made: 'editor', createdAt: now, updatedAt: now }); }, `Arbeitsanweisung „${r.title}“ angelegt`);
  return id;
}
/** Dateien hochladen (Auswahl-Fenster) oder hineingezogene Dateien übernehmen */
export async function upload(folder, files) {
  const H = host();
  if (!H || !canEdit()) return [];
  const list = await H.instrUpload(files || null);
  if (!list || !list.length) return [];
  const now = new Date().toISOString();
  store.update((x) => { x.instr ||= { folders: [], docs: [] }; x.instr.docs ||= [];
    for (const r of list) x.instr.docs.push({ id: r.id, title: r.title, folder: folder || '', file: r.file, ext: r.ext, size: r.size, name: r.name || '', made: 'upload', createdAt: now, updatedAt: now }); },
  list.length === 1 ? `Arbeitsanweisung „${list[0].title}“ hochgeladen` : `${list.length} Arbeitsanweisungen hochgeladen`);
  return list.map((r) => r.id);
}
/** Dateien im Ordner auf X:, die keine Anweisung mehr benutzt und die älter als 14 Tage sind, löschen (höchstens einmal je Sitzung).
    So bleibt „Rückgängig“ nach dem Löschen oder Ersetzen zwei Wochen lang möglich. */
let cleaned = false;
export function cleanFiles() {
  const H = host(), s = store.get();
  if (cleaned || !H || typeof H.instrGc !== 'function' || !canEdit() || !s) return;
  cleaned = true;
  setTimeout(() => { try { H.instrGc(I(store.get()).docs.map((d) => d.file)); } catch (e) { console.warn('Arbeitsanweisungen aufräumen', e); } }, 4000);
}
/** Neue Fassung einer hochgeladenen Datei (gleiche Anweisung, alle Verweise bleiben) */
export async function replaceFile(docId) {
  const H = host(), d = docById(store.get(), docId);
  if (!H || !d || !canEdit()) return false;
  const list = await H.instrUpload(null, true);
  if (!list || !list.length) return false;
  const r = list[0], old = d.file;
  store.update((x) => { const y = (x.instr?.docs || []).find((z) => z.id === docId); if (y) Object.assign(y, { file: r.file, ext: r.ext, size: r.size, name: r.name || y.name, made: 'upload', updatedAt: new Date().toISOString() }); }, `Neue Fassung von „${d.title}“`);
  return true;   // die alte Datei bleibt noch 14 Tage liegen (Rückgängig), dann räumt cleanFiles() sie weg
}
