# Carte de zone · préparation HD pendant le retour

26 novembre 2026. BG2EE 2.7.3.0, OpenGL, EEex à 60 images/s, zone de jour, transition active. Copie privée, processus neuf par passage, cache Windows conservé, même DLL libdeflate et même INI. Alias BIF pour le sol d’origine. A arrête la file à Échap. B poursuit jusqu’à la fin du zoom de retour. Une page HD absente au plus par rappel, sans préchargement intégral.

## AR1000 · fermeture rapide

Sauvegarde `000000034-gouvernement`. Clic → Échap en 71 à 91 ms. Ordre A sud-est, B sud-est, B nord-ouest, A nord-ouest. L’ouverture culmine à 18,1–24,1 ms dans les quatre passages.

| Destination | Pic au retour A → B | Pages dessinées au retour et absentes avant la HD A → B | Échap → terrain stabilisé A → B |
|---|---:|---:|---:|
| Sud-est | 91,06 → 32,60 ms | 19 → 0 | 461,16 → 398,06 ms |
| Nord-ouest | 69,88 → 34,12 ms | 15 → 0 | 449,91 → 374,11 ms |

Même cadre de retour pour A et B. Dans la région de terrain comparée, les 43 292 pixels stables par destination diffèrent d’au plus 3 niveaux de vert entre A et B. [Mesures AR1000](ar1000.csv)

## AR0700 · deux destinations avec brouillard

Sauvegarde `000000040-test2`. Sur la capture 1 200 × 642, clics `(750,380)` puis `(337,149)`, espacés de 396 à 409 ms. Échap environ 71 ms après le second clic. Le moteur vise successivement `(3578,2057)` et `(768,487)` en unités monde. Le cadre final est `253/104/419/193` dans les pilotes et les références. Dans B, la file prend en charge le second cadrage pendant le retour.

| Variante | Passages | Pic à l’ouverture | Pic au retour | Pages dessinées au retour et absentes avant la HD |
|---|---:|---:|---:|---:|
| A · arrêt à Échap | 2 | 23,75–24,50 ms | 50,52–52,59 ms | 11 |
| B · poursuite pendant le retour | 2 | 18,33–18,59 ms | 31,50–35,21 ms | 0 |
| HD continu | 1 | 90,74 ms | 33,15 ms | |
| Sol d’origine continu | 1 | 18,42 ms | 32,38 ms | |

La première capture stabilisée HD de B arrive 379 à 397 ms après Échap et concorde avec le témoin HD sur les 817 pixels discriminants. Au même cadrage, l’image vanilla est encore observée 12 à 24 ms avant cette première capture HD. La capture mesure l’apparition du terrain. L’instant de reprise du contrôle joueur reste à mesurer. [Mesures AR0700](ar0700.json)

Les quatre passages B respectent la cible de 55 ms sur les deux transitions. Qualification limitée aux deux sauvegardes de jour sur ce poste avec zoom actif. Les empreintes de huit fichiers du jeu et du profil principaux concordent avant et après le lot.

## Rejouer sur le poste

Banc privé `.tmp/map-opening-vanilla-20261126-v1/`. Captures, traces de bascule et journaux renderer sous `captures/`, lots `20261126_102027` et `20261126_102425`. L’ouverture et le retour sont mesurés par le maximum entre présentations des fenêtres de cinq secondes qui couvrent chaque transition. Le temps de stabilisation vient des captures.

- AR1000. `quickreturn_trial.py <id> AR1000 dual on --pan` pour A, `closing_trial.py` avec les mêmes arguments pour B. Mettre `north` dans l’identifiant pour le nord-ouest. [Analyse AR1000](../map-opening-preload-20261126-v1/mesurer.py)
- AR0700. `recenter_ar0700.py <id> map|return|hd|vanilla`. `verify_recenter.py <captures> <id_hd> <id_vanilla> <id_A> <id_B> …` compare les captures à cadrage identique.
