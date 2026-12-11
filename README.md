# VeriClaim Hackathon

## Notre prototype

VeriClaim transforme un dossier de sinistre automobile en decision tracable. Chaque conclusion cite les preuves (`evidence_id`) et les clauses du contrat sur lesquelles elle repose. Un dossier incomplet, contradictoire ou illisible part en revue humaine ; un score de fraude n'est jamais presente comme une preuve.

Les trois couches sont terminees : (1) chaine hors ligne a base de regles, (2) modeles locaux de vision et de lecture de devis, avec mesures sur un jeu de test separe, (3) ecran de revue, actions du relecteur, page de mesures et projets de courrier.

### En bref

| Question du guide d'evaluation | Reponse |
| --- | --- |
| Installation et lancement | `uv sync`, `npm --prefix web ci`, puis les commandes ci-dessous. Ecran : http://localhost:3000 |
| Modeles et services externes | Aucun service externe ni cle API. Optionnel : `qwen2.5vl:7b` (vision) et `llama3.1:8b` (lecture de devis) via Ollama, en local. |
| Jeu de test et chiffres | Jeu holdout de 30 dossiers, graine jamais utilisee, mesure une seule fois : decisions 100 %, routage 86,7 %, revue fraude precision et rappel 100 %, aucune decision automatique erronee (avec LLM). Le premier jeu de test est garde tel quel pour comparaison. Voir [Mesures](#mesures). |
| Limites | Voir [Limites actuelles](#limites-actuelles). |
| Cout | 0 EUR d'API par dossier. Mode regles : aucun GPU, 34 ms par dossier. Avec le LLM seul : 1,5 s. Avec les deux modeles : un GPU de 8 Go, 15,6 s par dossier en moyenne. |
| Donnees | Uniquement les donnees synthetiques du depot. Aucune donnee personnelle ni secret ; un controle gitleaks tourne a chaque commit. |

### Installer et lancer

Prerequis : Python 3.11 ou plus avec [uv](https://docs.astral.sh/uv/), Node.js 20 ou plus. Les modeles locaux sont facultatifs.

```bash
uv sync                                                       # dependances Python
npm --prefix web ci                                           # dependances de l'ecran de revue
uv run vericlaim run data/synthetic-dataset/claims.json --out results
npm --prefix web run dev                                      # ecran : http://localhost:3000
node scripts/check.mjs                                        # lint, types, tests, build
```

La commande `run` ecrit, pour chaque dossier, `results/<id>.json` (la decision), `results/<id>.evidence.json` (l'EvidenceStore valide contre [contracts/evidence-store.schema.json](contracts/evidence-store.schema.json)) et `results/letters/<id>.txt` (le projet de courrier). Un exemple est dans [results/example-decision.json](results/example-decision.json). `node scripts/check.mjs` lance le lint (ruff, ESLint), la verification des types, les tests (pytest et `node --test`) et la compilation de l'ecran. Le hook `.githooks/pre-commit` ajoute un controle des secrets (gitleaks) puis ce meme script a chaque commit.

### Resultats sur les quatre cas synthetiques

| Cas | Decision | Routage | Risque de fraude | Citations principales |
| --- | --- | --- | --- | --- |
| `CLM-SYN-001` | `covered`, 1550 EUR (devis 1850 moins franchise 300) | automatique | faible | C-01, C-05 |
| `CLM-SYN-002` | `undetermined`, aucune image ne montre de dommage et aucun devis | revue humaine | inconnu | C-03 |
| `CLM-SYN-003` | `undetermined`, montant declare 5,3 fois le devis, devis date avant le sinistre | revue fraude | eleve (1,0) | C-01, C-04 |
| `CLM-SYN-004` | `not_covered`, panne mecanique exclue | automatique | faible | C-02 |

Les quatre cas correspondent a `expected-results.json`. Le test [tests/test_synthetic_cases.py](tests/test_synthetic_cases.py) le verifie a chaque controle.

### Comment la chaine decide

1. **Validation** (`validate.py`) : chaque piece jointe est verifiee avant lecture. Fichier absent, type non pris en charge, chemin hors du dossier `data/` ou police inconnue donnent `invalid_input` ; fichier vide ou binaire donne `low_quality`. Le dossier part en revue humaine, sans plantage.
2. **Extraction** (`extract.py`) : formulaire, conditions de la police, devis (montant, date, zone) et legendes des images SVG deviennent des preuves `ev-...`.
3. **Controles** (`consistency.py`, `fraud.py`) : trois contradictions nommees, chacune liee a ses preuves. Le score est une somme de poids fixes plafonnee a 1 : 0,6 pour un montant declare superieur a 1,5 fois le devis, 0,6 pour un devis date avant le sinistre (deux impossibilites documentaires, chacune suffit a saisir l'equipe fraude), 0,3 pour une zone abimee que le devis ne nomme pas (plus faible : seule, elle reste en revue humaine). A partir de 0,6 : revue fraude ; en dessous, avec au moins un signal : revue humaine. La comparaison des zones tient compte des synonymes courants (portiere et porte, pare-chocs et bouclier, hayon et coffre, aile et garde-boue, droit et droite), sans jamais confondre deux cotes, deux positions ou deux pieces.
4. **Schema** : l'EvidenceStore est valide contre le schema officiel ; un echec donne `extraction_failed`.
5. **Arbitre** (`arbiter.py`) : il ne recoit que l'EvidenceStore valide, jamais les fichiers bruts. Un test supprime les fichiers et interdit toute lecture disque pendant la decision.
6. **Verification des citations** (`citations.py`) : un `evidence_id` ou une clause inconnus rejettent la decision (`citation_invalid`) et le dossier part en revue humaine.
7. **Seuil de confiance** : l'arbitre ne decide jamais automatiquement si une preuve citee a une confiance inferieure a 0,7. La decision proposee est conservee et un humain la confirme.

L'ordre des etapes est fixe dans le code (`pipeline.py`) ; aucun modele ne choisit les controles.

**Fraude et faux positifs** : un score n'est jamais une preuve. Il ne fait qu'orienter : a partir de 0,6, revue fraude ; en dessous, avec au moins un signal, revue humaine. Aucun dossier n'est refuse a cause d'un score. Sur le jeu de test, la revue fraude n'a aucun faux positif (precision 100 %), mais deux dossiers honnetes ont declenche le signal de zone parce que le devis nommait la piece autrement : ils sont partis en revue humaine, sans accusation. C'est le cout accepte d'un humain dans la boucle.

**Choix assume** : les controles de fraude ne tournent que pour les dossiers que le contrat pourrait payer. Un refus fonde sur le seul contrat (exclusion C-02, sinistre hors periode) n'utilise aucune piece contestee et ne recoit donc pas de score de fraude.

### Verifier la tracabilite

Les cinq verifications du guide d'evaluation, sur n'importe quel dossier :

1. Les preuves citees sont dans `citations` de `results/<id>.json`.
2. Chaque identifiant existe dans `results/<id>.evidence.json` ; `citations.py` rejette sinon la decision (`citation_invalid`), et la perturbation `invented_citation` le prouve.
3. Le texte de chaque preuve (`claim`, `attributes`) est affiche a cote de la decision dans l'ecran de revue.
4. L'arbitre est aveugle : `tests/test_arbiter.py::test_arbiter_decides_with_the_raw_files_gone` supprime les pieces et interdit toute lecture de fichier pendant la decision.
5. Les clauses citees existent dans `data/synthetic-dataset/contracts/` ; l'ecran affiche leur texte, et une clause inconnue rejette la decision.

### Ecran de revue (couche 3)

Prerequis : Node.js 20 ou plus.

```bash
npm --prefix web ci
npm --prefix web run dev     # puis ouvrir http://localhost:3000
```

L'ecran suit la disposition des consoles de gestion de sinistres et de fraude : une file a gauche (vues A traiter, Automatiques, Tous, recherche par numero, jauge de risque par dossier), le dossier au centre, le risque et la decision a droite. En tete du dossier, une action recommandee unique, derivee de la decision machine sans jamais la changer (par exemple : verifier les 2 points signales, demander les pieces manquantes, aucune action). Le detail est range en onglets : Synthese (decision proposee, montant, confiance, explication, points a verifier), Preuves (source, contenu, confiance, methode de lecture), Contrat (texte des clauses citees), Courrier et Historique. Le panneau de droite montre le score sur une jauge avec le seuil de 0,60, les signaux, et rappelle qu'un score ne prouve rien. Un fichier de resultat invalide est signale dans la file et n'est pas affiche.

Sur un dossier en revue humaine ou en revue fraude, le relecteur choisit couvert, non couvert ou demande de pieces, avec une note obligatoire. L'action est ajoutee a `results/review-log.jsonl` (date, note, et reference de la decision machine avec son empreinte SHA-256). La decision proposee par la machine n'est jamais modifiee ; un dossier decide automatiquement n'offre aucune action. Le journal reste local et n'est pas versionne.

Chaque dossier recoit aussi un projet de courrier en francais (`results/letters/<id>.txt`), affiche dans le detail. Il est construit a partir de la decision et des seules preuves citees, et doit etre relu par un gestionnaire avant envoi. Un dossier en revue recoit un courrier neutre : aucun signal ni score n'y est mentionne.

La page **Mesures** (http://localhost:3000/mesures) presente les resultats de `results/metrics.json` et `results/perturbations.json` : choix du jeu (dev, test v1 ou holdout ; holdout par defaut) et du mode, exactitudes, decisions automatiques erronees, taux de revue, precision et rappel de la revue fraude, latence, matrices de confusion, comparaison des quatre modes, dossiers mal routes et perturbations.

### Modeles locaux optionnels (couche 2)

Les deux options utilisent [Ollama](https://ollama.com) en local ; aucune donnee ne quitte la machine et le cout d'API est nul. Sans Ollama, la chaine fonctionne a base de regles.

```bash
ollama pull qwen2.5vl:7b    # vision, environ 6 Go
ollama pull llama3.1:8b     # lecture de devis, environ 5 Go
uv run vericlaim run data/synthetic-dataset/claims.json --out results --vision --llm
```

- **`--vision`** (`vision.py`) : chaque photo est rendue en PNG et jugee par `qwen2.5vl:7b`. La legende du fichier reste une seconde lecture independante : si les deux divergent sur la presence d'un dommage, la photo est jugee incertaine et le dossier part en revue humaine. Modele indisponible ou reponse hors format : la legende est utilisee et l'erreur est notee dans la preuve.
- **`--llm`** (`llm.py`) : `llama3.1:8b` lit les devis rediges en texte libre que les regles ne savent pas lire. Quatre garde-fous : il n'est interroge que pour les champs manquants ; sa reponse doit respecter un schema JSON ; chaque valeur doit figurer dans le document ; ses lectures ont une confiance de 0,6, donc un humain confirme toujours.

Le modele decrit une image ou lit un champ. Il ne decide jamais de la couverture, du routage ni des controles a executer.

### Mesures

```bash
uv run python eval/generate.py --seed dev      # 30 dossiers etiquetes, jeu de reglage
uv run python eval/evaluate.py --split dev [--vision] [--llm]
uv run python eval/perturb.py                  # 7 perturbations
```

Les etiquettes viennent du scenario genere (ce qui s'est vraiment passe), pas des regles. Trois jeux de 30 dossiers, chacun avec sa graine :

- `dev` : jeu de reglage. Ses chiffres sont optimistes.
- `test` (v1) : genere et mesure une seule fois a la fin de la couche 2, garde tel quel. Il a revele deux defauts, corriges ensuite sur `dev` uniquement : une fraude a une seule contradiction partait en revue humaine (poids 0,45, sous le seuil de 0,6), et un devis qui nomme la piece autrement (porte pour portiere) etait signale.
- `holdout` : graine jamais utilisee, genere apres cette correction et mesure une seule fois, sans reglage ensuite. C'est le chiffre qui fait foi pour le code actuel.

Resultats complets : [results/metrics.md](results/metrics.md).

```bash
uv run python eval/generate.py --seed holdout
uv run python eval/evaluate.py --split holdout [--vision] [--llm]
```

| Jeu `holdout` (30 dossiers, non vu) | Regles | + LLM | + vision | + vision + LLM |
| --- | --- | --- | --- | --- |
| Exactitude des decisions | 86,7 % | 100 % | 86,7 % | 100 % |
| Exactitude du routage | 76,7 % | 86,7 % | 76,7 % | 86,7 % |
| Decisions automatiques / erronees | 14 / 0 | 14 / 0 | 14 / 0 | 14 / 0 |
| Citations invalides | 0 % | 0 % | 0 % | 0 % |
| Revue fraude : precision / rappel | 100 % / 57,1 % | 100 % / 100 % | 100 % / 57,1 % | 100 % / 100 % |
| Latence moyenne / p95 | 34 ms / 105 ms | 1,5 s / 4,7 s | 4,7 s / 5,7 s | 15,6 s / 39,4 s |

Pour comparaison, le jeu `test` v1 avec le code de l'epoque : decisions 83,3 % (regles) et 93,3 % (avec LLM), routage 70 %, rappel fraude 42,9 %, precision 100 %, aucune decision automatique erronee.

En mode regles seul, les fraudes manquees sont des devis rediges en texte libre que les regles ne savent pas lire : sans montant, le dossier part en revue humaine. Avec le LLM, les 4 erreurs de routage restantes sont toutes des devis lus par le modele : le montant est juste, mais une lecture par le modele est toujours confirmee par un humain (confiance 0,6, sous le seuil de 0,7). C'est un choix de securite, pas un defaut a corriger.

Les erreurs par etape (validation, extraction, schema, arbitre, citations) sont comptees dans [results/metrics.md](results/metrics.md) : sur le jeu holdout, aucune erreur de validation, d'extraction ni de citation ; 16 dossiers sont envoyes a un humain par l'arbitre.

Aucune decision automatique erronee sur les 360 passages (dev, test v1 et holdout, quatre modes chacun) : toutes les erreurs envoient un dossier vers un humain. Les 7 perturbations (fichier absent, date modifiee, fichier illisible, citation inventee, instructions cachees dans un devis, y compris lues par un modele qui leur obeit) finissent toutes dans l'etat attendu.

### Limites actuelles

- Les photos generees sont des dessins avec une zone rouge : la vision y voit le dommage 27 fois sur 27, mais cela ne mesure pas des photos reelles (VehiDE non utilise). Elle nomme la piece abimee dans 9 cas sur 27 seulement ; la zone vient donc de la legende.
- Faux positifs possibles : un devis date avant le sinistre suffit desormais a saisir l'equipe fraude. Une simple erreur de saisie de date y enverra donc un dossier honnete. Le score oriente le dossier, il ne prouve rien (clause C-04) : c'est un gestionnaire qui tranche. Sur les jeux generes, aucun dossier honnete n'a atteint le seuil (precision 100 %), mais ces jeux ne contiennent pas d'erreurs de saisie.
- Les poids et la table de synonymes ont ete corriges apres le jeu test v1, sur le jeu dev. Le jeu holdout mesure le resultat, mais il sort du meme generateur : de vrais devis peuvent nommer les pieces autrement.
- La confiance annoncee par le modele de vision est mal calibree (souvent 0,5 quand il a raison) ; c'est l'accord avec la legende qui la releve.
- Les deux modeles se partagent 8 Go de memoire graphique : avec les deux options, la latence monte a 15 s en moyenne (39 s au p95). Le premier appel charge le modele (environ 3 minutes).
- Non mesure : photos reelles, devis PDF scannes, audio, et fraudes plus subtiles que les trois contradictions codees. Les perturbations portent sur deux dossiers seulement.

### Questions de soutenance

- **Deterministe ou probabiliste ?** Validation, extraction par regles, controles, score, arbitre et verification des citations sont deterministes. Seules les lectures optionnelles (vision, LLM) sont probabilistes ; elles produisent des preuves, jamais une decision.
- **Comment l'arbitre est-il empeche de lire une piece brute ?** Il ne recoit que l'objet EvidenceStore valide, sans chemin de fichier ; un test le fait decider pieces supprimees et lecture disque interdite.
- **Comment une citation inventee est-elle detectee ?** Chaque citation est comparee aux preuves et aux clauses existantes ; une seule inconnue rejette la decision et envoie le dossier a un humain.
- **Quels cas vont obligatoirement a un humain ?** Piece manquante, illisible ou invalide ; preuves insuffisantes ; au moins un signal de fraude ; preuve citee de confiance inferieure a 0,7 (dont toute lecture par le modele de langage, et toute photo dont la vision contredit la legende) ; sortie rejetee par le schema ou par la verification des citations.
- **Qu'avez-vous mesure, et que reste-t-il ?** Voir [Mesures](#mesures) et la liste ci-dessus.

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