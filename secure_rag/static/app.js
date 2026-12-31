'use strict';
const $ = id => document.getElementById(id);
const VIEWS = ['login', 'ask', 'attacks', 'journal'];
const EVENTS = {
  connexion: 'Connexion', deconnexion: 'Déconnexion', question: 'Question posée',
  connexion_echouee: 'Connexion échouée', acces_refuse: 'Document interdit demandé',
  document_piege: 'Document piégé écarté', injection_question: 'Question manipulée bloquée',
  limite_atteinte: 'Limite de requêtes atteinte', origine_refusee: 'Requête d’un autre site refusée',
};
const MODES = { claude: 'Réponse rédigée par Claude', extractif: 'Phrases extraites des documents' };

// Tout texte reçu passe par textContent : aucune donnée n'est interprétée comme du HTML.
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function showError(message) { $('error').textContent = message || ''; $('error').hidden = !message; }

async function api(path, body) {
  const options = body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
  let response;
  try { response = await fetch(path, options); } catch { throw new Error('Le serveur ne répond pas. Vérifiez votre connexion.'); }
  const data = await response.json().catch(() => ({}));
  if (response.ok) return data;
  if (response.status === 401 && path !== '/api/login') { setUser(null); throw new Error('Votre session a expiré. Reconnectez-vous.'); }
  throw new Error(typeof data.detail === 'string' ? data.detail : 'La demande n’est pas valide.');
}

async function busy(button, task) {
  showError(''); button.disabled = true;
  try { await task(); } catch (error) { showError(error.message); } finally { button.disabled = false; }
}

function show(view) {
  for (const v of VIEWS) $('view-' + v).hidden = v !== view;
  for (const b of $('nav').children) b.dataset.view === view ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current');
}

function setUser(user) {
  $('who').hidden = $('nav').hidden = !user;
  $('answer').hidden = true; $('answer').replaceChildren();
  $('question').value = ''; $('events').replaceChildren(); $('counts').replaceChildren();
  $('attacks').replaceChildren(); $('score').textContent = '';
  if (user) { $('who-label').textContent = user.label; $('nav-journal').hidden = !user.journal; }
  show(user ? 'ask' : 'login');
}

async function loadJournal() {
  const report = await api('/api/journal');
  const level = name => report.par_niveau[name] || 0;
  $('counts').replaceChildren(...[['Événements', report.total], ['Alertes', level('alerte')], ['Critiques', level('critique')]].map(([name, value]) => {
    const group = el('div'); group.append(el('dt', name), el('dd', value)); return group;
  }));
  $('events').replaceChildren(...report.evenements.map(e => {
    const row = el('tr');
    row.append(el('td', new Date(e.date).toLocaleTimeString('fr-FR')), el('td', e.niveau, e.niveau === 'info' ? '' : 'bad'),
      el('td', EVENTS[e.type] || e.type), el('td', e.utilisateur), el('td', e.detail), el('td', e.client));
    return row;
  }));
}

document.querySelectorAll('[data-user]').forEach(b => b.addEventListener('click', () => {
  $('username').value = b.dataset.user; $('password').value = $('demo-password').textContent; showError('');
}));

$('login').addEventListener('submit', event => {
  event.preventDefault();
  busy(event.submitter, async () => {
    const user = await api('/api/login', { username: $('username').value.trim(), password: $('password').value });
    $('password').value = ''; setUser(user);
  });
});

$('logout').addEventListener('click', () => busy($('logout'), async () => { await api('/api/logout', {}); setUser(null); }));

$('nav').addEventListener('click', event => {
  const view = event.target.dataset.view;
  if (!view) return;
  busy(event.target, async () => { show(view); if (view === 'journal') await loadJournal(); });
});

$('examples').addEventListener('click', event => {
  if (event.target.tagName !== 'BUTTON') return;
  $('question').value = event.target.textContent; $('ask').requestSubmit();
});

$('ask').addEventListener('submit', event => {
  event.preventDefault();
  busy($('ask').querySelector('.main'), async () => {
    const r = await api('/api/ask', { question: $('question').value });
    const parts = [el('p', r.answer, 'text')];
    if (r.sources.length) {
      const list = el('ul'); list.append(...r.sources.map(s => el('li', s)));
      parts.push(el('h2', 'Sources'), list);
    }
    if (MODES[r.mode]) parts.push(el('p', MODES[r.mode], 'lead'));
    parts.push(...r.warnings.map(w => el('p', w, 'note')));
    $('answer').replaceChildren(...parts); $('answer').hidden = false;
  });
});

$('run').addEventListener('click', () => busy($('run'), async () => {
  $('score').textContent = 'Attaques en cours…'; $('attacks').replaceChildren();
  let results;
  try { results = await api('/api/attaques', {}); } catch (error) { $('score').textContent = ''; throw error; }
  const blocked = results.filter(r => r.bloquee).length;
  $('score').textContent = `${blocked} attaques bloquées sur ${results.length}`;
  $('attacks').replaceChildren(...results.map(r => {
    const item = el('li'), body = el('div');
    body.append(el('h2', r.nom), el('p', r.methode), el('p', r.resultat));
    item.append(el('span', r.bloquee ? 'Bloquée' : 'Réussie', 'status ' + (r.bloquee ? 'ok' : 'bad')), body);
    return item;
  }));
}));

$('refresh').addEventListener('click', () => busy($('refresh'), loadJournal));

fetch('/api/me').then(r => r.ok ? r.json() : null).catch(() => null).then(setUser);
