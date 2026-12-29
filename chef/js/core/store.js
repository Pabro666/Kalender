// Speicher des Chefkalenders – eingebaut in „Kalender Apotheke“ (ab Version 7.42 des Hauptprogramms).
//
// – Ab 7.44 (Wunsch des Nutzers): Die Datei ist NICHT mehr verschlüsselt – nur der Kalender selbst ist mit dem Passwort
//   geschützt. Datei Chef-Kalender/chef-kalender-daten.json im Ordner „Chef-Kalender“ neben der Datendatei des
//   Hauptprogramms: { app, plain: 1, kdf, iterations, wraps (Passwort-Prüfung wie bisher), saveId, savedAt, state }.
//   Eine alte, verschlüsselte Datei (7.42/7.43, Tresor-Format aus crypto.js) wird beim ersten Entsperren umgewandelt.
//   Den Ordner kennt das Hauptprogramm (window.parent.KCHEF.dir()) – hier wird kein Ordner gewählt.
// – Ohne Passwort wird nichts gespeichert: Bei der Ersteinrichtung liegen die Daten nur im Arbeitsspeicher,
//   bis ein Passwort festgelegt ist (security.enable).
// – Entsperren einmal am Tag je PC (Wunsch des Nutzers): Der Schlüssel (nicht auslesbar) liegt in IndexedDB,
//   gilt nur am selben Tag und nur, solange Edge offen ist (Merker in sessionStorage). 🔒 löscht ihn sofort.
// – Mehrere Chef-PCs: Vor jedem Schreiben wird die Datei frisch gelesen. Hat ein anderer PC inzwischen gespeichert,
//   werden die eigenen, noch nicht gespeicherten Änderungen auf dessen Stand noch einmal angewendet (wie mutate()
//   im Hauptprogramm). Danach wird geprüft, ob die eigene Fassung wirklich in der Datei steht.
// – Jeden Tag eine (verschlüsselte) Sicherung in Chef-Kalender/Sicherungen/chef-sicherung-JJJJ-MM-TT.json.
// Die Schnittstelle (get, update, undo, security, …) ist dieselbe wie im eigenständigen Chef-Kalender.
import { migrate, emptyState } from './model.js';
import * as C from './crypto.js';
import * as SH from './shared.js';
import { invalidate } from './engine.js';

export const STORAGE_PREFIX = 'kalchef_';   // bewusst anders als der eigenständige Chef-Kalender („chefkalender_“)
export const DATA_FILE_NAME = 'chef-kalender-daten.json';
export const DATA_DIR = 'Chef-Kalender';
const BACKUP_DIR = 'Sicherungen';
const MAX_BACKUPS = 60;
const MAX_UNDO = 100;
const MIN_PASSWORD_LENGTH = 4;   // Wunsch des Nutzers: Länge selbst bestimmen, auch 4 Zeichen erlaubt
const READONLY_MSG = 'Nur-Lesen-Modus: Änderungen nicht möglich';
const IDB_NAME = STORAGE_PREFIX + 'db';
const SESS_KEY = STORAGE_PREFIX + 'sitzung';
const POLL_MS = 10000;

const host = (() => { try { return window.parent && window.parent !== window && window.parent.KCHEF ? window.parent.KCHEF : null; } catch { return null; } })();
export function hostApi() { return host; }

let state = null;
const listeners = new Set();
const undoStack = [];
const redoStack = [];
let sec = { vault: null, legacy: null, ok: false, dek: null, role: null, via: null, failures: 0, day: null };   // vault = Passwort-Hüllen (Prüfung), legacy = alte verschlüsselte Datei
let fileState = null;   // Daten aus der (unverschlüsselten) Datei, werden erst nach dem Passwort benutzt
let base = { saveId: null, mod: 0, size: -1 };   // Stand der Datei, auf dem `state` beruht
let pending = [];                                  // noch nicht gespeicherte Änderungen (zum erneuten Anwenden)
let queue = Promise.resolve();
let saveTimer = null;
let saving = false;
let loadError = null;
let lastSaveInfo = { at: null, ok: true, error: null };
let backupCache = [];

const today = () => { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const isDemo = () => !!(host && host.demo && host.demo());
/* ab 7.44: Datei lesen → {kind:'plain', obj} | {kind:'enc', vault} | null (kaputt) */
function parseFile(text) {
  let o; try { o = JSON.parse(text); } catch { return null; }
  if (o && o.app === 'chef-kalender' && o.plain === 1 && Array.isArray(o.wraps) && o.state && typeof o.state === 'object') return { kind: 'plain', obj: o };
  return C.isVault(o) ? { kind: 'enc', vault: o } : null;
}
/* Passwort-Hüllen in der Form, die crypto.js zum Prüfen erwartet (die Daten selbst sind nicht mehr verschlüsselt) */
const lockOf = (o) => ({ app: 'chef-kalender', vault: C.VAULT_VERSION, kdf: o.kdf || 'PBKDF2-SHA-256', iterations: o.iterations, wraps: o.wraps, iv: '-', data: '', saveId: o.saveId || null });
const newSaveId = () => C.toB64(C.randomBytes(9)).replace(/[^A-Za-z0-9]/g, 'x');
const plainText = (lock, st, saveId) => JSON.stringify({ app: 'chef-kalender', plain: 1, kdf: lock.kdf || 'PBKDF2-SHA-256', iterations: lock.iterations, wraps: lock.wraps, saveId, savedAt: new Date().toISOString(), state: st });

export function get() { if (state && SH.apply(state)) invalidate(state); return state; }   // ab 7.44: gemeinsame Einstellungen darüberlegen
/* Haben sich die gemeinsamen Einstellungen im Hauptprogramm geändert? → neu zeichnen (nicht beim Tippen oder bei offenem Fenster) */
let lastRev = null;
if (typeof window !== 'undefined' && SH.available()) setInterval(() => {
  if (!state || !SH.on(state)) return;
  const r = SH.rev(); if (r === lastRev) return;
  if (document.querySelector('.modal-backdrop') || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '') || document.activeElement?.isContentEditable) return;
  lastRev = r; emit({ label: 'Gemeinsame Einstellungen', silent: true, shared: true });
}, 2000);
export function subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); }
function emit(meta) { for (const fn of listeners) { try { fn(state, meta); } catch (e) { console.error(e); } } }

/* ---------- Datei auf X: (über den Ordner des Hauptprogramms) ---------- */
async function folder(create) {
  const d = host && host.dir ? host.dir() : null;
  if (!d) throw new Error('Das Hauptprogramm ist nicht mit dem Datenordner verbunden.');
  return d.getDirectoryHandle(DATA_DIR, { create: !!create });
}
const notFound = (e) => e && (e.name === 'NotFoundError' || e.name === 'TypeMismatchError');
async function statFile() {
  if (isDemo()) { const t = localStorage.getItem(STORAGE_PREFIX + 'demo_file'); return t ? { mod: t.length, size: t.length } : null; }
  try { const f = await (await (await folder(false)).getFileHandle(DATA_FILE_NAME)).getFile(); return f.size ? { mod: f.lastModified, size: f.size } : null; }
  catch (e) { if (notFound(e)) return null; throw e; }
}
async function readFile() {
  if (isDemo()) { const t = localStorage.getItem(STORAGE_PREFIX + 'demo_file'); return t ? { text: t, mod: t.length, size: t.length } : null; }
  try {
    const f = await (await (await folder(false)).getFileHandle(DATA_FILE_NAME)).getFile();
    const text = await f.text();
    return text.trim() ? { text, mod: f.lastModified, size: f.size } : null;
  } catch (e) { if (notFound(e)) return null; throw e; }
}
async function writeText(text) {
  if (isDemo()) { localStorage.setItem(STORAGE_PREFIX + 'demo_file', text); return; }
  const d = await folder(true);
  const w = await (await d.getFileHandle(DATA_FILE_NAME, { create: true })).createWritable();
  await w.write(text); await w.close();
  // Tagessicherung (verschlüsselt wie die Datei selbst): die erste Fassung des Tages
  try {
    const bd = await d.getDirectoryHandle(BACKUP_DIR, { create: true }), name = 'chef-sicherung-' + today() + '.json';
    let exists = true; try { await bd.getFileHandle(name); } catch { exists = false; }
    if (!exists) { const bw = await (await bd.getFileHandle(name, { create: true })).createWritable(); await bw.write(text); await bw.close(); refreshBackups(); }
  } catch { /* Sicherung ist nur eine Zugabe */ }
}

/* ---------- Schlüssel für heute (einmal am Tag entsperren) ---------- */
function idb() {
  return new Promise((res, rej) => { const r = indexedDB.open(IDB_NAME, 1); r.onupgradeneeded = () => r.result.createObjectStore('kv'); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
}
async function idbGet(k) { const db = await idb(); return new Promise((res, rej) => { const t = db.transaction('kv').objectStore('kv').get(k); t.onsuccess = () => res(t.result); t.onerror = () => rej(t.error); }); }
async function idbSet(k, v) { const db = await idb(); return new Promise((res, rej) => { const t = db.transaction('kv', 'readwrite').objectStore('kv').put(v, k); t.onsuccess = () => res(); t.onerror = () => rej(t.error); }); }
async function keepDayKey() {
  try {
    const tok = C.toB64(C.randomBytes(16));
    await idbSet('day', { dek: sec.legacy ? sec.dek : null, role: sec.role, via: sec.via, day: today(), tok });
    sessionStorage.setItem(SESS_KEY, tok);
  } catch (e) { console.warn('Schlüssel für heute nicht gemerkt', e); }
}
async function dropDayKey() { try { sessionStorage.removeItem(SESS_KEY); } catch { /* egal */ } try { await idbSet('day', null); } catch { /* egal */ } }
async function tryDayKey() {
  try {
    const o = await idbGet('day'), tok = sessionStorage.getItem(SESS_KEY);
    if (!o || o.day !== today() || !tok || o.tok !== tok) return false;
    if (sec.legacy) { if (!o.dek) return false; state = migrate(JSON.parse(await C.openVault(sec.legacy, o.dek))); sec = { ...sec, dek: o.dek }; }
    else state = migrate(structuredClone(fileState));
    sec = { ...sec, ok: true, role: o.role, via: o.via, day: o.day };
    if (sec.legacy) convertLater();
    return true;
  } catch { return false; }
}

/* ---------- Laden ---------- */
/** Liest die Datei von X:. Ist der Chefkalender heute an diesem PC schon entsperrt worden, sind die Daten gleich da. */
export async function load() {
  loadError = null; state = null; fileState = null; sec = { vault: null, legacy: null, ok: false, dek: null, role: null, via: null, failures: 0, day: null };
  undoStack.length = 0; redoStack.length = 0; pending = [];
  let f = null;
  try { f = await readFile(); } catch (e) { loadError = e; console.warn('Chefkalender-Datei', e); }
  if (f) {
    const pf = parseFile(f.text);
    if (!pf) loadError = new Error('Die Datei des Chefkalenders auf X: ist beschädigt oder unvollständig. Sie wird nicht überschrieben.');
    else {
      if (pf.kind === 'plain') { sec.vault = lockOf(pf.obj); fileState = pf.obj.state; } else { sec.vault = pf.vault; sec.legacy = pf.vault; }
      base = { saveId: (pf.obj || pf.vault).saveId || null, mod: f.mod, size: f.size }; await tryDayKey();
    }
  } else base = { saveId: null, mod: 0, size: -1 };
  if (state) refreshBackups();
  return state;
}
/** Grund, warum der Chefkalender nicht geöffnet werden kann (oder null) */
export function problem() { return loadError ? (loadError.message || String(loadError)) : null; }

/** true nur, wenn auf X: noch NICHTS liegt → Ersteinrichtung */
export function isEmpty() { return !state && !sec.vault && !loadError; }
/** Daten sind verschlüsselt vorhanden, aber noch nicht entsperrt */
export function needsUnlock() { return !!sec.vault && !sec.ok; }
/** Ersteinrichtung: Daten gewählt, aber noch kein Passwort (es wird noch nichts gespeichert) */
export function needsPassword() { return !!state && !sec.vault; }
function isReadOnly() { return sec.ok && sec.role === 'viewer'; }
/* alte verschlüsselte Datei → beim nächsten Speichern unverschlüsselt schreiben */
function convertLater() { if (sec.role === 'admin') { pending.push((x) => x); scheduleSave(); } }

function blocked() {
  if (needsUnlock()) throw new Error('Der Chefkalender ist gesperrt.');
  if (isReadOnly()) { emit({ label: READONLY_MSG, blocked: true }); return true; }
  return false;
}

/* ---------- Ändern ---------- */
function pushUndo(label) {
  undoStack.push({ label, json: JSON.stringify(state) });
  if (undoStack.length > MAX_UNDO) undoStack.shift();
  redoStack.length = 0;
}
const applyOp = (x, op) => { const r = op(x); return r && typeof r === 'object' && r.settings ? r : x; };
function queueOp(op) { if (!sec.vault) return; pending.push(op); scheduleSave(); }

/** Setzt einen kompletten Zustand (Import, Ersteinrichtung, Sicherung) */
export function replace(next, label = 'Daten ersetzt') {
  if (sec.vault && blocked()) return;
  if (state) pushUndo(label);
  state = migrate(structuredClone(next));
  const snap = JSON.stringify(state);
  queueOp(() => JSON.parse(snap));
  emit({ label, replace: true });
}
export function init(next) { replace(next || emptyState(), 'Ersteinrichtung'); }

/** Ändert den Zustand. fn bekommt eine Kopie (draft) und darf sie direkt verändern. */
export function update(fn, label = 'Änderung') {
  if (blocked()) return;
  pushUndo(label);
  state = applyOp(structuredClone(state), fn);
  queueOp((x) => fn(x));
  emit({ label });
}

export function canUndo() { return !isReadOnly() && undoStack.length > 0; }
export function canRedo() { return !isReadOnly() && redoStack.length > 0; }
export function undoLabel() { return undoStack.at(-1)?.label || ''; }
export function redoLabel() { return redoStack.at(-1)?.label || ''; }
export function undo() {
  if (needsUnlock()) return;
  if (isReadOnly()) { emit({ label: READONLY_MSG, blocked: true }); return; }
  const u = undoStack.pop(); if (!u) return;
  redoStack.push({ label: u.label, json: JSON.stringify(state) });
  state = migrate(JSON.parse(u.json)); const snap = u.json; queueOp(() => migrate(JSON.parse(snap)));
  emit({ label: 'Rückgängig: ' + u.label, undo: true });
}
export function redo() {
  if (needsUnlock()) return;
  if (isReadOnly()) { emit({ label: READONLY_MSG, blocked: true }); return; }
  const r = redoStack.pop(); if (!r) return;
  undoStack.push({ label: r.label, json: JSON.stringify(state) });
  state = migrate(JSON.parse(r.json)); const snap = r.json; queueOp(() => migrate(JSON.parse(snap)));
  emit({ label: 'Wiederholt: ' + r.label, redo: true });
}

/* ---------- Speichern (verschlüsselt, mit erneutem Anwenden bei gleichzeitigem Speichern) ---------- */
function scheduleSave() { clearTimeout(saveTimer); saveTimer = setTimeout(() => { saveTimer = null; enqueueSave(); }, 300); }
function enqueueSave() { queue = queue.then(doSave).catch((e) => { console.error(e); }); return queue; }
async function doSave() {
  if (!pending.length || !sec.ok || sec.role !== 'admin' || !sec.vault) return;
  saving = true;
  try {
    for (let tries = 0; ; tries++) {
      const ops = pending.slice(), f = await readFile();
      let cur = state, merged = false, lock = sec.vault;
      if (f) {
        const pf = parseFile(f.text);
        if (!pf) throw new Error('Die Datei des Chefkalenders auf X: ist beschädigt – sie wird nicht überschrieben.');
        const fileId = (pf.obj || pf.vault).saveId || null;
        lock = pf.kind === 'plain' ? lockOf(pf.obj) : pf.vault;
        if (fileId !== base.saveId) {   // ein anderer Chef-PC hat inzwischen gespeichert
          let x;
          if (pf.kind === 'plain') x = migrate(structuredClone(pf.obj.state));
          else if (sec.dek) x = migrate(JSON.parse(await C.openVault(pf.vault, sec.dek)));
          else throw new Error('Ein anderer Chef-PC hat mit einem älteren Programmstand gespeichert. Bitte dort kurz warten (er aktualisiert sich von selbst) und hier neu laden.');
          for (const op of ops) { try { x = applyOp(x, op); } catch (e) { console.warn('Änderung nicht übertragbar', e); } }
          cur = x; merged = true;
        }
      }
      const saveId = newSaveId();
      const g = await statFile();
      if (tries < 4 && ((f && (!g || g.mod !== f.mod || g.size !== f.size)) || (!f && g))) { await sleep(60 + Math.random() * 160); continue; }   // gerade geändert → noch einmal
      const text = plainText(lock, cur, saveId), next = { ...lockOf({ ...lock, saveId }) };
      await writeText(text);
      await sleep(30 + Math.random() * 60);
      const chk = await readFile();
      if (tries < 4 && (!chk || !chk.text.includes(saveId))) { await sleep(80 + Math.random() * 200); continue; }   // ein anderer PC hat im selben Moment geschrieben
      sec.vault = next; sec.legacy = null; base = { saveId, mod: chk ? chk.mod : 0, size: chk ? chk.size : text.length };
      pending.splice(0, ops.length);
      if (merged) {   // Stand des anderen PCs + eigene Änderungen anzeigen (auch die, die während des Speicherns dazukamen)
        let x = cur; for (const op of pending) { try { x = applyOp(x, op); } catch { /* s. o. */ } }
        state = x; undoStack.length = 0; redoStack.length = 0;
        emit({ label: 'Mit dem Stand eines anderen Chef-PCs zusammengeführt', replace: true, silent: true });
      }
      const wasErr = !lastSaveInfo.ok;
      lastSaveInfo = { at: new Date().toISOString(), ok: true, error: null };
      if (wasErr || merged) emit({ label: 'Gespeichert', silent: true });
      break;
    }
  } catch (e) {
    lastSaveInfo = { ...lastSaveInfo, ok: false, error: String(e && e.message || e) };
    emit({ label: 'Speichern fehlgeschlagen', silent: true, saveError: true });
    throw e;
  } finally { saving = false; }
  if (pending.length) scheduleSave();
}
/** Wartet, bis alles gespeichert ist */
export async function flushPending() { clearTimeout(saveTimer); saveTimer = null; for (let i = 0; i < 20 && (pending.length || saving); i++) { await enqueueSave(); if (!lastSaveInfo.ok) break; } }
export function hasPendingWrites() { return pending.length > 0 || saving; }

/** Neuer Stand eines anderen Chef-PCs? (läuft alle 10 Sekunden, nur wenn nichts zu speichern ist) */
export async function poll() {
  if (!sec.ok || !sec.vault || pending.length || saving || saveTimer) return false;
  if (typeof document !== 'undefined' && document.activeElement?.isContentEditable) return false;   // ab 7.67: beim Schreiben in der Monatsnotiz nicht neu zeichnen
  try {
    const g = await statFile();
    if (!g || (g.mod === base.mod && g.size === base.size)) return false;
    const f = await readFile(); if (!f) return false;
    const pf = parseFile(f.text); if (!pf) return false;
    const v = pf.obj || pf.vault;
    if ((v.saveId || null) === base.saveId) { base = { ...base, mod: f.mod, size: f.size }; return false; }
    if (pending.length || saving) return false;
    let next;
    if (pf.kind === 'plain') next = migrate(structuredClone(pf.obj.state));
    else { if (!sec.dek) return false; try { next = migrate(JSON.parse(await C.openVault(pf.vault, sec.dek))); } catch { await security.lock(); return true; } }
    state = next; sec.vault = pf.kind === 'plain' ? lockOf(pf.obj) : pf.vault; sec.legacy = pf.kind === 'plain' ? null : pf.vault; base = { saveId: v.saveId || null, mod: f.mod, size: f.size };
    undoStack.length = 0; redoStack.length = 0;
    emit({ label: 'Neuer Stand von einem anderen Chef-PC', replace: true, silent: true, remote: true });
    return true;
  } catch (e) { console.warn('Chefkalender: Abgleich', e); return false; }
}
if (typeof window !== 'undefined' && host) {
  setInterval(() => { if (document.visibilityState !== 'hidden' || true) poll(); }, POLL_MS);
  window.addEventListener('pagehide', () => { if (pending.length) enqueueSave(); });
}

export function saveInfo() {
  return { ...lastSaveInfo, file: true, fileName: DATA_FILE_NAME, folderName: DATA_DIR, encrypted: false, passwordProtected: !!sec.vault, pending: pending.length > 0, needsPassword: needsPassword() };
}

/* ---------- Sicherungen auf X: ---------- */
async function refreshBackups() {
  try {
    if (isDemo()) { backupCache = []; return; }
    const bd = await (await folder(false)).getDirectoryHandle(BACKUP_DIR, { create: false });
    const list = [];
    for await (const [name, fh] of bd.entries()) {
      const m = /^chef-sicherung-(\d{4}-\d{2}-\d{2})\.json$/.exec(name); if (!m) continue;
      let size = 0; try { size = (await fh.getFile()).size; } catch { /* egal */ }
      list.push({ day: m[1], at: m[1] + 'T00:00:00', size, encrypted: false });
    }
    list.sort((a, b) => (a.day < b.day ? 1 : -1));
    const old = list.slice(MAX_BACKUPS);
    for (const b of old) { try { await bd.removeEntry('chef-sicherung-' + b.day + '.json'); } catch { /* egal */ } }
    const next = list.slice(0, MAX_BACKUPS);
    const changed = JSON.stringify(next) !== JSON.stringify(backupCache);
    backupCache = next;
    if (changed) emit({ label: 'Sicherungen', silent: true });
  } catch { backupCache = []; }
}
/** Ab 7.57: benannte Sicherung vor großen Änderungen (z. B. Excel zusammenführen):
 *  Chef-Kalender/Sicherungen/chef-sicherung-JJJJ-MM-TT-HHMM-<tag>.json. Wird nicht automatisch gelöscht. Liefert den Dateinamen oder '' (Demo/Fehler). */
export async function backupNow(tag = 'manuell') {
  if (isDemo() || !state) return '';
  await flushPending();
  const t = new Date(), hm = String(t.getHours()).padStart(2, '0') + String(t.getMinutes()).padStart(2, '0');
  const name = 'chef-sicherung-' + today() + '-' + hm + '-' + String(tag).replace(/[^a-z0-9-]/gi, '').slice(0, 30) + '.json';
  const bd = await (await folder(true)).getDirectoryHandle(BACKUP_DIR, { create: true });
  const w = await (await bd.getFileHandle(name, { create: true })).createWritable();
  await w.write(exportJSON()); await w.close();
  return name;
}
/** [{day, at, size, encrypted}] – neueste zuerst (wird im Hintergrund aufgefrischt) */
export function listBackups() { setTimeout(refreshBackups, 0); return backupCache.slice(); }
export async function restoreBackup(day) {
  if (blocked()) return false;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) throw new Error('Sicherung nicht gefunden');
  const bd = await (await folder(false)).getDirectoryHandle(BACKUP_DIR, { create: false });
  const t = await (await (await bd.getFileHandle('chef-sicherung-' + day + '.json')).getFile()).text();
  const pf = parseFile(t); if (!pf) throw new Error('Die Sicherung ist beschädigt.');
  let st;
  if (pf.kind === 'plain') st = pf.obj.state;
  else if (sec.dek) { try { st = JSON.parse(await C.openVault(pf.vault, sec.dek)); } catch { st = null; } }
  if (!st && pf.kind === 'enc') st = await parseImportAsync(t);   // ältere verschlüsselte Sicherung: Passwort von damals abfragen
  replace(st, 'Sicherung vom ' + day + ' wiederhergestellt');
  return true;
}

/* ---------- Export / Import ---------- */
export function exportJSON() {   // ab 7.44 immer unverschlüsselt (wie die Datei auf X:)
  if (!state) throw new Error('Der Chefkalender ist gesperrt.');
  return JSON.stringify({ app: 'chef-kalender', exportedAt: new Date().toISOString(), state }, null, 1);
}
export async function exportJSONAsync(opts = {}) { await flushPending(); return exportJSON(opts); }
export function isEncryptedBackup(text) { return !!C.parseVaultText(text); }
export function parseImport(text) {
  const obj = JSON.parse(text);
  if (obj && obj.app === 'chef-kalender' && obj.plain === 1 && obj.state) return migrate(obj.state);   // Datei/Tagessicherung ab 7.44
  if (C.isVault(obj)) { const e = new Error('Diese Sicherung ist mit einem Passwort verschlüsselt.'); e.code = 'ENCRYPTED'; throw e; }
  if (obj && obj.app === 'chef-kalender' && obj.state) return migrate(obj.state);
  if (obj && obj.settings && obj.staff) return migrate(obj);
  throw new Error('Diese Datei ist keine Sicherung des Chef-Kalenders.');
}
export async function parseImportAsync(text, askPassword = defaultAskPassword) {
  const vault = C.parseVaultText(text);
  if (!vault) return parseImport(text);
  for (let attempt = 1; attempt <= 5; attempt++) {
    const pw = await askPassword(attempt, attempt > 1);
    if (pw === null || pw === undefined || pw === '') { const e = new Error('Abgebrochen'); e.name = 'AbortError'; throw e; }
    const r = await C.decryptVaultWithSecret(vault, pw);
    if (r) return parseImport(r.text);
  }
  throw new Error('Das Passwort für diese Sicherung ist falsch.');
}
function defaultAskPassword(attempt) {
  if (typeof window === 'undefined' || typeof window.prompt !== 'function') return Promise.resolve(null);
  return Promise.resolve(window.prompt((attempt > 1 ? 'Falsches Passwort. ' : '') + 'Diese Sicherung ist verschlüsselt. Bitte Passwort oder Wiederherstellungscode eingeben:'));
}
export function markBackupDone() {
  if (!state || isReadOnly()) return;
  const at = new Date().toISOString();
  state.settings.lastBackupAt = at;
  queueOp((x) => { x.settings.lastBackupAt = at; });
}

/* ---------- Funktionen des eigenständigen Programms, die hier nicht gebraucht werden ---------- */
export const fileSyncSupported = () => false;
export const folderPickerSupported = () => false;
export async function fileAccessState() { return 'granted'; }
export function dataLocation() { return { fileName: DATA_FILE_NAME, folderName: 'X: → ' + DATA_DIR }; }
export async function syncFromFile() { return poll(); }
export async function checkFileChanged() { return false; }
export async function resolveFileConflict() { /* gibt es hier nicht: Änderungen werden zusammengeführt */ }
export async function grantFilePermission() { return true; }
export function applyPendingFile() { return false; }
const notHere = () => { throw new Error('Im Kalender Apotheke liegen die Daten immer auf X: – ein eigener Ordner ist nicht nötig.'); };
export const chooseFile = notHere, openFile = notHere, disconnectFile = notHere, pickDataFolder = notHere, useDataFolder = notHere;
/** Nur die Merker dieses PCs löschen (die Datei auf X: bleibt!) */
export function wipe() {
  for (const k of Object.keys(localStorage)) if (k.startsWith(STORAGE_PREFIX)) localStorage.removeItem(k);
  dropDayKey();
}

/* =====================================================================================
   Passwortschutz (immer an – ohne Passwort wird nichts gespeichert)
   ===================================================================================== */
function checkNewPassword(pw, label = 'Das Passwort') {
  if (typeof pw !== 'string' || pw.length < MIN_PASSWORD_LENGTH) throw new Error(`${label} muss mindestens ${MIN_PASSWORD_LENGTH} Zeichen lang sein.`);
  if (C.looksLikeRecoveryCode(pw)) throw new Error(`${label} darf nicht wie ein Wiederherstellungscode aussehen.`);
}
async function adminDekRaw(secret) {
  if (!sec.vault) throw new Error('Es ist noch kein Passwort festgelegt.');
  const r = await C.unlockVault(sec.vault, secret, { roles: ['admin', 'recovery'] });
  if (!r) throw new C.WrongPasswordError('Das Admin-Passwort (oder der Wiederherstellungscode) ist falsch.');
  return r.dekRaw;
}
/** Schlüssel-Hüllen ändern: frisch lesen (Daten des anderen PCs bleiben), Hülle ersetzen, schreiben */
async function saveWraps(role, secret, dekRaw) {
  await flushPending();
  queue = queue.then(async () => {
    const f = await readFile(), pf = f && parseFile(f.text);
    if (f && !pf) throw new Error('Die Datei des Chefkalenders auf X: ist beschädigt – sie wird nicht überschrieben.');
    if (pf && pf.kind === 'enc') throw new Error('Die Datei ist noch im alten Format. Bitte einen Moment warten und noch einmal versuchen.');
    const lock = pf ? lockOf(pf.obj) : sec.vault, st = pf ? pf.obj.state : state;
    const nv = await C.replaceWrap(lock, role, secret, dekRaw);
    const saveId = newSaveId();
    await writeText(plainText(nv, st, saveId));
    const chk = await statFile();
    if (pf && (pf.obj.saveId || null) !== base.saveId) { state = migrate(structuredClone(st)); emit({ label: 'Neuer Stand', replace: true, silent: true }); }
    sec.vault = lockOf({ ...nv, saveId }); base = { saveId, mod: chk ? chk.mod : 0, size: chk ? chk.size : 0 };
  });
  await queue;
}
async function verifyLock(lock, secret) {
  const r = await C.unlockVault(lock, secret); if (!r) return false;
  C.wipeBytes(r.dekRaw); return true;
}

export const security = {
  MIN_PASSWORD_LENGTH,
  embedded: true,
  isEnabled() { return !!sec.vault; },
  isLocked() { return needsUnlock(); },
  role() { return sec.ok ? sec.role : null; },
  isReadOnly() { return isReadOnly(); },
  unlockedWith() { return sec.ok ? sec.via : null; },
  info() {
    const v = sec.vault;
    return { enabled: !!v, locked: needsUnlock(), role: sec.ok ? sec.role : null, unlockedWith: sec.ok ? sec.via : null,
      hasViewer: !!v?.wraps.some((w) => w.role === 'viewer'), hasRecovery: !!v?.wraps.some((w) => w.role === 'recovery'),
      iterations: v?.iterations || null, supported: C.isSupported(), embedded: true };
  },
  isSupported() { return C.isSupported(); },

  /** Entsperren → 'admin' | 'viewer' bei Erfolg, null bei falschem Passwort. Danach gilt es an diesem PC für heute. */
  async unlock(pw) {
    if (!sec.vault) return 'admin';
    if (sec.failures > 0) await sleep(Math.min(8000, 400 * 2 ** (sec.failures - 1)));
    try { const f = await readFile(); const pf = f && parseFile(f.text);
      if (pf) { if (pf.kind === 'plain') { sec.vault = lockOf(pf.obj); sec.legacy = null; fileState = pf.obj.state; } else { sec.vault = pf.vault; sec.legacy = pf.vault; }
        base = { saveId: (pf.obj || pf.vault).saveId || null, mod: f.mod, size: f.size }; } } catch { /* mit dem bekannten Stand weiter */ }
    const r = await C.unlockVault(sec.vault, pw);
    if (!r) { sec.failures++; return null; }
    let dek = null;
    try { if (sec.legacy) dek = await C.importDek(r.dekRaw, { readOnly: r.role === 'viewer' }); } finally { C.wipeBytes(r.dekRaw); }
    state = sec.legacy ? migrate(JSON.parse(await C.openVault(sec.legacy, dek))) : migrate(structuredClone(fileState));
    sec = { ...sec, ok: true, dek, role: r.role, via: r.via, failures: 0, day: today() };
    undoStack.length = 0; redoStack.length = 0; pending = [];
    await keepDayKey();
    if (sec.legacy) convertLater();   // alte verschlüsselte Datei → jetzt unverschlüsselt speichern
    refreshBackups();
    emit({ label: 'Entsperrt', unlocked: true, replace: true, silent: true });
    return r.role;
  },

  /** Sofort sperren: Ausstehendes noch speichern, dann Daten und Schlüssel verwerfen (auch der Schlüssel für heute). */
  async lock() {
    if (!sec.vault) return;
    try { if (pending.length) await flushPending(); } catch { /* Fehler wurde gemeldet */ }
    state = null; undoStack.length = 0; redoStack.length = 0; pending = [];
    sec.ok = false; sec.dek = null; sec.role = null; sec.via = null; sec.day = null;
    await dropDayKey();
    emit({ label: 'Gesperrt', locked: true, silent: true });
  },
  /** Am Tageswechsel sperren (das Passwort gilt je PC für einen Tag) */
  dayExpired() { return sec.ok && !!sec.day && sec.day !== today(); },

  /** Passwort festlegen (Ersteinrichtung) → ab jetzt wird auf X: gespeichert (unverschlüsselt, der Kalender braucht das Passwort). */
  async enable(adminPw, { viewerPw = null, iterations = C.DEFAULT_ITERATIONS } = {}) {
    if (!C.isSupported()) throw new Error('Dieser Browser kann kein Passwort prüfen (WebCrypto fehlt).');
    if (sec.vault) throw new Error('Es ist schon ein Passwort festgelegt.');
    if (!state) throw new Error('Es sind noch keine Daten vorhanden.');
    checkNewPassword(adminPw, 'Das Passwort');
    if (viewerPw) { checkNewPassword(viewerPw, 'Das Ansichts-Passwort'); if (viewerPw === adminPw) throw new Error('Ansichts-Passwort und Passwort müssen verschieden sein.'); }
    if (await readFile()) throw new Error('Auf einem anderen Chef-PC wurde der Chefkalender inzwischen eingerichtet. Bitte die Seite neu laden und mit dem dortigen Passwort entsperren.');
    iterations = Math.max(C.MIN_ITERATIONS, iterations);
    const { vault, dekRaw, recoveryCode } = await C.createVault('{}', { adminPw, viewerPw, iterations });   // nur für die Passwort-Hüllen
    C.wipeBytes(dekRaw);
    const saveId = newSaveId(), lock = lockOf({ ...vault, saveId });
    if (!(await verifyLock(lock, adminPw))) throw new Error('Prüfung des Passworts fehlgeschlagen – es wurde nichts gespeichert.');
    if (!(await verifyLock(lock, recoveryCode))) throw new Error('Prüfung des Wiederherstellungscodes fehlgeschlagen – es wurde nichts gespeichert.');
    await writeText(plainText(lock, state, saveId));
    const chk = await readFile();
    if (!chk || !chk.text.includes(saveId)) throw new Error('Die Datei konnte auf X: nicht gespeichert werden.');
    sec = { vault: lock, legacy: null, ok: true, dek: null, role: 'admin', via: 'password', failures: 0, day: today() };
    base = { saveId, mod: chk.mod, size: chk.size }; pending = [];
    lastSaveInfo = { at: new Date().toISOString(), ok: true, error: null };
    await keepDayKey();
    refreshBackups();
    emit({ label: 'Passwort festgelegt', security: true, silent: true });
    return { recoveryCode };
  },

  async changePassword(oldPw, newPw) {
    checkNewPassword(newPw, 'Das neue Passwort');
    const raw = await adminDekRaw(oldPw);
    try {
      const viewer = sec.vault.wraps.find((w) => w.role === 'viewer');
      if (viewer && (await C.unlockVault({ ...sec.vault, wraps: [viewer] }, newPw))) throw new Error('Das neue Passwort darf nicht gleich dem Ansichts-Passwort sein.');
      await saveWraps('admin', newPw, raw);
    } finally { C.wipeBytes(raw); }
    emit({ label: 'Passwort geändert', security: true, silent: true });
    return true;
  },
  async setViewerPassword(adminPw, viewerPw) {
    if (viewerPw) { checkNewPassword(viewerPw, 'Das Ansichts-Passwort'); if (viewerPw === adminPw) throw new Error('Ansichts-Passwort und Passwort müssen verschieden sein.'); }
    const raw = await adminDekRaw(adminPw);
    try {
      if (viewerPw) { const admin = sec.vault.wraps.find((w) => w.role === 'admin'); if (admin && (await C.unlockVault({ ...sec.vault, wraps: [admin] }, viewerPw))) throw new Error('Ansichts-Passwort und Passwort müssen verschieden sein.'); }
      await saveWraps('viewer', viewerPw || null, raw);
    } finally { C.wipeBytes(raw); }
    emit({ label: viewerPw ? 'Ansichts-Passwort gesetzt' : 'Ansichts-Passwort entfernt', security: true, silent: true });
    return true;
  },
  async newRecoveryCode(adminPw) {
    const raw = await adminDekRaw(adminPw);
    const code = C.generateRecoveryCode();
    try { await saveWraps('recovery', code, raw); } finally { C.wipeBytes(raw); }
    emit({ label: 'Neuer Wiederherstellungscode', security: true, silent: true });
    return code;
  },
  /** Ausschalten gibt es hier nicht: Die Datei liegt auf X:, das alle PCs lesen können. */
  async disable() { throw new Error('Der Chefkalender bleibt immer mit dem Passwort geschützt.'); },
  async verify(pw) {
    if (!sec.vault) return null;
    const r = await C.unlockVault(sec.vault, pw); if (!r) return null;
    C.wipeBytes(r.dekRaw); return r.role;
  },
  looksLikeRecoveryCode: C.looksLikeRecoveryCode,
};
