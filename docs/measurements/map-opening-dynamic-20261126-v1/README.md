# Carte de zone · préparation au clic et envoi après présentation

Prototype privé AR1000 jour. Sauvegarde Gouvernement, alias BIF en carte, zoom natif, EEex à 30 images/s. Le seul processus du jeu est limité aux cœurs logiques `16/17` de l’i7-13700KF. Cache Windows conservé. La DLL est compilée dans `.tmp/map-opening-dynamic-20261126-v1/`, depuis une copie des sources moteur. Les tests natifs passent depuis le dossier moteur avec ses assets de référence. [Point de départ](../map-opening-worker-20261126-v1/README.md)

## Sélection et durée de vie

- La sonde EEex confirme `CScreenWorld.m_ptOriginalView` à `0xBE8` et `m_rOriginalViewPort` à `0xBD8` sur le build testé. Le prototype lit le cadrage actif après présentation et valide le contexte AR1000/EEex. La grille WED/TIS de 80 × 60 couvre 35 pages vérifiées sur les deux destinations expérimentales.
- Le worker réserve au plus 64 Mio et change de génération lors d’un changement de sélection. Le fil de rendu soumet seulement les pages prêtes. Il contrôle l’identité WED/TIS/PVRZ, la résidence native, la conservation du cache et l’état OpenGL.
- `dynamic` reprend la politique historique, une page par présentation sous 8 ms avec intervalle précédent ≤35,33 ms. `adaptive` admet jusqu’à deux pages par présentation dans le même budget souple avec intervalle précédent ≤45 ms. Une soumission native en cours reste indivisible.
- La révision `6C50A281…` conserve les copies CPU pendant trois présentations après la fin du zoom. Le premier dessin HD peut consommer ces pages par `Demand`. La révision `B71ADDAE…` réduit aussi l’estimation après un appel lent de 35 % par présentation stable, jusqu’à retrouver une possibilité d’envoi. La durée du zoom reste native.

## Mesures

`cpuReady` désigne les pages décodées et réservables au début du traitement observé. `gpuResident` désigne les pages déjà en mémoire GPU, `submitted` les envois validés sur cette présentation. Les masques suivent l’ordre des liaisons. Pic mesuré dans les fenêtres de présentations couvrant la fermeture, terrain HD stabilisé mesuré sur les captures.

| Passage, retour sud-est | Pic au retour | Échap → HD stabilisée | Envois anticipés natifs | Copies du worker utilisées au premier dessin HD |
|---|---:|---:|---:|---:|
| Calage `dynamic`, 1 page et seuil historique | 117,14 ms | 525,56 ms | 3 | 0 |
| Témoin Lua, DLL `B50EE912…` | 99,10 ms | 482,96 ms | | |
| `adaptive` initial, DLL `B50EE912…` | 88,97 ms | 484,22 ms | 8 | 0 |
| Témoin Lua, DLL `6C50A281…` | 118,19 ms | 516,57 ms | | |
| `adaptive` avec conservation des copies, DLL `6C50A281…` | 81,48 ms | 480,15 ms | 7 | 12 |

Le calage a identifié deux causes. L’admission historique saute les intervalles de 36–41 ms malgré des pages CPU prêtes. La fin du zoom est observée après la dernière image vanilla, avant le dessin HD suivant. Libérer la file sur ce signal force ce dessin à redécompresser ses pages. La conservation des copies a donné 12 succès de `Demand` sur 12 pages encore absentes du GPU dans le passage sud-est corrigé. Aucune page rejetée. Le pic reste au-dessus de 55 ms.

## Deux clics éloignés

Nord-ouest `(1582,482)` puis sud-est `(3709,1972)`, espacés d’environ 400 ms, puis Échap. Les masques changent de `7FFF80000` en génération 23 à `7FFFF` en génération 27. Les deux passages retrouvent le cadre sud-est et les 43 292 pixels stables du témoin.

| Révision | Envois anticipés sur le dernier cadre | Pic au retour | Échap → HD stabilisée |
|---|---:|---:|---:|
| `6C50A281…` | 1 | 184,69 ms | 609 ms |
| `B71ADDAE…` | 2 | 342,75 ms | 741 ms |

Dans le premier passage, un envoi de 14,92 ms fixe une estimation trop haute pour le budget, puis aucun envoi ne reprend. Dans le second, les envois reprennent après un appel de 29,32 ms et quatre présentations stables. Un second appel prend 30,48 ms. La fenêtre contient déjà 56–71 ms avant le premier envoi du cadrage sud-est. Le même processus avait décroché pendant l’ouverture, avant la préparation du retour. Dans le dernier créneau de compteurs, `Demand` cumule 464,22 ms pour 21 matérialisations, dont 15,55 ms dans les appels d’envoi compressé et 15,63 ms dans libdeflate natif. Ces totaux n’isolent pas le coût de chaque ouverture/lecture ou attente. Le budget d’admission ne borne pas la durée d’un appel natif déjà parti.

**Décision.** Conserver la sélection au clic et la durée de vie des copies comme prototype. Le scénario à deux clics reste au-dessus de la cible. Attribuer par image le coût natif restant avant d’augmenter le nombre d’envois. Le jeu principal est vérifié sur huit empreintes avant/après. La qualification iGPU, 8 Gio et stockage froid reste ouverte. [Mesures](ar1000.csv) · [Détail par présentation](par-presentation.csv) · [Ordre des bits et liaisons](return-target.bindings)

## Rejouer sur le poste

Banc `.tmp/map-opening-vanilla-20261126-v1/`. `return_dynamic.py --data` génère les liaisons et la grille à partir des TIS/WED relevés. `return_dynamic.py <id> native|dynamic|adaptive [--double-click]` utilise la DLL privée. `verify_dynamic.py <captures> <sortie> <id> …` joint captures, entrées et masques par présentation. Le patch s’applique à la copie de travail du moteur. La grille est générée par le banc. [Patch du prototype](prototype.patch)
