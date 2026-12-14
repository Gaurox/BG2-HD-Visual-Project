# RIFE 30 FPS · guerrière humaine équipée `0x6110`

- Sources xBR ×2 + Q3M K6 du [lot Character de décembre](../../../output/characters-xbr-gpu-q3m-cpu-20261207-v1/README.md).
  628 BAM monde, 175 079 poses natives. 92 BAM corps/armures, 166 armes principales, 72 armes secondaires,
  60 boucliers et 238 casques. Portée issue du masque humain/guerrier de l'[inventaire des objets](../../../sprite/families/playable-characters/6110-human-female-fighter/research/palette-q3m-p3-20261001-v3-full-6110/scope.json).
  28 BAM hors équipement humain (`WQNH6*`, `WQNZW*`) et mannequin d'inventaire hors périmètre.
- **Marche sans équipement `CHFB1G11` validée par l'utilisateur avec deux palettes.**
  Steam dev `484FF03A…`, journal du 2026-12-14 à 21:38:45.963, cycle 0, slot 1, frame RIFE 847.
  Le journal enregistre la première intercalée par animation. [Planche de marche](../../../.work/chfb1g11-rife-6110-20261214-v1/candidate-rife/planche-deux-palettes.png).
- **Candidat complet hors jeu** `1A4D001D4B363AF5C9A9FC5EC33A726E6192CA07EF3C948696857F38FC20ED4E`.
  Les 627 nouvelles routes sont privées à `0x6110`. La marche validée et les autres routes sont identiques au parent.
  Descripteurs natifs, plans compressés et cycles vérifiés octet par octet. Steam dev conserve la marche déjà installée.

| Couches | BAM | Nouvelles images stockées* | Slots intercalés* | Temps |
|---|---:|---:|---:|---:|
| Corps et armures, marche incluse | 92 | 11 946 | 17 241 | 68,3 s + 15,66 s |
| Armes principales et secondaires | 238 | 59 734 | 63 796 | 160,5 s |
| Boucliers | 60 | 18 894 | 20 722 | 44,1 s |
| Casques | 238 | 46 584 | 67 591 | 272,0 s |
| **Total** | **628** | **137 158** | **169 350** | **562,34 s** |

- *Une intercalée stockée peut servir à plusieurs slots. Temps des couches = somme des reçus BAM.
  Total mural = 546,68 s (627 BAM jusqu'à écriture des feuilles V10) + 15,66 s de marche.
  Assemblage et vérification des routes/feuilles : 7,19 s séparées. Compilation des trois nouveaux
  moteurs TensorRT : 104,24 s séparées, moteur 256 × 256 issu du pilote de marche.
- 119 395 calculs GPU, 42 082 réemplois entre ressources. Les 27 847 transitions à silhouette
  entièrement perdue ou hors cadre restent au natif, principalement sur les armes (23 360).
  Les poses identiques et emplacements vides restent également natifs.
- Audit des couches sur 124 slots documentés : marche en plates 38/40 entièrement intercalés,
  attaque épée/bouclier 9/42 et deux armes 1/42. En attaque, 68 slots mêlent des couches intercalées
  et natives sur les deux échantillons. La planche montre des lames partiellement effacées sur
  certains coups rapides. Le rendu équipé reste à valider en jeu.
- Compatibilité : `WQNFSG1` et `WQNFSOG1` dépassent les 128 Mio d'indices logiques par shard
  (143,8 et 169,3 Mio). La DLL candidate relève à 192 Mio le plafond logique des feuilles
  compactes V7 Character en lecture paresseuse. Limites de fichier, de frame et de cache préservées.
  Le candidat complet requiert cette DLL, SHA-256
  `710490EB01248C895F7FADAEE7EC5321881C058683D02A36BC38AD03862556E0`.
- **Sonde native avec le nouveau plafond** : 355 428 slots natifs et 169 350 intercalées validés
  en 17,76 s, y compris les deux grandes feuilles. `iee_tests.exe` passé.
  [Sonde complète](../../../.work/character-rife-6110-complet-20261214-v1/assembled/probe-extended-budget.log) ·
  [tests natifs](../../../.work/character-rife-6110-complet-20261214-v1/runtime/iee-tests.log).

## Estimation de la série jouable

78 IDs, 4 510 BAM distincts du lot Character monde. Catalogue partagé compté une seule fois.
Inventaire brut avant déduplication RGB et exclusions de production : 920 512 paires d'indices
potentielles contre 163 761 pour `0x6110` (×5,62). Surfaces d'entrée carrées pondérées par paire :
29,34 contre 4,93 gigapixels (×5,96). En appliquant les deux ratios au débit mesuré, prévoir
**53 à 56 min au total, dont 43 à 46 min supplémentaires** sur la même RTX 5090, moteurs compilés.
Estimation de génération hors assemblage et QA. Le taux de doublons et les proportions de couches
varient selon les familles.

## Fichiers

- [Recette exécutable](../../../pipeline/recipes/character-rife-6110-20261214-v1/README.md) ·
  [rapport de production par couche](../../../.work/character-rife-6110-complet-20261214-v1/assembled/report.json) ·
  [inventaire global](../../../.work/character-rife-6110-complet-20261214-v1/inventory.json).
- [Planche équipée REF/LATIN1](../../../.work/character-rife-6110-complet-20261214-v1/planche-equipements.png) ·
  [audit des 124 slots](../../../.work/character-rife-6110-complet-20261214-v1/audit-equipements.json).
- Rapports individuels : `.work/character-rife-6110-complet-20261214-v1/per-shard/*.json`.
