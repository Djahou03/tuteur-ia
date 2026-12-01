# Tuteur IA universitaire

[![CI](https://github.com/Djahou03/tuteur-ia/actions/workflows/ci.yml/badge.svg)](https://github.com/Djahou03/tuteur-ia/actions/workflows/ci.yml)

Un assistant qui répond aux questions d'un étudiant à partir de ses propres supports de cours, en citant la page d'où vient chaque information. Projet personnel, qui sert aussi de terrain d'expérimentation autour du RAG, de l'évaluation des LLM et, à terme, des agents, de MCP et du fine-tuning.

Aujourd'hui en place : ingestion des PDF, recherche vectorielle avec pgvector, réponses en streaming avec citations, interface web en React et outillage d'évaluation (Recall@k, MRR, fidélité, justesse, refus, latence).

## Fonctionnement

```
PDF  ->  extraction (PyMuPDF)  ->  découpage par page  ->  embeddings (e5)  ->  PostgreSQL + pgvector
                                                                                   |
Question  ->  embedding  ->  les 5 passages les plus proches  ----------------------+
                                   |
                                   v
                     LLM (Ollama) : réponse tirée des passages uniquement, avec [1] [2] ...
```

Le découpage ne franchit jamais une limite de page, ce qui permet de citer une page précise. Si les passages retrouvés ne contiennent pas la réponse, le tuteur le dit au lieu d'improviser.

## Organisation du dépôt

```
tuteur-ia/
├── docker-compose.yml          # PostgreSQL + pgvector, et l'API au besoin
├── frontend/                   # interface React sans build, servie par l'API
│   ├── index.html              #   chargement de React et Babel depuis un CDN
│   ├── styles.css
│   └── js/                     #   api.js, App, ChatPage, CoursesPage, Citations
├── data/raw/<matiere>/*.pdf    # cours, un dossier par matière
├── data/eval/questions.jsonl   # jeu de questions d'évaluation
├── evaluation/reports/         # rapports d'évaluation (JSON + Markdown)
├── .github/workflows/ci.yml    # tests lancés à chaque push
└── backend/
    ├── app/
    │   ├── main.py             # application FastAPI
    │   ├── config.py           # réglages (.env)
    │   ├── db.py, schema.sql   # base de données
    │   ├── embeddings.py       # texte -> vecteur (modèle local, ou factice pour les tests)
    │   ├── ingestion/          # parser.py, chunker.py, pipeline.py
    │   ├── retrieval/          # vector.py
    │   ├── generation/         # prompts.py, llm.py
    │   ├── evaluation/         # dataset.py, metrics.py, judge.py, runner.py
    │   └── api/                # documents.py, chat.py
    ├── scripts/                # ingest, ask, evaluate, compare_evals, generate_eval
    └── tests/
```

## Installation

Prérequis : Python 3.11 ou plus, Docker Desktop et [Ollama](https://ollama.com).

```powershell
# Base de données
docker compose up -d db

# Environnement Python
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS / Linux : source .venv/bin/activate
pip install -r requirements-dev.txt

# Configuration
copy .env.example .env            # macOS / Linux : cp .env.example .env

# Modèle de langage
ollama pull qwen2.5:3b
```

Le modèle d'embeddings (environ 500 Mo) se télécharge au premier lancement, puis reste en cache.

## Utilisation

Les cours se rangent par matière dans `data/raw/<matiere>/`, par exemple `data/raw/deep_learning/chapitre1.pdf`. Trois cours de génie logiciel y figurent déjà, dans `data/raw/genie_logiciel/`. Ils ne partent pas sur GitHub (`data/raw/` est exclu par le `.gitignore`), ces supports appartenant à leur auteur.

```powershell
cd backend

# Indexation (seuls les nouveaux PDF sont traités ; --reset repart de zéro)
python -m scripts.ingest

# Recherche seule, sans appel au LLM
python -m scripts.ask "Comment fonctionne la descente de gradient ?" --no-llm

# Question complète
python -m scripts.ask "Comment fonctionne la descente de gradient ?"

# API et interface
uvicorn app.main:app --reload
```

L'interface est alors disponible sur http://localhost:8000/ et la documentation interactive de l'API sur http://localhost:8000/docs.

## Interface

Pas de npm ni de Vite : `index.html` charge React depuis un CDN et Babel compile le JSX dans le navigateur. Une modification d'un fichier `.jsx` se voit au simple rechargement de la page. Le chargement du CDN demande une connexion Internet.

| Fichier | Rôle |
|---|---|
| `js/api.js` | Appels à l'API, lecture du streaming (SSE) |
| `js/App.jsx` | En-tête et navigation |
| `js/ChatPage.jsx` | Question, réponse en streaming, filtre par matière, conversation gardée dans le navigateur |
| `js/Citations.jsx` | Pastilles [1] [2] cliquables et liste des sources |
| `js/CoursesPage.jsx` | Import de PDF et suivi de l'indexation |

Ce fonctionnement convient au développement et à une démo. Une version publique passerait par une étape de build, sans changement dans les composants.

## API

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/documents` | Import d'un PDF (champs `file`, `subject`, `title` facultatif), indexé en arrière-plan |
| GET | `/documents` | Liste des cours et statut d'indexation (`pending`, `ready`, `error`) |
| GET | `/subjects` | Liste des matières |
| POST | `/chat` | Réponse en streaming (SSE) : événements `token`, puis `sources`, puis `done` |
| POST | `/chat/sync` | Même réponse, en un seul bloc JSON |
| POST | `/quiz` | QCM généré à partir d'un cours : `{"document_id": 3, "n_questions": 5, "topic": "chemin critique"}`, thème facultatif |
| GET | `/health` | État du service |

Corps de `/chat` : `{"question": "...", "subject": "deep_learning"}`, la matière étant facultative.

## Tests

```powershell
cd backend
ruff check .                                    # lint
pytest                                          # tests unitaires
docker compose exec db createdb -U tuteur tuteur_test
$env:TEST_DATABASE_URL="postgresql://tuteur:tuteur@localhost:5432/tuteur_test"; pytest   # avec les tests sur base réelle
```

Les tests tournent avec des embeddings factices et un LLM simulé : aucun modèle n'est téléchargé.

La CI GitHub Actions enchaîne trois étapes à chaque push : lint (ruff), tests avec une vraie base
PostgreSQL + pgvector, puis construction de l'image Docker. Sur `main`, l'image (API et interface)
est publiée sur le registre GitHub :

```
docker pull ghcr.io/Djahou03/tuteur-ia:latest
```

## Évaluation

Chaque changement (recherche hybride, reranker, autre modèle) se juge sur un même jeu de questions dont les réponses sont connues, plutôt qu'à l'impression.

### Jeu de questions

`data/eval/questions.jsonl` contient 139 questions écrites à partir des trois cours de génie logiciel (GL_1 histoire, GL_2 introduction et qualité, GL_3 projet logiciel) :
- 119 portent sur les cours : 107 en français et 12 en anglais. Les slides étant en anglais, les questions en français mesurent la capacité de la recherche à passer d'une langue à l'autre ;
- 20 sont hors cours, dont plusieurs volontairement proches du sujet (Scrum, UML, Gantt, COCOMO, TDD), pour vérifier que le tuteur refuse au lieu d'inventer ;
- chaque page citée a été contrôlée automatiquement : elle contient bien la réponse. Quand une slide se répète dans le cours, toutes ses pages sont acceptées.

Le champ `lang` n'entre pas dans le calcul des métriques ; il sert à analyser les résultats par langue.

Format d'une ligne (le modèle complet est dans `data/eval/questions.example.jsonl`) :

```json
{"id": "dl-002", "question": "Que se passe-t-il si le taux d'apprentissage est trop grand ?", "subject": "deep_learning", "expected_answer": "L'apprentissage diverge.", "expected_sources": [{"title": "chapitre2", "page": 4}]}
{"id": "hors-001", "question": "Qui a gagné la Coupe du monde 2018 ?", "in_corpus": false}
```

`title` correspond au nom du PDF sans l'extension, `page` au numéro affiché par un lecteur PDF. Un bon jeu compte une centaine de questions ou plus, environ un cinquième hors cours, avec des formulations d'étudiant plutôt que des phrases recopiées du cours.

`python -m scripts.generate_eval --n 40` produit des questions candidates à partir de passages tirés au hasard, dans `data/eval/candidates.jsonl`. Ce sont des brouillons : elles reprennent souvent le vocabulaire exact du passage, ce qui gonfle les scores, et ne valent qu'après relecture et reformulation.

### Mesure

```powershell
cd backend
python -m scripts.evaluate --retrieval-only --tag v1-vectoriel   # recherche seule : rapide, sans LLM
python -m scripts.evaluate --tag v1-vectoriel                    # avec réponses et notes du juge
python -m scripts.compare_evals                                  # tableau de toutes les versions
```

Chaque exécution laisse dans `evaluation/reports/` un résumé Markdown (métriques, questions ratées, réponses mal notées) et un JSON détaillé.

| Métrique | Ce qu'elle mesure |
|---|---|
| Recall@k | Part des questions dont la bonne page figure parmi les k passages trouvés |
| MRR | Moyenne de 1/rang de la bonne page (1 = toujours en tête, 0 si jamais trouvée) |
| Fidélité | Réponses qui n'affirment rien d'absent des passages (note du juge) |
| Justesse | Réponses conformes à la réponse attendue (note du juge) |
| Citations | Réponses qui citent au moins une source [n] |
| Refus à tort / Refus justes | Questions du cours refusées par erreur, questions hors cours bien refusées |
| Latence | Temps de recherche et de réponse (médiane, 95e centile) |

### Juge

La fidélité et la justesse sont notées par un LLM juge. Faute de configuration dédiée, c'est le modèle du tuteur qui s'en charge, mais un petit modèle local juge assez mal : un modèle plus solide, déclaré via `JUDGE_BASE_URL`, `JUDGE_API_KEY` et `JUDGE_MODEL`, donne des notes plus fiables. Une relecture d'une vingtaine de verdicts permet d'estimer le taux d'accord entre le juge et un humain.

## Changement de modèle

- **LLM** : toute API compatible OpenAI convient (Ollama, OpenAI, Mistral, Groq...), via `LLM_BASE_URL`, `LLM_API_KEY` et `LLM_MODEL`.
- **Embeddings** : `EMBEDDING_MODEL` et `EMBEDDING_DIM`. La taille des vecteurs étant fixée dans la table, un changement impose de recréer la base (`docker compose down -v`, `docker compose up -d db`, puis `python -m scripts.ingest`).

## Feuille de route

- [x] Ingestion PDF, pgvector, réponses citées, API en streaming
- [x] Interface React : chat, sources cliquables, import de cours
- [x] Outillage d'évaluation et jeu de 139 questions
- [x] Première mesure de référence avec le vrai modèle d'embeddings
- [x] Nettoyage de l'indexation (en-têtes répétés, slides vides ou dupliquées) et reranker
- [x] Quiz : QCM générés depuis un cours, corrigés avec la page source
- [ ] Évaluation complète des réponses (fidélité, justesse, refus)
- [ ] Suivi des notions, agent LangGraph, serveur MCP
- [ ] Fine-tuning LoRA et benchmark
- [ ] Observabilité (Langfuse), déploiement, démo

## Résultats

Recherche évaluée sur 139 questions tirées de trois cours de génie logiciel
(119 dans le corpus, 20 hors cours), avec `multilingual-e5-small` et k = 5.

| Version | Changement | Recall@5 | MRR | Latence médiane |
|---|---|---|---|---|
| v1 | Recherche vectorielle seule | 83,2 % | 0,698 | 0,08 s |
| v1.1 | En-têtes répétés et slides presque vides écartés | 93,3 % | 0,797 | 0,09 s |
| v1.2 | Reranker cross-encoder sur 20 candidats | 96,6 % | 0,915 | 1,75 s |

L'analyse des échecs de la v1 montrait que les slides sans contenu (liens Wooclap,
titres de section) remontaient en tête pour beaucoup de questions. Les échecs
restants viennent surtout d'informations présentes uniquement dans des schémas,
que l'extraction de texte ne voit pas.
