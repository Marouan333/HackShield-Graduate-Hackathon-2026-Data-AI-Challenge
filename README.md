# VeriClaim Hackathon

## Notre prototype

VeriClaim transforme un dossier de sinistre automobile en decision tracable. Chaque conclusion cite les preuves (`evidence_id`) et les clauses du contrat sur lesquelles elle repose. Un dossier incomplet, contradictoire ou illisible part en revue humaine ; un score de fraude n'est jamais presente comme une preuve.

Etat : couche 1 terminee (chaine hors ligne, a base de regles, sans modele de langage). Les couches 2 (vision et mesures) et 3 (ecran de revue) sont decrites dans [docs/spec.md](docs/spec.md) et [docs/plan.md](docs/plan.md).

### Installer et lancer

Prerequis : Python 3.11 ou plus avec [uv](https://docs.astral.sh/uv/), Node.js pour le script de controle.

```bash
uv sync
uv run vericlaim run data/synthetic-dataset/claims.json --out results
node scripts/check.mjs
```

La commande `run` ecrit, pour chaque dossier, `results/<id>.json` (la decision) et `results/<id>.evidence.json` (l'EvidenceStore valide contre [contracts/evidence-store.schema.json](contracts/evidence-store.schema.json)). Un exemple est dans [results/example-decision.json](results/example-decision.json). `node scripts/check.mjs` lance le lint, la compilation et les tests. Le hook `.githooks/pre-commit` ajoute un controle des secrets (gitleaks) puis ce meme script a chaque commit.

### Resultats sur les quatre cas synthetiques

| Cas | Decision | Routage | Risque de fraude | Citations principales |
| --- | --- | --- | --- | --- |
| `CLM-SYN-001` | `covered`, 1550 EUR (devis 1850 moins franchise 300) | automatique | faible | C-01, C-05 |
| `CLM-SYN-002` | `undetermined`, aucune image ne montre de dommage et aucun devis | revue humaine | inconnu | C-03 |
| `CLM-SYN-003` | `undetermined`, montant declare 5,3 fois le devis, devis date avant le sinistre | revue fraude | eleve (0,9) | C-01, C-04 |
| `CLM-SYN-004` | `not_covered`, panne mecanique exclue | automatique | faible | C-02 |

Les quatre cas correspondent a `expected-results.json`. Le test [tests/test_synthetic_cases.py](tests/test_synthetic_cases.py) le verifie a chaque controle.

### Comment la chaine decide

1. **Validation** (`validate.py`) : chaque piece jointe est verifiee avant lecture. Fichier absent, type non pris en charge, chemin hors du dossier `data/` ou police inconnue donnent `invalid_input` ; fichier vide ou binaire donne `low_quality`. Le dossier part en revue humaine, sans plantage.
2. **Extraction** (`extract.py`) : formulaire, conditions de la police, devis (montant, date, zone) et legendes des images SVG deviennent des preuves `ev-...`.
3. **Controles** (`consistency.py`, `fraud.py`) : trois contradictions nommees, chacune liee a ses preuves. Le score est une somme de poids fixes (0,45 ; 0,45 ; 0,3) plafonnee a 1. A partir de 0,6 : revue fraude ; en dessous, avec au moins un signal : revue humaine.
4. **Schema** : l'EvidenceStore est valide contre le schema officiel ; un echec donne `extraction_failed`.
5. **Arbitre** (`arbiter.py`) : il ne recoit que l'EvidenceStore valide, jamais les fichiers bruts. Un test supprime les fichiers et interdit toute lecture disque pendant la decision.
6. **Verification des citations** (`citations.py`) : un `evidence_id` ou une clause inconnus rejettent la decision (`citation_invalid`) et le dossier part en revue humaine.

L'ordre des etapes est fixe dans le code (`pipeline.py`) ; aucun modele ne choisit les controles.

**Choix assume** : les controles de fraude ne tournent que pour les dossiers que le contrat pourrait payer. Un refus fonde sur le seul contrat (exclusion C-02, sinistre hors periode) n'utilise aucune piece contestee et ne recoit donc pas de score de fraude.

### Limites actuelles

- Les images sont lues par leur legende SVG, pas par un modele de vision (prevu en couche 2).
- Le devis est un texte au format `Cle: valeur` ; un autre format ne produit aucune preuve, ce qui mene a une revue humaine.
- Seuils et poids fixes a la main sur quatre cas ; ils seront mesures sur un jeu genere en couche 2.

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
```

## Services optionnels

Une implementation locale est acceptable. Les services suivants sont facultatifs : un fournisseur LLM, Supabase pour la persistance et Langfuse pour la tracabilite. Les equipes doivent documenter leurs choix et les limites de leur prototype.

## Licence des donnees

Chaque equipe doit verifier la licence des jeux de donnees externes utilises et l'indiquer dans sa presentation. Le dossier `data/sample-claim` est synthetique et fourni uniquement pour la demonstration.