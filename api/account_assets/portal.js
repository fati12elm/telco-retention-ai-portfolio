'use strict';

const panel = document.getElementById('account-panel');
const page = document.querySelector('[data-page]')?.dataset.page;
const feedback = document.getElementById('feedback');
const loginLink = '<a href="/compte/connexion">Se connecter</a>';
const profileLink = '<a href="/espace/">Retour au tableau de bord</a>';
const roles = {standard:'Standard', mlops:'Ingénieur MLOps', observer:'Observateur', admin:'Administrateur'};
let pendingEmail = '';
try { pendingEmail = sessionStorage.getItem('telco_pending_email') || ''; } catch {}
function remember(email) {
    pendingEmail = email;
    try { sessionStorage.setItem('telco_pending_email', email); } catch {}
}
function message(text, error = false) {
    feedback.textContent = text;
    feedback.classList.toggle('error', error);
}
async function api(path, method = 'GET', data) {
    const response = await fetch(path, {
        method, credentials:'same-origin', cache:'no-store',
        headers:{'Content-Type':'application/json', 'X-Telco-Request':'1'},
        ...(data === undefined ? {} : {body:JSON.stringify(data)}),
    });
    if (response.status === 204) return null;
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
        const detail = payload?.detail;
        if (response.status === 422 && Array.isArray(detail)) {
            const fields = {email:'Adresse e-mail', password:'Mot de passe', confirmation:'Confirmation',
                first_name:'Prénom', last_name:'Nom', code:'Code', accepted_terms:'Acceptation des conditions'};
            const name = fields[detail[0]?.loc?.at(-1)];
            throw new Error(name ? name + ' : vérifiez la valeur saisie.' : 'Vérifiez les champs et la confirmation.');
        }
        throw new Error(typeof detail === 'string' ? detail : 'Service momentanément indisponible.');
    }
    return payload;
}
const emailField = '<label>Adresse e-mail<input name="email" type="email" autocomplete="email" required maxlength="254"></label>';
const codeField = '<label>Code à six chiffres<input name="code" type="text" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" minlength="6" maxlength="6" required></label>';
const currentField = '<label>Mot de passe actuel<input name="current" type="password" autocomplete="current-password" required maxlength="128"></label>';
const profileFields = '<label>Prénom<input name="first_name" autocomplete="given-name" required maxlength="80"></label><label>Nom<input name="last_name" autocomplete="family-name" required maxlength="80"></label><label>Entreprise (facultative)<input name="company" autocomplete="organization" maxlength="100"></label>';
const passwords = '<label>Nouveau mot de passe<input name="password" type="password" autocomplete="new-password" minlength="12" maxlength="128" required></label><small data-strength aria-live="polite">12 caractères minimum. Privilégiez une phrase longue.</small><label>Confirmer le mot de passe<input name="confirmation" type="password" autocomplete="new-password" minlength="12" maxlength="128" required></label>';

function buildForm(fields, label, submit, parent = panel) {
    const form = document.createElement('form');
    form.innerHTML = fields + '<button type="submit"></button>';
    const button = form.querySelector('button');
    button.textContent = label;
    parent.append(form);
    const email = form.elements.namedItem('email');
    if (email) email.value = pendingEmail;
    if (form.querySelector('[data-strength]')) {
        form.elements.password.addEventListener('input', () => {
            const value = form.elements.password.value;
            form.querySelector('[data-strength]').textContent = value.length < 12 ? '12 caractères minimum.'
                : new Set(value).size < 5 ? 'Phrase trop répétitive.' : value.length < 17 ? 'Longueur minimale atteinte.' : 'Phrase longue.';
        });
    }
    form.addEventListener('submit', async event => {
        event.preventDefault();
        const data = Object.fromEntries(new FormData(form));
        if (data.confirmation !== undefined && data.password !== data.confirmation) {
            message('Les mots de passe doivent être identiques.', true);
            return;
        }
        button.disabled = true;
        button.textContent = 'Veuillez patienter…';
        message('');
        try { await submit(data); }
        catch (error) { message(error.message || 'Connexion indisponible.', true); }
        finally { button.textContent = label; button.disabled = false; }
    });
    return form;
}
function links(html) {
    const row = document.createElement('p');
    row.className = 'context-links';
    row.innerHTML = html;
    panel.append(row);
}
function textNode(tag, text, parent = panel) {
    const element = document.createElement(tag);
    element.textContent = text;
    parent.append(element);
    return element;
}
function action(label, fn, parent = panel) {
    const button = textNode('button', label, parent);
    button.type = 'button';
    button.addEventListener('click', async () => {
        button.disabled = true;
        try { await fn(); }
        catch (error) { message(error.message, true); }
        finally { button.disabled = false; }
    });
    return button;
}
function countdown(button, expiresAt) {
    const tick = () => {
        const seconds = Math.max(0, Math.ceil((expiresAt - Date.now()) / 1000));
        button.disabled = seconds > 0;
        button.textContent = seconds ? 'Renvoyer dans ' + seconds + ' s' : 'Renvoyer le code';
        if (seconds) setTimeout(tick, 500);
    };
    tick();
}
function otpTimerKey(kind) { return 'telco_otp_cooldown_' + kind; }
function storeCooldown(kind) {
    const expires = Date.now() + 60000;
    try { sessionStorage.setItem(otpTimerKey(kind), String(expires)); } catch {}
    return expires;
}
function showLogin() {
    const form = buildForm(emailField + '<label>Mot de passe<input name="password" type="password" autocomplete="current-password" required maxlength="128"></label><label><input type="checkbox" name="show">Afficher le mot de passe</label><label><input type="checkbox" name="remember">Se souvenir de moi pendant 7 jours</label>', 'Se connecter', async data => {
        remember(data.email);
        await api('/auth/login', 'POST', {email:data.email, password:data.password, remember:!!data.remember});
        remember('');
        location.assign('/espace/');
    });
    form.elements.show.addEventListener('change', () => {
        form.elements.password.type = form.elements.show.checked ? 'text' : 'password';
    });
    links('<a href="/compte/mot-de-passe-oublie">Mot de passe oublié</a><a href="/compte/verification">Vérifier mon adresse</a><a href="/compte/inscription">Créer un compte</a>');
}
function showVerification(reset) {
    const kind = reset ? 'reset' : 'verify';
    const form = buildForm(emailField + codeField + (reset ? passwords : ''), reset ? 'Réinitialiser' : 'Vérifier', async data => {
        const result = await api(reset ? '/auth/reset-password' : '/auth/verify-email', 'POST', data);
        location.assign(result?.next === '/espace/' ? '/espace/' : '/compte/connexion');
    });
    const resend = action('Renvoyer le code', async () => {
        const email = form.elements.email;
        if (!email.reportValidity()) return;
        const result = await api(reset ? '/auth/forgot-password' : '/auth/resend-code', 'POST', {email:email.value});
        message(result.message);
        setTimeout(() => countdown(resend, storeCooldown(kind)), 0);
    });
    try { countdown(resend, Number(sessionStorage.getItem(otpTimerKey(kind))) || 0); } catch {}
    links(loginLink);
}
async function showProfile() {
    const user = await api('/auth/me');
    textNode('h2', (user.first_name[0] || '') + (user.last_name[0] || ''));
    textNode('p', user.email + ' · ' + roles[user.role] + ' · Adresse vérifiée');
    textNode('p', 'Compte créé le ' + new Date(user.created_at).toLocaleDateString('fr-FR'));
    const form = buildForm(profileFields, 'Enregistrer le profil', async data => {
        const result = await api('/auth/profile', 'PATCH', data);
        message(result.message);
    });
    for (const key of ['first_name','last_name','company']) form.elements[key].value = user[key];
    textNode('h2', 'Méthodes de connexion');
    textNode('p', user.has_password ? 'Connexion par e-mail et mot de passe' : 'Mot de passe local non défini');
    const googleLinked = user.identity_providers?.includes('google');
    textNode('p', googleLinked ? 'Compte Google associé' : 'Compte Google non associé');
    if (!googleLinked && user.google_available) {
        links('<a href="/auth/oidc/google/start">Associer mon compte Google</a>');
    } else if (googleLinked && user.has_password) {
        const unlink = textNode('details', '');
        textNode('summary', 'Dissocier mon compte Google', unlink);
        buildForm(currentField, 'Confirmer la dissociation', async data => {
            await api('/auth/oidc/google/unlink', 'POST', data);
            location.reload();
        }, unlink);
    } else if (googleLinked) {
        textNode('p', 'Définissez un mot de passe local avant de dissocier Google.');
    }
    textNode('h2', 'Mot de passe');
    if (user.has_password === false) {
        links('<a href="/compte/mot-de-passe-oublie">Définir un mot de passe par e-mail</a>');
    } else buildForm(currentField + passwords, 'Modifier et révoquer les sessions', async data => {
        await api('/auth/change-password', 'POST', data);
        location.assign('/compte/connexion');
    });
    textNode('h2', 'Sessions');
    for (const session of await api('/auth/sessions')) {
        const row = textNode('p', (session.current ? 'Session actuelle' : 'Autre session') + ' · ' + new Date(session.created_at).toLocaleString('fr-FR') + ' ');
        if (!session.current) action('Révoquer', async () => {
            await api('/auth/sessions/' + encodeURIComponent(session.id), 'DELETE');
            row.remove();
        }, row);
    }
    const erase = textNode('details', '');
    textNode('summary', 'Supprimer mon compte', erase);
    if (user.has_password === false) textNode('p', 'Définissez un mot de passe pour confirmer la suppression.', erase);
    else buildForm(currentField, 'Confirmer la suppression', async data => {
        if (!window.confirm('Supprimer définitivement votre compte ?')) return;
        await api('/auth/account', 'DELETE', data);
        location.assign('/');
    }, erase);
    links(profileLink + (user.role === 'admin' ? '<a href="/compte/administration">Administration</a>' : ''));
    action('Déconnexion', async () => { await api('/auth/logout','POST'); location.assign('/'); });
}
function selectedOptions(select, entries, current) {
    Object.entries(entries).forEach(([value, label]) => {
        const option = textNode('option', label, select);
        option.value = value;
        option.selected = value === current;
    });
}
async function showAdmin() {
    const summary = await api('/admin/overview');
    const counts = {total:'Comptes', verified:'Vérifiés', pending:'À vérifier', active:'Actifs', suspended:'Suspendus'};
    textNode('p', Object.entries(counts).map(([key,label]) => label + ' · ' + (summary.counts[key] || 0)).join(' | '));
    textNode('p', Object.entries(roles).map(([key,label]) => label + ' · ' + (summary.roles[key] || 0)).join(' | '));
    const filters = buildForm('<label>Rechercher par e-mail<input name="search" maxlength="100"></label><label>Rôle<select name="role"></select></label><label>Statut<select name="state"></select></label>', 'Filtrer', () => render(1));
    selectedOptions(filters.elements.role, {'':'Tous', ...roles}, '');
    selectedOptions(filters.elements.state, {'':'Tous', active:'Actif', pending:'À vérifier', suspended:'Suspendu'}, '');
    const list = textNode('div', '');
    list.className = 'table-scroll';
    async function render(index) {
        const params = new URLSearchParams(new FormData(filters));
        params.set('page', index);
        const result = await api('/admin/users?' + params);
        list.replaceChildren();
        const table = textNode('table', '', list);
        const headings = textNode('tr', '', table);
        for (const title of ['Compte','Rôle','Suspendu','Actions']) textNode('th',title,headings);
        for (const user of result.items) {
            const row = textNode('tr','',table);
            textNode('td', user.email + ' · ' + new Date(user.created_at).toLocaleDateString('fr-FR'), row);
            const select = textNode('select','',textNode('td','',row));
            select.setAttribute('aria-label','Rôle pour ' + user.email);
            selectedOptions(select, roles, user.role);
            const check = textNode('input','',textNode('td','',row));
            check.type = 'checkbox';
            check.checked = user.suspended;
            check.setAttribute('aria-label','Suspendre ' + user.email);
            const controls = textNode('td','',row);
            const url = '/admin/users/' + encodeURIComponent(user.id);
            action('Appliquer', async () => {
                if (!window.confirm('Confirmer les nouveaux accès de ce compte ?')) return;
                await api(url,'PATCH',{role:select.value,suspended:check.checked,confirmed:true});
                message('Accès mis à jour et sessions révoquées.');
                await render(index);
            }, controls);
            action('Révoquer les sessions', async () => {
                if (window.confirm('Révoquer toutes les sessions de ce compte ?')) {
                    await api(url + '/sessions','DELETE');
                    message('Sessions révoquées.');
                }
            }, controls);
        }
        textNode('p', 'Page ' + index + ' · ' + result.total + ' comptes',list);
        if (index > 1) action('Précédente', () => render(index - 1), list);
        if (index * 20 < result.total) action('Suivante', () => render(index + 1), list);
    }
    await render(1);
    textNode('h2','Événements de sécurité');
    const eventList = textNode('ul','');
    for (const event of summary.events)
        textNode('li',new Date(event.created_at).toLocaleString('fr-FR') + ' · ' + event.event + (event.subject ? ' · ' + event.subject : ''),eventList);
    links(profileLink);
}
async function init() {
    if (!panel) return;
    if (page === 'connexion') showLogin();
    if (page === 'inscription') {
        buildForm(profileFields + emailField + passwords + '<label><input name="accepted_terms" type="checkbox" required>J’accepte les conditions et la politique de confidentialité.</label>', 'Créer mon compte', async data => {
            await api('/auth/register','POST',{...data, accepted_terms:!!data.accepted_terms});
            remember(data.email);
            storeCooldown('verify');
            location.assign('/compte/verification');
        });
        links(loginLink + '<a href="/compte/confidentialite">Confidentialité</a><a href="/compte/conditions">Conditions</a>');
    }
    if (page === 'verification') showVerification(false);
    if (page === 'reinitialisation') showVerification(true);
    if (page === 'mot-de-passe-oublie') {
        buildForm(emailField, 'Envoyer un code', async data => {
            await api('/auth/forgot-password','POST',data);
            remember(data.email);
            storeCooldown('reset');
            location.assign('/compte/reinitialisation');
        });
        links(loginLink + '<a href="/compte/reinitialisation">J’ai déjà un code</a>');
    }
    if (page === 'deconnexion') action('Fermer ma session', async () => { await api('/auth/logout','POST'); location.assign('/'); });
    if (page === 'profil') await showProfile();
    if (page === 'administration') await showAdmin();
}
init().catch(error => message(error.message, true));
