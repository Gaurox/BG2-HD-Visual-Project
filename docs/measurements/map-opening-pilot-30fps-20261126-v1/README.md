# Carte de zone · retour HD à 30 images/s

AR1000 de jour, sauvegarde `000000034-gouvernement`, même copie privée et même renderer libdeflate que le [lot à 60 images/s](../map-opening-pilot-20261126-v2/README.md). Limiteur EEex à 30, transition active, un processus par passage, cache Windows conservé. Même destination et fermeture environ 70–95 ms après le clic. Le pic est le maximum entre présentations des fenêtres qui couvrent le retour. Le délai jusqu’au terrain HD vient des captures appariées, indépendamment de la reprise du contrôle joueur.

| Variante | Préparation |
|---|---|
| `single` | Une page HD absente par rappel, jusqu’à la fin du zoom. |
| `budget` | Jusqu’à deux pages par rappel. Admission de la seconde si le coût écoulé et le pire appel observé tiennent dans 8 ms. La première demande peut dépasser ce budget. |
| `hold` | Même préparation que `budget`. Après le zoom, le sol vanilla reste affiché le temps de finir la file, jusqu’au premier rappel après 300 ms au maximum. Annulation de cette attente lors d’un déplacement de caméra observé. |

## Poste complet

| Destination | Pic au retour `single` → `budget` | Pages dessinées au retour et absentes avant la HD |
|---|---:|---:|
| Sud-est | 44,35 → 49,77 ms | 9 → 10 |
| Nord-ouest | 49,87 → 37,18 ms | 5 → 4 |

Quatre passages. Le résultat varie selon la destination. Le seul budget de 8 ms laisse encore des demandes groupées sur la première image HD.

## Charge CPU contrainte

Seul `BaldurReal.exe` utilise les processeurs logiques 16 et 17, deux cœurs efficaces de l’i7-13700KF. Le poste conserve la RTX 5090, ses 64 Gio de RAM et le même stockage. Les résultats caractérisent cette réduction de capacité CPU. iGPU, 8 Gio et accès disque froid restent à mesurer sur le matériel cible.

| Destination | Passages `budget` / `hold` | Pic au retour | Pages dessinées au retour et absentes avant la HD | Échap → HD stabilisée |
|---|---:|---:|---:|---:|
| Sud-est | 2 / 2 | 75,76–105,03 → 65,39–75,62 ms | 11–12 → 1 | 473–478 → 768–773 ms |
| Nord-ouest | 1 / 1 | 56,19 → 52,75 ms | 5 → 0 | 466 → 679 ms |

L’ouverture reste sous 45 ms dans les dix passages. Au sud-est, `hold` atteint sa limite dans les deux essais (329–333 ms observées). Au nord-ouest, la file est épuisée après 237 ms. Après stabilisation, les pixels stables de la région comparée concordent avec la référence HD de chaque destination. Le déplacement pendant l’attente reste à vérifier en jeu. Les empreintes de huit fichiers de l’installation et du profil principaux concordent avant et après le lot. [Mesures par passage](ar1000.csv)

**Décision.** Conserver la bascule vanilla et la préparation ciblée pendant le zoom. Garder `hold` comme variante de mesure. Le délai HD augmente de 213 à 300 ms et le sud-est dépasse encore la cible de 55 ms. Un appel de préparation atteint 8,8 ms côté rendu dans les passages contraints. Le prochain essai isolera la lecture et la décompression dans le worker existant, avec soumission des pages prêtes après présentation et invalidation au changement de destination. Les chemins existants savent réserver une page prête et contrôler sa génération. Leur sélection actuelle repose sur des listes prédéfinies. [Préparation CPU](../../../engine/InfinityEngine-Enhancer/source-patchee/src/iee/map_page_prepare.cpp#L360) · [Soumission après présentation](../../../engine/InfinityEngine-Enhancer/source-patchee/src/iee/map_page_preload.cpp#L213)

## Rejouer sur le poste

Banc privé `.tmp/map-opening-vanilla-20261126-v1/`. `return_30fps.py <id> single|budget|hold [--efficiency-cores]`. Mettre `north` dans l’identifiant pour le nord-ouest. `verify_30fps.py <captures> <id> …` joint les compteurs renderer et la comparaison visuelle à cadrage identique.
