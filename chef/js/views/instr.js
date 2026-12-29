// ab 7.63: 📘 Arbeitsanweisungen Chef (Wunsch des Nutzers): Anleitungen zu den eigenen Abläufen – hochladen (Word, PDF, Bilder)
// oder direkt im Programm schreiben – in Ordnern wie im Windows-Explorer (neu, umbenennen, verschieben, löschen, ziehen).
// Termine können in ihrer Checkliste auf eine Anweisung verweisen (siehe ui/evextra.js); es ist ein Verweis, keine Kopie.
import { h, modal, confirmDialog, toast, field, input, select } from '../ui/dom.js';
import * as D from '../core/dates.js';
import * as IN from '../core/instr.js';

const fmtSize = (n) => (n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', ',') + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB');
const fmtAt = (s) => { const t = Date.parse(s || ''); return t ? D.fmt(new Date(t - new Date(t).getTimezoneOffset() * 60000).toISOString().slice(0, 10)) : '–'; };
const fold = (s) => String(s || '').toLowerCase().replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss');
const DRAG = 'application/x-chef-instr';

/** Name abfragen (Neuer Ordner / Umbenennen). Rückgabe: Text oder null */
async function askName(title, label, value, check) {
  const inp = input({ value: value || '', maxlength: '80', autofocus: true, class: 'ia-name-in' });
  const err = h('p.ia-err', { role: 'alert' });
  const v = await modal({
    title, body: h('div', field(label, inp), err),
    actions: [{ label: 'Abbrechen', kind: 'ghost', value: null }, { label: 'OK', kind: 'primary', onClick: () => {
      const t = inp.value.replace(/[\u0000-\u001f]/g, ' ').trim();
      const msg = !t ? 'Bitte einen Namen eingeben.' : check ? check(t) : '';
      if (msg) { err.textContent = msg; inp.focus(); return false; }
      return t;
    } }],
  });
  return typeof v === 'string' ? v : null;
}
const dupFolder = (state, parent, name, except) => IN.childFolders(state, parent).some((f) => f.id !== except && fold(f.name) === fold(name));

export async function newFolder(ctx, parent) {
  if (!IN.canEdit()) return;
  const name = await askName('📁 Neuer Ordner', 'Name des Ordners', 'Neuer Ordner', (t) => (dupFolder(ctx.store.get(), parent, t) ? 'Einen Ordner mit diesem Namen gibt es hier schon.' : ''));
  if (!name) return;
  const id = IN.newId('if');
  ctx.store.update((x) => { x.instr ||= { folders: [], docs: [] }; (x.instr.folders ||= []).push({ id, name, parent: parent || '', at: new Date().toISOString() }); }, `Ordner „${name}“ angelegt`);
  toast(`Ordner „${name}“ angelegt.`, { type: 'success' });
}
async function renameItem(ctx, kind, id) {
  const s = ctx.store.get(), it = kind === 'f' ? IN.folderById(s, id) : IN.docById(s, id);
  if (!it || !IN.canEdit()) return;
  const old = kind === 'f' ? it.name : it.title;
  const name = await askName('✏️ Umbenennen', kind === 'f' ? 'Neuer Name des Ordners' : 'Neue Überschrift der Anweisung', old,
    (t) => (kind === 'f' && dupFolder(s, it.parent, t, id) ? 'Einen Ordner mit diesem Namen gibt es hier schon.' : ''));
  if (!name || name === old) return;
  ctx.store.update((x) => { const arr = kind === 'f' ? x.instr.folders : x.instr.docs, y = arr.find((z) => z.id === id); if (!y) return; if (kind === 'f') y.name = name.slice(0, 80); else { y.title = name.slice(0, 120); y.updatedAt = new Date().toISOString(); } }, `„${old}“ umbenannt in „${name}“`);
  toast('Umbenannt.', { type: 'success', action: { label: 'Rückgängig', run: () => ctx.store.undo() } });
}
/** Verschieben: per Ziehen (target gegeben) oder über das Auswahl-Fenster */
async function moveItem(ctx, kind, id, target) {
  const s = ctx.store.get(), it = kind === 'f' ? IN.folderById(s, id) : IN.docById(s, id);
  if (!it || !IN.canEdit()) return;
  const bad = kind === 'f' ? IN.subtree(s, id) : new Set();
  if (target === undefined) {
    const opts = [{ value: '', label: '📘 Arbeitsanweisungen (oberste Ebene)' }];
    const walk = (parent, depth) => { for (const f of IN.childFolders(s, parent)) { if (bad.has(f.id)) continue; opts.push({ value: f.id, label: '\u00a0\u00a0'.repeat(depth + 1) + '📁 ' + f.name }); walk(f.id, depth + 1); } };
    walk('', 0);
    const sel = select(opts, kind === 'f' ? it.parent || '' : it.folder || '', { class: 'ia-move-sel' });
    const v = await modal({ title: '📂 Verschieben', body: h('div', h('p', 'Wohin soll „', h('b', kind === 'f' ? it.name : it.title), '“?'), field('Ziel-Ordner', sel)),
      actions: [{ label: 'Abbrechen', kind: 'ghost', value: null }, { label: 'Hierhin verschieben', kind: 'primary', onClick: () => sel.value || '__root' }] });
    if (!v) return;
    target = v === '__root' ? '' : v;
  }
  if (bad.has(target)) { toast('Ein Ordner kann nicht in sich selbst verschoben werden.', { type: 'error' }); return; }
  if ((kind === 'f' ? it.parent || '' : it.folder || '') === target) return;
  if (kind === 'f' && dupFolder(s, target, it.name, id)) { toast('Im Ziel-Ordner gibt es schon einen Ordner mit diesem Namen.', { type: 'error' }); return; }
  const tName = target ? IN.folderById(s, target)?.name : 'Arbeitsanweisungen';
  ctx.store.update((x) => { const arr = kind === 'f' ? x.instr.folders : x.instr.docs, y = arr.find((z) => z.id === id); if (!y) return; if (kind === 'f') y.parent = target; else y.folder = target; },
    `„${kind === 'f' ? it.name : it.title}“ verschoben nach „${tName}“`);
  toast(`Verschoben nach „${tName}“.`, { type: 'success', action: { label: 'Rückgängig', run: () => ctx.store.undo() } });
}
async function deleteItem(ctx, kind, id) {
  const s = ctx.store.get(), it = kind === 'f' ? IN.folderById(s, id) : IN.docById(s, id);
  if (!it || !IN.canEdit()) return;
  const ids = kind === 'f' ? IN.subtree(s, id) : new Set();
  const docs = kind === 'f' ? IN.I(s).docs.filter((d) => ids.has(d.folder)).map((d) => d.id) : [id];
  const used = new Set(); for (const d of docs) for (const e of IN.usedBy(s, d)) used.add(e.title || 'Termin');
  const c = kind === 'f' ? IN.countIn(s, id) : null;
  const msg = kind === 'f'
    ? `Ordner „${it.name}“${c.docs || c.folders ? ` mit ${c.docs} Anweisung${c.docs === 1 ? '' : 'en'}${c.folders ? ` und ${c.folders} Unterordner${c.folders === 1 ? '' : 'n'}` : ''}` : ''} wirklich löschen?`
    : `Arbeitsanweisung „${it.title}“ wirklich löschen?`;
  const ok = await confirmDialog(h('span', msg, used.size ? h('span', h('br'), h('br'), '🔗 Verknüpft mit: ', h('b', [...used].join(', ')), ' – dort steht der Stichpunkt dann ohne Anweisung.') : null,
    h('br'), h('br'), h('small', '„Rückgängig“ ist noch 14 Tage lang möglich.')), { title: '🗑 Löschen', ok: 'Löschen', danger: true });
  if (!ok) return;
  const dset = new Set(docs);
  ctx.store.update((x) => {
    x.instr.folders = (x.instr.folders || []).filter((f) => !ids.has(f.id));
    x.instr.docs = (x.instr.docs || []).filter((d) => !dset.has(d.id));
    for (const e of x.events || []) for (const ci of Array.isArray(e.checklist) ? e.checklist : []) if (ci && dset.has(ci.instr)) ci.instr = '';
  }, kind === 'f' ? `Ordner „${it.name}“ gelöscht` : `Arbeitsanweisung „${it.title}“ gelöscht`);
  toast('Gelöscht.', { action: { label: 'Rückgängig', run: () => ctx.store.undo() } });
  if (kind === 'f' && ids.has(ctx.params.f)) ctx.nav('anweisungen', it.parent ? { f: it.parent } : {});
}

function dropTarget(el, ctx, target) {
  el.addEventListener('dragover', (e) => { if (!IN.canEdit()) return; const t = e.dataTransfer.types; if (t.includes(DRAG) || t.includes('Files')) { e.preventDefault(); el.classList.add('ia-over'); } });
  el.addEventListener('dragleave', () => el.classList.remove('ia-over'));
  el.addEventListener('drop', (e) => {
    el.classList.remove('ia-over'); if (!IN.canEdit()) return;
    const v = e.dataTransfer.getData(DRAG);
    if (v) { e.preventDefault(); e.stopPropagation(); moveItem(ctx, v[0], v.slice(2), target); return; }
    if (e.dataTransfer.files && e.dataTransfer.files.length) { e.preventDefault(); e.stopPropagation(); doUpload(ctx, target, e.dataTransfer.files); }
  });
}
async function doUpload(ctx, folder, files) {
  const ids = await IN.upload(folder, files);
  if (ids.length) toast(ids.length === 1 ? 'Datei übernommen.' : `${ids.length} Dateien übernommen.`, { type: 'success' });
}

function treeHtml(ctx, s, cur) {
  const chain = new Set(IN.folderChain(s, cur).map((f) => f.id));
  const item = (f, depth) => {
    const kids = IN.childFolders(s, f.id), open = chain.has(f.id) || depth < 1;
    const b = h('button.ia-tnode' + (f.id === cur ? '.is-cur' : ''), { type: 'button', dataset: { f: f.id }, style: { paddingLeft: 8 + depth * 14 + 'px' }, title: f.name, onclick: () => ctx.nav('anweisungen', { f: f.id }) },
      h('span.ia-ticon', kids.length ? (open ? '📂' : '📁') : '📁'), h('span.ia-tname', f.name));
    dropTarget(b, ctx, f.id);
    return h('li', b, kids.length && open ? h('ul', kids.map((k) => item(k, depth + 1))) : null);
  };
  const root = h('button.ia-tnode.ia-troot' + (!cur ? '.is-cur' : ''), { type: 'button', dataset: { f: '' }, onclick: () => ctx.nav('anweisungen', {}) }, h('span.ia-ticon', '📘'), h('span.ia-tname', 'Alle Arbeitsanweisungen'));
  dropTarget(root, ctx, '');
  return h('nav.ia-tree', { 'aria-label': 'Ordner' }, h('ul', h('li', root, h('ul', IN.childFolders(s, '').map((f) => item(f, 1))))));
}

function rowActions(ctx, kind, it) {
  if (!IN.canEdit()) return null;
  const b = (cls, label, title, fn) => h('button.icon-btn.' + cls, { type: 'button', title, 'aria-label': title, onclick: (e) => { e.stopPropagation(); fn(); } }, label);
  return h('span.ia-acts',
    kind === 'd' && it.made === 'editor' ? b('ia-edit', '✍️', 'Inhalt bearbeiten', () => IN.editDoc(it.id)) : null,
    kind === 'd' && it.made !== 'editor' ? b('ia-repl', '⬆️', 'Neue Fassung hochladen (ersetzt die Datei, alle Verweise bleiben)', () => IN.replaceFile(it.id).then((ok) => ok && toast('Neue Fassung übernommen.', { type: 'success' }))) : null,
    b('ia-ren', '✏️', 'Umbenennen (F2)', () => renameItem(ctx, kind, it.id)),
    b('ia-mv', '📂', 'Verschieben', () => moveItem(ctx, kind, it.id)),
    b('ia-del', '🗑', 'Löschen (Entf)', () => deleteItem(ctx, kind, it.id)));
}
function folderRow(ctx, s, f) {
  const c = IN.countIn(s, f.id);
  const r = h('div.ia-row.ia-folder', { tabindex: '0', role: 'button', dataset: { f: f.id }, draggable: IN.canEdit() ? 'true' : 'false', title: 'Ordner öffnen',
    onclick: () => ctx.nav('anweisungen', { f: f.id }),
    onkeydown: (e) => { if (e.key === 'Enter') ctx.nav('anweisungen', { f: f.id }); else if (e.key === 'F2') { e.preventDefault(); renameItem(ctx, 'f', f.id); } else if (e.key === 'Delete') deleteItem(ctx, 'f', f.id); } },
  h('span.ia-icon', '📁'), h('span.ia-title', f.name), h('span.ia-meta', c.docs || c.folders ? [c.docs ? `${c.docs} Anweisung${c.docs === 1 ? '' : 'en'}` : '', c.folders ? `${c.folders} Ordner` : ''].filter(Boolean).join(' · ') : 'leer'),
  rowActions(ctx, 'f', f));
  r.addEventListener('dragstart', (e) => { e.dataTransfer.setData(DRAG, 'f:' + f.id); e.dataTransfer.effectAllowed = 'move'; });
  dropTarget(r, ctx, f.id);
  return r;
}
function docRow(ctx, s, d, showPath) {
  const t = IN.TYPE[d.ext] || { icon: '📄', label: d.ext };
  const used = IN.usedBy(s, d.id);
  const r = h('div.ia-row.ia-doc', { tabindex: '0', role: 'button', dataset: { d: d.id }, draggable: IN.canEdit() ? 'true' : 'false', title: 'Anweisung öffnen',
    onclick: () => IN.openDoc(d.id),
    onkeydown: (e) => { if (e.key === 'Enter') IN.openDoc(d.id); else if (e.key === 'F2') { e.preventDefault(); renameItem(ctx, 'd', d.id); } else if (e.key === 'Delete') deleteItem(ctx, 'd', d.id); } },
  h('span.ia-icon', t.icon), h('span.ia-title', d.title, showPath ? h('small.ia-in', ' · ', IN.pathText(s, d.folder)) : null),
  h('span.ia-meta', t.label + (d.made === 'editor' ? ' · im Programm geschrieben' : ''), ' · ', fmtAt(d.updatedAt || d.createdAt), d.size ? ' · ' + fmtSize(d.size) : '',
    used.length ? h('span.ia-used', { title: 'Verknüpft mit: ' + used.map((e) => e.title || 'Termin').join(', ') }, ' · 🔗 ' + used.length + ' Termin' + (used.length === 1 ? '' : 'e')) : null),
  rowActions(ctx, 'd', d));
  r.addEventListener('dragstart', (e) => { e.dataTransfer.setData(DRAG, 'd:' + d.id); e.dataTransfer.effectAllowed = 'move'; });
  return r;
}

export default {
  id: 'anweisungen',
  title: 'Arbeitsanweisungen Chef',
  icon: '📘',
  render(root, ctx) {
    const s = ctx.state, H = IN.host();
    const cur = IN.folderById(s, ctx.params.f) ? ctx.params.f : '';
    const q = String(ctx.params.q || '').trim();
    IN.cleanFiles();
    const can = IN.canEdit() && H && typeof H.instrWrite === 'function';
    const qIn = h('input.input.ia-q', { type: 'search', placeholder: '🔎 Anweisung suchen …', value: q, 'aria-label': 'Arbeitsanweisungen durchsuchen' });
    let tq = 0;
    qIn.addEventListener('input', () => { clearTimeout(tq); tq = setTimeout(() => { ctx.setParams({ q: qIn.value.trim() }); setTimeout(() => { const n = root.querySelector('.ia-q'); if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); } }, 0); }, 250); });

    const chain = IN.folderChain(s, cur);
    const crumb = h('div.ia-crumb', { 'aria-label': 'Ordner-Weg' },
      [{ id: '', name: '📘 Arbeitsanweisungen' }, ...chain].map((f, i, a) => {
        const b = h('button.ia-cb' + (i === a.length - 1 ? '.is-cur' : ''), { type: 'button', dataset: { f: f.id }, onclick: () => ctx.nav('anweisungen', f.id ? { f: f.id } : {}) }, f.name);
        dropTarget(b, ctx, f.id);
        return [i ? h('span.ia-sep', '›') : null, b];
      }));

    let list;
    if (q) {
      const w = fold(q).split(/\s+/).filter(Boolean);
      const hit = (t) => w.every((x) => fold(t).includes(x));
      const fs = IN.I(s).folders.filter((f) => hit(f.name)), ds = IN.I(s).docs.filter((d) => hit(d.title + ' ' + (d.name || '') + ' ' + IN.pathText(s, d.folder)));
      list = h('div.ia-list', fs.length || ds.length ? [...fs.map((f) => folderRow(ctx, s, f)), ...ds.map((d) => docRow(ctx, s, d, true))] : h('p.muted.ia-empty', `Nichts gefunden für „${q}“.`));
    } else {
      const fs = IN.childFolders(s, cur), ds = IN.docsIn(s, cur);
      list = h('div.ia-list', fs.length || ds.length ? [...fs.map((f) => folderRow(ctx, s, f)), ...ds.map((d) => docRow(ctx, s, d, false))]
        : h('div.ia-empty', h('p', '📂 Dieser Ordner ist leer.'), can ? h('p.muted', 'Legen Sie oben einen Ordner an, laden Sie Dateien hoch (auch einfach aus dem Windows-Explorer hierher ziehen) oder schreiben Sie eine neue Anweisung.') : null));
    }
    const main = h('section.ia-main', crumb, list);
    dropTarget(main, ctx, cur);

    root.append(...[
      h('div.page-head', h('h1', '📘 Arbeitsanweisungen Chef'),
        h('p.muted', 'Ihre Anleitungen zu wiederkehrenden Abläufen – z. B. „Ende des Monats: Gehälter an den Steuerberater“. In Terminen können Sie in der Checkliste auf eine Anweisung verweisen; ein Klick dort öffnet sie.')),
      !H ? h('div.notice', 'Die Arbeitsanweisungen gibt es nur im Kalender Apotheke (Reiter 👔 Chefkalender).') : null,
      h('div.ia-bar',
        can ? h('button.btn.ia-newf', { type: 'button', onclick: () => newFolder(ctx, cur) }, '📁 Neuer Ordner') : null,
        can ? h('button.btn.ia-up', { type: 'button', onclick: () => doUpload(ctx, cur, null) }, '⬆️ Hochladen') : null,
        can ? h('button.btn.btn-primary.ia-write', { type: 'button', onclick: () => IN.writeNew(cur).then((id) => id && toast('Arbeitsanweisung gespeichert.', { type: 'success' })) }, '✍️ Neue Anweisung schreiben') : null,
        h('span.grow'), qIn),
      h('div.ia-layout', treeHtml(ctx, s, cur), main),
      h('p.muted.ia-hint', 'Tipps: Ordner und Anweisungen lassen sich mit der Maus auf einen anderen Ordner ziehen (links, im Weg oben oder in der Liste). Dateien aus dem Windows-Explorer einfach hierher ziehen. Tastatur: Enter = öffnen, F2 = umbenennen, Entf = löschen. Möglich sind Word (.docx, .doc), PDF und Bilder.')].filter(Boolean));   // null nicht als Text „null“ einfügen
  },
};
