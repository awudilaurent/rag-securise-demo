# Assistant RAG sécurisé

Questions-réponses sur une base de documents (PDF, Markdown, texte), avec **sources citées** et **contrôle d'accès par rôle**.

## Architecture

```
documents + acl.json
   │  LlamaIndex : SimpleDirectoryReader + SentenceSplitter (rôles en métadonnées, cachés au LLM)
   ▼
extraits ──► index BM25 LlamaIndex, un par rôle (seulement les extraits autorisés)
   │
   ▼
SecureRetriever (LangChain BaseRetriever) : écarte les extraits suspects (injection de prompt)
   │
   ▼
chaîne LangChain : ChatPromptTemplate | ChatAnthropic (Claude) | StrOutputParser  → réponse citée [1], [2]…
   (sans clé API : réponse extractive locale)
```

## Fonctionnalités

- **Ingestion LlamaIndex** de PDF, `.md` et `.txt`, découpés en extraits ; les rôles autorisés sont stockés en métadonnées et exclus du texte envoyé au modèle.
- **Contrôle d'accès** (`acl.json`) : chaque rôle interroge un index BM25 construit uniquement avec les extraits qu'il peut lire. Un document interdit ne peut jamais remonter. Un document sans règle n'est visible que par `admin` (refus par défaut).
- **Défense contre l'injection de prompt** : le retriever LangChain écarte et signale les extraits contenant des instructions suspectes ; le prompt système traite les extraits comme des données.
- **Génération LangChain + Claude** si `ANTHROPIC_API_KEY` est défini, sinon réponse extractive locale, sans appel réseau.

## Démo web

```bash
pip install -r requirements-dev.txt
uvicorn app:app --reload
```

Puis ouvrir http://localhost:8000 : choisir un rôle, poser une question. L'API est documentée sur `/docs` (`POST /api/ask`, `GET /api/health`).

Déploiement Vercel : `app.py` est détecté comme point d'entrée Python. Ajouter `ANTHROPIC_API_KEY` dans les variables d'environnement du projet pour des réponses générées par Claude.

## Installation (ligne de commande)

```bash
pip install -r requirements-dev.txt
```

## Utilisation

```bash
python -m secure_rag index exemples/docs
python -m secure_rag ask "Quand ont lieu les déploiements ?" --role technique
python -m secure_rag ask "Quel est le salaire d'entrée ?" --role public   # refusé : document RH
```

Options : `--local` force la réponse extractive ; `RAG_MODEL` change le modèle Claude (par défaut `claude-sonnet-5-5`).

Format de `acl.json` :

```json
{ "grille-salaires.md": ["rh"], "*": ["public"] }
```

## Tests

```bash
python -m pytest -q
```

Les 8 tests vérifient les citations, le refus d'accès à un rôle non autorisé, l'exclusion d'un document piégé et la chaîne LangChain (avec un modèle factice, sans clé API) et l'API web. Ils tournent aussi dans GitHub Actions.

## Pistes d'évolution

- Recherche hybride : embeddings vectoriels (PGVector) en complément du BM25.
- API web (FastAPI) avec authentification et journal d'audit des questions.
