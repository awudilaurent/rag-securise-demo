# Assistant documentaire sécurisé

Questions-réponses sur les documents internes d'une banque **fictive**, avec sources citées, accès par rôle, journal de sécurité et attaques rejouables.

## Ce que montre le projet

| Risque | Protection | Où |
|---|---|---|
| Un visiteur se déclare RH ou administrateur | Le rôle est lu côté serveur, à partir du compte connecté | `app.py`, `secure_rag/auth.py` |
| Lecture d'un document interdit | Un index de recherche par rôle ; refus par défaut sans règle | `secure_rag/index.py` |
| Session volée, modifiée ou expirée | Jeton signé (HMAC-SHA256), 30 minutes, cookie `HttpOnly`, `Secure`, `SameSite=Strict` | `secure_rag/auth.py` |
| Mots de passe devinés | Hachage scrypt, 5 essais par tranche de 5 minutes, même message d'erreur dans tous les cas | `secure_rag/auth.py`, `limits.py` |
| Document ou question qui manipule l'assistant | Détection après normalisation (accents, caractères invisibles, lettres ressemblantes) | `secure_rag/guard.py` |
| XSS, clickjacking, requêtes d'un autre site | CSP sans `unsafe-inline`, contrôle de l'origine, texte jamais interprété comme du HTML | `app.py`, `static/app.js` |
| Abus de l'API | 40 requêtes par minute, 4 Ko au plus par requête | `app.py` |
| Incident invisible | Journal réservé à l'équipe sécurité, sans question ni adresse IP en clair | `secure_rag/audit.py` |

La page « Tester les attaques » rejoue huit attaques contre ces composants et affiche le résultat réel.

## Fonctionnement

```
documents + acl.json
   │  LlamaIndex : lecture et découpage, rôles autorisés en métadonnées
   ▼
index BM25 par rôle (seulement les extraits autorisés)
   │
   ▼
retriever LangChain : écarte les extraits suspects
   │
   ▼
réponse citée [1] : Claude si ANTHROPIC_API_KEY est défini, sinon phrases extraites des documents
```

## Lancer en local

```bash
pip install -r requirements-dev.txt
uvicorn app:app --reload
```

Ouvrir http://localhost:8000. Les comptes de démonstration (`exemples/comptes.json`) et leur mot de passe commun, volontairement public, sont affichés sur la page de connexion.

## Variables d'environnement

| Nom | Rôle |
|---|---|
| `SESSION_SECRET` | Clé de signature des sessions, 32 caractères au moins. **À définir en production** : sinon chaque instance crée la sienne et les visiteurs sont déconnectés. Exemple : `python -c "import secrets; print(secrets.token_hex(32))"` |
| `ANTHROPIC_API_KEY` | Facultatif : réponses rédigées par Claude |
| `RAG_MODEL` | Facultatif : modèle Claude utilisé |
| `RAG_DOCS_DIR` | Facultatif : autre dossier de documents |

## Ligne de commande

```bash
python -m secure_rag index exemples/docs
python -m secure_rag ask "Quel est le plafond de retrait au guichet ?" --role guichet
```

## Tests

```bash
python -m pytest -q
```

Ils tournent aussi dans GitHub Actions.

## Limites connues

- Le journal et les limites de requêtes sont en mémoire : ils sont propres à chaque instance et repartent de zéro au redémarrage. En production, il faudrait une base partagée (Redis, PostgreSQL) et un envoi vers un SIEM.
- La déconnexion efface le cookie, mais un jeton copié avant reste valable jusqu'à son expiration.
- La détection d'injection repose sur des motifs et peut être contournée. La protection principale est l'index par rôle.
- Pas de double authentification ni de gestion des comptes : c'est une démonstration.
