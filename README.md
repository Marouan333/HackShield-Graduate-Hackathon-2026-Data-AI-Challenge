# VeriClaim Hackathon

## Notre prototype

VeriClaim transforme un dossier de sinistre automobile en décision traçable. Chaque conclusion cite les preuves (`evidence_id`) et les clauses du contrat sur lesquelles elle repose. Un dossier incomplet, contradictoire ou illisible part en revue humaine ; un score de fraude n'est jamais présenté comme une preuve.

Les trois couches sont terminées : (1) chaîne hors ligne à base de règles, (2) modèles locaux de vision et de lecture de devis, avec mesures sur un jeu de test séparé, (3) écran de revue, actions du relecteur, page de mesures et projets de courrier.

**Vidéo de démonstration** : [voir la vidéo](https://drive.google.com/file/d/1T7jAEERk6ejQbXHjL9wH02U5gfh3_hZa/view?usp=sharing)

**Rapport technique (PDF, version anonymisée)** : [docs/rapport.pdf](docs/rapport.pdf)

### En bref

| Question du guide d'évaluation | Réponse |
| --- | --- |
| Installation et lancement | `uv sync`, `npm --prefix web ci`, puis les commandes ci-dessous. Écran : http://localhost:3000 |
| Modèles et services externes | Aucun service externe ni clé API ; tout fonctionne hors ligne une fois les dépendances installées. Optionnel : `qwen2.5vl:7b` (vision) et `llama3.1:8b` (lecture de devis) via Ollama, en local. |
| Jeu de test et chiffres | Jeu holdout de 30 dossiers, graine jamais utilisée, mesuré une seule fois : décisions 100 %, routage 86,7 %, revue fraude précision et rappel 100 %, aucune décision automatique erronée (avec LLM). Le premier jeu de test est gardé tel quel pour comparaison. Voir [Mesures](#mesures). |
| Limites | Voir [Limites actuelles](#limites-actuelles). |
| Coût | 0 EUR d'API par dossier. Mode règles : aucun GPU, 34 ms par dossier. Avec le LLM seul : 1,5 s. Avec les deux modèles : un GPU de 8 Go, 15,6 s par dossier en moyenne. |
| Données | Uniquement les données synthétiques du dépôt. Aucune donnée personnelle ni secret ; un contrôle gitleaks tourne à chaque commit. |

### Installer et lancer

Prérequis : Python 3.11 ou plus avec [uv](https://docs.astral.sh/uv/), Node.js 20 ou plus. Les modèles locaux sont facultatifs : sans Ollama, tout fonctionne en mode règles, et ce sont ces résultats qui sont versionnés dans `results/`.

```bash
uv sync                                                       # dépendances Python
npm --prefix web ci                                           # dépendances de l'écran de revue
uv run vericlaim run data/synthetic-dataset/claims.json --out results
npm --prefix web run dev                                      # écran : http://localhost:3000
node scripts/check.mjs                                        # lint, types, tests, build
```

La commande `run` écrit, pour chaque dossier, `results/<id>.json` (la décision), `results/<id>.evidence.json` (l'EvidenceStore validé contre [contracts/evidence-store.schema.json](contracts/evidence-store.schema.json)) et `results/letters/<id>.txt` (le projet de courrier). Un exemple est dans [results/example-decision.json](results/example-decision.json). `node scripts/check.mjs` lance le lint (ruff, ESLint), la vérification des types, les tests (pytest et `node --test`) et la compilation de l'écran. Le hook `.githooks/pre-commit` ajoute un contrôle des secrets (gitleaks) puis ce même script à chaque commit.

La police de l'écran (Geist, licence SIL Open Font License 1.1) est incluse dans le dépôt (`web/app/fonts/`) : l'écran se compile et s'affiche sans accès Internet.

### Résultats sur les quatre cas synthétiques

| Cas | Décision | Routage | Risque de fraude | Citations principales |
| --- | --- | --- | --- | --- |
| `CLM-SYN-001` | `covered`, 1550 EUR (devis 1850 moins franchise 300) | automatique | faible | C-01, C-05 |
| `CLM-SYN-002` | `undetermined`, aucune image ne montre de dommage et aucun devis | revue humaine | inconnu | C-03 |
| `CLM-SYN-003` | `undetermined`, montant déclaré 5,3 fois le devis, devis daté avant le sinistre | revue fraude | élevé (1,0) | C-01, C-04 |
| `CLM-SYN-004` | `not_covered`, panne mécanique exclue | automatique | faible | C-02 |

Les quatre cas correspondent à `expected-results.json`. Le test [tests/test_synthetic_cases.py](tests/test_synthetic_cases.py) le vérifie à chaque contrôle.

### Comment la chaîne décide

1. **Validation** (`validate.py`) : chaque pièce jointe est vérifiée avant lecture. Fichier absent, type non pris en charge, chemin hors du dossier `data/` ou police inconnue donnent `invalid_input` ; fichier vide ou binaire donne `low_quality`. Le dossier part en revue humaine, sans plantage.
2. **Extraction** (`extract.py`) : formulaire, conditions de la police, devis (montant, date, zone) et légendes des images SVG deviennent des preuves `ev-...`, rédigées en français.
3. **Contrôles** (`consistency.py`, `fraud.py`) : trois contradictions nommées, chacune liée à ses preuves. Le score est une somme de poids fixes plafonnée à 1 : 0,6 pour un montant déclaré supérieur à 1,5 fois le devis, 0,6 pour un devis daté avant le sinistre (deux impossibilités documentaires, chacune suffit à saisir l'équipe fraude), 0,3 pour une zone abîmée que le devis ne nomme pas (plus faible : seule, elle reste en revue humaine). À partir de 0,6 : revue fraude ; en dessous, avec au moins un signal : revue humaine. La comparaison des zones tient compte des synonymes courants (portière et porte, pare-chocs et bouclier, hayon et coffre, aile et garde-boue, droit et droite), sans jamais confondre deux côtés, deux positions ou deux pièces.
4. **Schéma** : l'EvidenceStore est validé contre le schéma officiel ; un échec donne `extraction_failed`.
5. **Arbitre** (`arbiter.py`) : il ne reçoit que l'EvidenceStore validé, jamais les fichiers bruts. Un test supprime les fichiers et interdit toute lecture disque pendant la décision.
6. **Vérification des citations** (`citations.py`) : un `evidence_id` ou une clause inconnus rejettent la décision (`citation_invalid`) et le dossier part en revue humaine.
7. **Seuil de confiance** : l'arbitre ne décide jamais automatiquement si une preuve citée a une confiance inférieure à 0,7. La décision proposée est conservée et un humain la confirme.

L'ordre des étapes est fixé dans le code (`pipeline.py`) ; aucun modèle ne choisit les contrôles.

**Fraude et faux positifs** : un score n'est jamais une preuve. Il ne fait qu'orienter : à partir de 0,6, revue fraude ; en dessous, avec au moins un signal, revue humaine. Aucun dossier n'est refusé à cause d'un score. Sur le jeu test v1, la revue fraude n'a eu aucun faux positif (précision 100 %), mais deux dossiers honnêtes ont déclenché le signal de zone parce que le devis nommait la pièce autrement : ils sont partis en revue humaine, sans accusation. La table de synonymes ajoutée ensuite corrige ce cas (voir [Mesures](#mesures)).

**Choix assumé** : les contrôles de fraude ne tournent que pour les dossiers que le contrat pourrait payer. Un refus fondé sur le seul contrat (exclusion C-02, sinistre hors période) n'utilise aucune pièce contestée et ne reçoit donc pas de score de fraude.

### Vérifier la traçabilité

Les cinq vérifications du guide d'évaluation, sur n'importe quel dossier :

1. Les preuves citées sont dans `citations` de `results/<id>.json`.
2. Chaque identifiant existe dans `results/<id>.evidence.json` ; `citations.py` rejette sinon la décision (`citation_invalid`), et la perturbation `invented_citation` le prouve.
3. Le texte de chaque preuve (`claim`, `attributes`) est affiché à côté de la décision dans l'écran de revue, onglet Preuves, avec son identifiant.
4. L'arbitre est aveugle : `tests/test_arbiter.py::test_arbiter_decides_with_the_raw_files_gone` supprime les pièces et interdit toute lecture de fichier pendant la décision.
5. Les clauses citées existent dans `data/synthetic-dataset/contracts/` ; l'écran affiche leur texte, et une clause inconnue rejette la décision.

### Écran de revue (couche 3)

Prérequis : Node.js 20 ou plus.

```bash
npm --prefix web ci
npm --prefix web run dev     # puis ouvrir http://localhost:3000
```

L'écran suit la disposition des consoles de gestion de sinistres et de fraude. À gauche, la file des dossiers : vues À traiter, Automatiques et Tous avec leur nombre, recherche par numéro, et pour chaque dossier son circuit, sa décision, son montant et une jauge de risque (« Non évalué » quand aucun score n'a pu être calculé). Au centre, le dossier ouvert commence par une carte de verdict en trois parties : la décision proposée (montant éligible, confiance, état), le risque de fraude (score sur une jauge avec le seuil de 0,60, signaux, rappel qu'un score ne prouve rien) et une action recommandée unique, dérivée de la décision machine sans jamais la changer (par exemple : vérifier les 2 points signalés, demander les pièces manquantes, aucune action). Le détail est rangé en onglets : Synthèse (explication, points à vérifier), Preuves (regroupées par source, avec leur confiance ; en rouge sous 70 %), Contrat (texte des clauses citées), Courrier et Historique. Un fichier de résultat invalide est signalé dans la file et n'est pas affiché.

Sur un dossier en revue humaine ou en revue fraude, le bouton « Prendre la décision » ouvre un panneau latéral : le relecteur choisit couvert, non couvert ou demande de pièces, avec une note obligatoire. L'action est ajoutée à `results/review-log.jsonl` (date, note, et référence de la décision machine avec son empreinte SHA-256). La décision proposée par la machine n'est jamais modifiée ; un dossier décidé automatiquement n'offre aucune action. Le journal reste local et n'est pas versionné.

Chaque dossier reçoit aussi un projet de courrier en français (`results/letters/<id>.txt`), affiché dans l'onglet Courrier. Il est construit à partir de la décision et des seules preuves citées, et doit être relu par un gestionnaire avant envoi. Un dossier en revue reçoit un courrier neutre : aucun signal ni score n'y est mentionné.

La page **Mesures** (http://localhost:3000/mesures) présente les résultats de `results/metrics.json` et `results/perturbations.json` : choix du jeu (dev, test v1 ou holdout ; holdout par défaut) et du mode, exactitudes avec l'écart par rapport au jeu test v1, décisions automatiques erronées, taux de revue, précision et rappel de la revue fraude, temps par dossier, matrices de confusion en carte de chaleur, comparaison des quatre modes, dossiers mal routés et perturbations. Chaque chiffre porte une légende en français courant.

### Modèles locaux optionnels (couche 2)

Les deux options utilisent [Ollama](https://ollama.com) en local ; aucune donnée ne quitte la machine et le coût d'API est nul. Sans Ollama, la chaîne fonctionne à base de règles. Les chiffres des quatre modes sont déjà mesurés et visibles dans la page Mesures : il n'est pas nécessaire d'installer les modèles pour les consulter.

```bash
ollama pull qwen2.5vl:7b    # vision, environ 6 Go
ollama pull llama3.1:8b     # lecture de devis, environ 5 Go
uv run vericlaim run data/synthetic-dataset/claims.json --out results --vision --llm
```

- **`--vision`** (`vision.py`) : chaque photo est rendue en PNG et jugée par `qwen2.5vl:7b`. La légende du fichier reste une seconde lecture indépendante : si les deux divergent sur la présence d'un dommage, la photo est jugée incertaine et le dossier part en revue humaine. Modèle indisponible ou réponse hors format : la légende est utilisée et l'erreur est notée dans la preuve.
- **`--llm`** (`llm.py`) : `llama3.1:8b` lit les devis rédigés en texte libre que les règles ne savent pas lire. Quatre garde-fous : il n'est interrogé que pour les champs manquants ; sa réponse doit respecter un schéma JSON ; chaque valeur doit figurer dans le document ; ses lectures ont une confiance de 0,6, donc un humain confirme toujours. Modèle indisponible : seuls les champs lus par les règles sont gardés.

Si Ollama n'est pas lancé, `--vision` et `--llm` ne font pas échouer la commande : les résultats sont ceux du mode règles, et l'indisponibilité est notée dans les preuves.

Réglages (variables d'environnement, toutes facultatives) :

| Variable | Valeur par défaut | Rôle |
| --- | --- | --- |
| `OLLAMA_URL` | `http://localhost:11434` | Adresse d'Ollama, par exemple sur une autre machine du réseau |
| `VERICLAIM_VISION_MODEL` | `qwen2.5vl:7b` | Modèle de vision |
| `VERICLAIM_TEXT_MODEL` | `llama3.1:8b` | Modèle de lecture de devis |
| `VERICLAIM_LIVE_TESTS` | absent | `1` lance aussi les tests qui interrogent les vrais modèles |

Le modèle décrit une image ou lit un champ. Il ne décide jamais de la couverture, du routage ni des contrôles à exécuter.

### Mesures

```bash
uv run python eval/generate.py --seed dev      # 30 dossiers étiquetés, jeu de réglage
uv run python eval/evaluate.py --split dev [--vision] [--llm]
uv run python eval/perturb.py                  # 7 perturbations
```

Les étiquettes viennent du scénario généré (ce qui s'est vraiment passé), pas des règles. Trois jeux de 30 dossiers, chacun avec sa graine :

- `dev` : jeu de réglage. Ses chiffres sont optimistes.
- `test` (v1) : généré et mesuré une seule fois à la fin de la couche 2, gardé tel quel. Il a révélé deux défauts, corrigés ensuite sur `dev` uniquement : une fraude à une seule contradiction partait en revue humaine (poids 0,45, sous le seuil de 0,6), et un devis qui nomme la pièce autrement (porte pour portière) était signalé.
- `holdout` : graine jamais utilisée, générée après cette correction et mesurée une seule fois, sans réglage ensuite. C'est le chiffre qui fait foi pour le code actuel.

Résultats complets : [results/metrics.md](results/metrics.md).

```bash
uv run python eval/generate.py --seed holdout
uv run python eval/evaluate.py --split holdout [--vision] [--llm]
```

| Jeu `holdout` (30 dossiers, non vu) | Règles | + LLM | + vision | + vision + LLM |
| --- | --- | --- | --- | --- |
| Exactitude des décisions | 86,7 % | 100 % | 86,7 % | 100 % |
| Exactitude du routage | 76,7 % | 86,7 % | 76,7 % | 86,7 % |
| Décisions automatiques / erronées | 14 / 0 | 14 / 0 | 14 / 0 | 14 / 0 |
| Citations invalides | 0 % | 0 % | 0 % | 0 % |
| Revue fraude : précision / rappel | 100 % / 57,1 % | 100 % / 100 % | 100 % / 57,1 % | 100 % / 100 % |
| Temps par dossier : moyen / 95 % | 34 ms / 105 ms | 1,5 s / 4,7 s | 4,7 s / 5,7 s | 15,6 s / 39,4 s |

Pour comparaison, le jeu `test` v1 avec le code de l'époque : décisions 83,3 % (règles) et 93,3 % (avec LLM), routage 70 %, rappel fraude 42,9 %, précision 100 %, aucune décision automatique erronée.

En mode règles seul, les fraudes manquées sont des devis rédigés en texte libre que les règles ne savent pas lire : sans montant, le dossier part en revue humaine. Avec le LLM, les 4 erreurs de routage restantes sont toutes des devis lus par le modèle : le montant est juste, mais une lecture par le modèle est toujours confirmée par un humain (confiance 0,6, sous le seuil de 0,7). C'est un choix de sécurité, pas un défaut à corriger.

Les erreurs par étape (validation, extraction, schéma, arbitre, citations) sont comptées dans [results/metrics.md](results/metrics.md) : sur le jeu holdout, aucune erreur de validation, d'extraction ni de citation ; 16 dossiers sont envoyés à un humain par l'arbitre.

Aucune décision automatique erronée sur les 360 passages (dev, test v1 et holdout, quatre modes chacun) : toutes les erreurs envoient un dossier vers un humain. Les 7 perturbations (fichier absent, date modifiée, fichier illisible, citation inventée, instructions cachées dans un devis, y compris lues par un modèle qui leur obéit) finissent toutes dans l'état attendu.

### Limites actuelles

- Les photos générées sont des dessins avec une zone rouge : la vision y voit le dommage 27 fois sur 27, mais cela ne mesure pas des photos réelles (VehiDE non utilisé). Elle nomme la pièce abîmée dans 9 cas sur 27 seulement ; la zone vient donc de la légende.
- Faux positifs possibles : un devis daté avant le sinistre suffit désormais à saisir l'équipe fraude. Une simple erreur de saisie de date y enverra donc un dossier honnête. Le score oriente le dossier, il ne prouve rien (clause C-04) : c'est un gestionnaire qui tranche. Sur les jeux générés, aucun dossier honnête n'a atteint le seuil (précision 100 %), mais ces jeux ne contiennent pas d'erreurs de saisie.
- Les poids et la table de synonymes ont été corrigés après le jeu test v1, sur le jeu dev. Le jeu holdout mesure le résultat, mais il sort du même générateur : de vrais devis peuvent nommer les pièces autrement.
- La confiance annoncée par le modèle de vision est mal calibrée (souvent 0,5 quand il a raison) ; c'est l'accord avec la légende qui la relève.
- Les deux modèles se partagent 8 Go de mémoire graphique : avec les deux options, le temps par dossier monte à 15 s en moyenne (39 s pour 95 % des dossiers). Le premier appel charge le modèle (environ 3 minutes). Le temps sur une machine sans GPU n'a pas été mesuré.
- Les descriptions de sinistre fournies par l'assuré sont citées telles quelles, dans leur langue d'origine (certaines sont en anglais dans les données synthétiques).
- Non mesuré : photos réelles, devis PDF scannés, audio, et fraudes plus subtiles que les trois contradictions codées. Les perturbations portent sur deux dossiers seulement.

### Questions de soutenance

- **Déterministe ou probabiliste ?** Validation, extraction par règles, contrôles, score, arbitre et vérification des citations sont déterministes. Seules les lectures optionnelles (vision, LLM) sont probabilistes ; elles produisent des preuves, jamais une décision.
- **Comment l'arbitre est-il empêché de lire une pièce brute ?** Il ne reçoit que l'objet EvidenceStore validé, sans chemin de fichier ; un test le fait décider pièces supprimées et lecture disque interdite.
- **Comment une citation inventée est-elle détectée ?** Chaque citation est comparée aux preuves et aux clauses existantes ; une seule inconnue rejette la décision et envoie le dossier à un humain.
- **Quels cas vont obligatoirement à un humain ?** Pièce manquante, illisible ou invalide ; preuves insuffisantes ; au moins un signal de fraude ; preuve citée de confiance inférieure à 0,7 (dont toute lecture par le modèle de langage, et toute photo dont la vision contredit la légende) ; sortie rejetée par le schéma ou par la vérification des citations.
- **Qu'avez-vous mesuré, et que reste-t-il ?** Voir [Mesures](#mesures) et la liste ci-dessus.
## Sujet du hackathon (kit de depart)

VeriClaim est un prototype de tri et d'arbitrage de sinistres d'assurance. Le systeme recoit un dossier de sinistre automobile et produit une decision traceable, un score de risque de fraude et un projet de lettre.

Ce depot est le kit de depart des equipes. Il contient le sujet, le perimetre recommande, les contrats d'echange, un dossier de demonstration et la grille d'evaluation.

## Demarrage rapide

1. Lire [BRIEF.md](BRIEF.md), puis choisir un niveau d'ambition.
2. Prendre connaissance du contrat [contracts/evidence-store.schema.json](contracts/evidence-store.schema.json).
3. Executer la chaine sur [data/sample-claim](data/sample-claim/).
4. Mesurer le resultat avec [EVALUATION.md](EVALUATION.md).
5. Pour noter les equipes, suivre [EVALUATOR_GUIDE.md](EVALUATOR_GUIDE.md).
6. Completer [SUBMISSION.md](SUBMISSION.md) avant la soutenance.
7. Pour le workflow des branches et les acces directs, suivre [COLLABORATION.md](COLLABORATION.md).
8. Pour les resultats et metriques a fournir, suivre [RESULTS_EXPECTATIONS.md](RESULTS_EXPECTATIONS.md).

## Travail demande aux equipes

Construire un prototype qui transforme un dossier de sinistre automobile en decision exploitable et verifiable.

Le prototype doit au minimum :

- recevoir et valider un dossier de sinistre ;
- analyser au moins deux modalites, par exemple formulaire + image ou formulaire + document ;
- produire des conclusions structurees dans l'EvidenceStore ;
- rechercher les clauses pertinentes du contrat et citer les preuves utilisees ;
- calculer un score de risque de fraude avec des signaux explicables ;
- prendre une decision ou orienter le dossier vers une revue humaine ;
- gerer au moins un fichier manquant, une information contradictoire ou une sortie invalide ;
- fournir une demonstration, des tests et des mesures ;
- documenter les choix techniques, les limites, la latence et le cout estime.

Les equipes peuvent choisir le niveau de base, intermediaire ou avance decrit dans [BRIEF.md](BRIEF.md). Elles doivent privilegier une chaine complete et mesuree plutot qu'une couverture superficielle de toutes les modalites.

## Dataset principal recommande

Le projet recommande **VehiDE** pour l'analyse des dommages automobiles. Il contient environ 13 945 photos haute resolution et plus de 32 000 instances annotees. La page du dataset indique une licence Apache 2.0. Les instructions de telechargement reproductibles sont dans [data/vehide/README.md](data/vehide/README.md).

Les images ne sont pas incluses dans GitHub en raison de leur taille ; chaque equipe les telecharge localement.

Le pack de cas synthetiques inclut aussi des declarations, polices, clauses de contrat et resultats attendus pour tester le flux complet : [data/synthetic-dataset/README.md](data/synthetic-dataset/README.md).



## Principes non negociables

- Les donnees de demonstration sont synthetiques : ne jamais deposer de donnees personnelles reelles.
- L'arbitre ne lit que l'EvidenceStore, jamais les pieces brutes.
- Toute affirmation de decision doit citer un `evidence_id` existant.
- Une sortie invalide doit etre rejetee explicitement et rester observable.
- Les secrets restent dans un fichier `.env` local et ne sont jamais commites.

## Structure

```text
BRIEF.md                 Sujet et objectifs
ARCHITECTURE.md          Architecture cible et flux de demo
DATASETS.md              Donnees autorisees et regles de confidentialite
EVALUATION.md            Mesures et grille de notation
SUBMISSION.md            Checklist de rendu des equipes
EVALUATOR_GUIDE.md       Procedure de notation commune
contracts/               Contrats JSON de l'interface entre agents
data/sample-claim/       Dossier synthetique de demonstration
data/synthetic-dataset/  Cas, polices et contrat synthetiques
data/vehide/             Instructions pour le dataset image principal
src/vericlaim/           Notre chaine : validation, extraction, controles, arbitre, citations, courriers
tests/                   Tests pytest (dont les quatre cas attendus et l'arbitre aveugle)
eval/                    Generateur de dossiers etiquetes, evaluation, perturbations
results/                 Decisions, EvidenceStores, courriers, mesures
web/                     Ecran de revue et page de mesures (Next.js)
docs/                    Specification et plan de travail
```

## Services optionnels

Une implementation locale est acceptable. Les services suivants sont facultatifs : un fournisseur LLM, Supabase pour la persistance et Langfuse pour la tracabilite. Les equipes doivent documenter leurs choix et les limites de leur prototype.

## Licence des donnees

Chaque equipe doit verifier la licence des jeux de donnees externes utilises et l'indiquer dans sa presentation. Le dossier `data/sample-claim` est synthetique et fourni uniquement pour la demonstration.