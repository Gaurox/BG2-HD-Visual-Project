# Carte de zone · préparation CPU des pages du retour HD

AR1000 de jour, sauvegarde `000000034-gouvernement`, clic sud-est puis Échap rapide. Limite EEex à 30 images/s et affinité du jeu `16/17` sur l’i7-13700KF. Même copie privée, cache Windows conservé, alias BIF en carte, budget Lua de 8 ms pendant le zoom, bascule HD à la fin du zoom. DLL `B72D586D115BF7D312C6F9BA75A5B6C8F8B1331C587A3FEB350FA9384E969148`, libdeflate natif actif. Le préchargeur GPU natif est désactivé sur les trois variantes. [Référence du pilote à 30 images/s](../map-opening-pilot-30fps-20261126-v1/README.md)

| Variante | Différence |
|---|---|
| `native` | Décompression libdeflate lors de `CResPVR::Demand`. |
| `prepared` | Worker libdeflate actif dès l’entrée, 19 pages du retour sud-est connues à l’avance, dans l’ordre du premier dessin HD. |
| `ordered` | Mêmes 19 pages dans l’ordre des demandes de la file Lua. |

Les plans V2 ciblent le WED privé `OVERLAYS AR1000 YFBK9U ZV1000 - -`. Chaque copie privée a les octets du PVRZ installé et l’index vérifie le CRC des octets zlib. Le worker prépare jusqu’à 64 Mio. Lors de la consommation, le renderer relit le flux natif, vérifie le CRC, copie les blocs décodés et conserve l’envoi OpenGL natif. L’essai réserve le cadrage à l’avance pour isoler ce chemin de consommation. Le déclenchement dynamique au clic reste à qualifier. [Lecture worker](../../../engine/InfinityEngine-Enhancer/source-patchee/src/iee/map_page_prepare.cpp#L65) · [Validation et copie](../../../engine/InfinityEngine-Enhancer/source-patchee/src/iee/hooks.cpp#L5586)

## Mesures

Les compteurs cumulés sont relevés entre le dernier rapport avant la sélection et le premier après la réouverture. Le pic est le maximum entre présentations des fenêtres couvrant le retour. Le délai HD vient de captures au même cadrage.

| Variante | Essais | Pic au retour | Échap → HD stabilisée | Temps cumulé dans `Demand` | Temps d’inflate libdeflate dans `Demand` | Copies du worker consommées |
|---|---:|---:|---:|---:|---:|---:|
| `native` | 2 | 83,57–84,54 ms | 474–487 ms | 154–157 ms | 111–112 ms | 0 |
| `prepared` | 2 | 80,55–107,41 ms | 460–481 ms | 97–170 ms | 31–32 ms | 15 |
| `ordered` | 2 | 69,69–75,18 ms | 442–460 ms | 83–94 ms | 10–11 ms | 19 |

Ordre `native → prepared → prepared → native → ordered → ordered`. Calage préalable `prepared` conservé dans le CSV, pic de 149,89 ms et 15 copies consommées. Les 21 matérialisations du créneau lisent chaque fois 27 791 338 octets via le chemin natif, avec cache Windows conservé. `ordered` ajoute 6,4–6,5 ms de CRC et 21,3–22,3 ms de copie dans le fil de rendu. Aucun rejet de page préparée. Les 43 292 pixels stables de la région comparée concordent à cadrage final. Les empreintes de huit fichiers principaux concordent avant et après le lot. [Mesures](ar1000.csv)

**Décision.** Retenir l’ordre des demandes pour le prochain prototype. Le déport de la décompression réduit le travail cumulé, avec encore 11 à 12 pages absentes au premier dessin HD et un pic au-dessus de 55 ms. L’essai suivant devra horodater séparément la disponibilité CPU et la résidence GPU sur chaque présentation, puis mesurer l’admission des pages prêtes après présentation avec un budget adapté à la cadence. Le PC cible avec iGPU, 8 Gio et stockage froid reste à qualifier.

## Rejouer sur le poste

Banc privé `.tmp/map-opening-vanilla-20261126-v1/`. `return_worker.py <id> native|prepared|ordered` reconstruit l’index à partir du retour sud-est `pre_close_30e_budget_south_20261126_104645`. `verify_worker.py <captures> <id> …` joint captures et compteurs. [Index dans l’ordre du dessin](ordre-dessin.index) · [Index dans l’ordre des demandes](ordre-demandes.index)
