// Sperrbildschirm: erscheint, wenn der Passwortschutz eingeschaltet ist und der Kalender gesperrt ist.
// Wege: Passwort (Admin = voller Zugriff, Ansichts-Passwort = nur lesen) oder Wiederherstellungscode
// (danach direkt ein neues Admin-Passwort festlegen).
import { h, clear } from '../ui/dom.js';

export default {
  id: 'sperre',
  title: 'Gesperrt',
  icon: '🔒',
  render(root, { store, done }) {
    const sec = store.security;
    const ui = { mode: 'password', busy: false, error: '', failures: 0 };

    const wrap = h('div.lock', { role: 'main' });
    clear(root).append(wrap);

    function pwField(attrs) {
      const inp = h('input.input.lock-input', { type: 'password', autocomplete: 'current-password', spellcheck: false, ...attrs });
      const eye = h('button.lock-eye', {
        type: 'button', title: 'Passwort anzeigen', 'aria-label': 'Passwort anzeigen', 'aria-pressed': 'false',
        onclick: () => {
          const show = inp.type === 'password';
          inp.type = show ? 'text' : 'password';
          eye.setAttribute('aria-pressed', String(show));
          eye.title = show ? 'Passwort verbergen' : 'Passwort anzeigen';
          eye.setAttribute('aria-label', eye.title);
          eye.textContent = show ? '🙈' : '👁';
          inp.focus();
        },
      }, '👁');
      return { inp, el: h('div.lock-pw', inp, eye) };
    }

    function paint() {
      clear(wrap);
      const card = h('div.lock-card');
      wrap.append(card);
      const hostApi = store.hostApi && store.hostApi();
      if (hostApi && hostApi.back) wrap.prepend(h('button.btn.lock-back', { type: 'button', onclick: () => hostApi.back() }, '← Personalkalender'));
      card.append(
        h('img.lock-logo', { src: 'icons/icon.svg', alt: '', width: 72, height: 72 }),
        h('h1.lock-title', ui.mode === 'newpw' ? 'Neues Passwort festlegen' : 'Chefkalender ist gesperrt'));

      if (ui.mode === 'password' || ui.mode === 'recovery') {
        const isCode = ui.mode === 'recovery';
        card.append(h('p.lock-sub', isCode
          ? 'Bitte geben Sie Ihren Wiederherstellungscode ein (20 Zeichen, z. B. ABCDE-FGH34-…). Danach legen Sie ein neues Passwort fest.'
          : 'Bitte geben Sie Ihr Passwort ein. An diesem PC wird es nur einmal nach dem Start gefragt – bis Sie auf 🔒 klicken oder Edge schließen.'));
        const f = isCode
          ? { inp: h('input.input.lock-input.lock-code', { type: 'text', autocomplete: 'off', spellcheck: false, placeholder: 'XXXXX-XXXXX-XXXXX-XXXXX', maxlength: 40 }) }
          : pwField({ placeholder: 'Passwort' });
        if (isCode) f.el = f.inp;
        const btn = h('button.btn.btn-gold.lock-btn', { type: 'submit', disabled: ui.busy }, ui.busy ? 'Wird geprüft …' : 'Entsperren');
        const form = h('form.lock-form', {
          onsubmit: async (e) => {
            e.preventDefault();
            if (ui.busy) return;
            const value = f.inp.value;
            if (!value) { ui.error = isCode ? 'Bitte den Code eingeben.' : 'Bitte das Passwort eingeben.'; paint(); return; }
            ui.busy = true; ui.error = ''; paint();
            let role = null;
            try {
              role = await sec.unlock(value);
            } catch (err) {
              ui.busy = false; ui.error = 'Entsperren nicht möglich: ' + (err.message || err); paint(); return;
            }
            ui.busy = false;
            if (!role) {
              ui.failures++;
              ui.error = isCode ? 'Dieser Wiederherstellungscode passt nicht.' : 'Das Passwort ist falsch.';
              if (ui.failures >= 3) ui.error += ' Nach mehreren Fehlversuchen dauert die Prüfung etwas länger.';
              paint();
              return;
            }
            if (sec.unlockedWith() === 'recovery') { ui.mode = 'newpw'; ui.code = value; ui.error = ''; paint(); return; }
            done({ role });
          },
        },
        h('label.lock-label', { for: 'lock-secret' }, isCode ? 'Wiederherstellungscode' : 'Passwort'),
        f.el,
        ui.error ? h('p.lock-error', { role: 'alert' }, ui.error) : null,
        btn);
        f.inp.id = 'lock-secret';
        if (ui.busy) f.inp.disabled = true;
        card.append(form,
          h('div.lock-links', isCode
            ? h('button.link-btn.lock-link', { type: 'button', onclick: () => { ui.mode = 'password'; ui.error = ''; paint(); } }, '← Zurück zur Passwort-Eingabe')
            : h('button.link-btn.lock-link', { type: 'button', onclick: () => { ui.mode = 'recovery'; ui.error = ''; paint(); } }, 'Passwort vergessen? → Wiederherstellungscode eingeben')),
          sec.info().hasViewer ? h('p.lock-hint', 'Mit dem Ansichts-Passwort können Sie alles ansehen, aber nichts ändern (Nur-Lesen-Modus).') : null);
        setTimeout(() => f.inp.focus(), 30);
        return;
      }

      // Nach Wiederherstellungscode: neues Admin-Passwort
      const p1 = pwField({ placeholder: 'Neues Passwort', autocomplete: 'new-password' });
      const p2 = pwField({ placeholder: 'Neues Passwort wiederholen', autocomplete: 'new-password' });
      card.append(
        h('p.lock-sub', `Der Wiederherstellungscode hat funktioniert. Legen Sie jetzt ein neues Passwort fest (mindestens ${sec.MIN_PASSWORD_LENGTH} Zeichen). Der Code bleibt gültig – bewahren Sie ihn weiter sicher auf.`),
        h('form.lock-form', {
          onsubmit: async (e) => {
            e.preventDefault();
            if (ui.busy) return;
            if (p1.inp.value !== p2.inp.value) { ui.error = 'Die beiden Passwörter stimmen nicht überein.'; paint(); return; }
            ui.busy = true; ui.error = ''; paint();
            try {
              await sec.changePassword(ui.code, p1.inp.value);
              ui.code = null;
              done({ role: 'admin', passwordChanged: true });
            } catch (err) {
              ui.busy = false; ui.error = err.message || String(err); paint();
            }
          },
        },
        h('label.lock-label', 'Neues Passwort'), p1.el,
        h('label.lock-label', 'Wiederholen'), p2.el,
        ui.error ? h('p.lock-error', { role: 'alert' }, ui.error) : null,
        h('button.btn.btn-gold.lock-btn', { type: 'submit', disabled: ui.busy }, ui.busy ? 'Wird gespeichert …' : 'Passwort speichern'),
        h('button.link-btn.lock-link', { type: 'button', onclick: () => { ui.code = null; done({ role: 'admin' }); } }, 'Später – erst einmal weiter zum Kalender')));
      setTimeout(() => p1.inp.focus(), 30);
    }

    paint();
  },
};
