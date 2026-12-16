# Prochaine release · correctifs à intégrer

## Sprites 4200 · candidat Steam dev validé

- Base de projection · archive **r13 x2 splash**, `dist-local/0.1.0-beta.2/BG2HD-0.1.0-beta.2-windows-local-r13-area-animations-x2-splash.zip` dans `releases/BG2-HD-Upscale/`. Catalogue 4200 vérifié dans le ZIP · `A48EECFE22FBB358B296293058264867A2D74311C1AB2C5CCD8BF14D9421F204`.
- Catalogue candidat · `.work/clua-sprites-r13/ogre-9000-full-v1/CreatureSprites-XN.catalog`, SHA-256 `04EF48D57E2AE823A798B7DF60EE2CB95F0F6949FC60AD87982203298B16AB5E`, vérifié sur Steam dev. `catalog.json` et `steam-dev-installation.json` dans le même dossier.
- Configuration testée · DLL r13 `E93E164D8F913909C030C4A86E5EFD124B1B6E2C96C110D3E01D7D263044C45C`, filtre global `Box`, sprites HD et 30 i/s activés. Reprendre la DLL et les réglages du paquet parent.
- QA utilisateur Steam dev · [H02 à H18 validés](../../../sprite/QA_CLUA_R13.md), dont l’ogre de H16 après retest. Prochains lots H19–H20. H01 reste reporté pour des essais individuels.

| État Steam dev | Correctif acquis et source locale sous `.work/clua-sprites-r13/` | Catalogue de l’étape |
|---|---|---|
| Squelette et H06 validés | `character_old` · essai C d’abord sur le Combattant squelette `0x6403` (`skeleton-6403-full-v1`), puis sur les sept modèles `0x6400–0x6406` (`character-old-full-v1`). Feuilles partagées mutualisées. | `90A5FA23A40479FD` → `8DA34A823A602F85` |
| H02 validé | `monster_layered`, owner 8 · banshee `FIRMON01/0x2000`, ogre mage `IOGREMAG/0x2200` et cinq autres modèles. 63 feuilles corrigées. `monster-layered-full-v1`. | `116A076E6FFADE99` |
| H06 validé | `monster_old`, owner 7 · demi-ogre `OGRHAL01/0x7000`, ogrillon `OGRILL01/0x7001` et 44 autres modèles. 192 feuilles corrigées. `monster-old-full-v1`. | `D3036707418C4073` |
| H06 validé | Gardesinistre `BODFGT01/0x6405` et Autel de l’Ombre `SHALT01/0x6406` · remplacement HD rejeté en `Box` sur les feuilles V9/SDF. Routage vers 952 feuilles V7 x2 partagées déjà présentes, mêmes pixels, palettes et créneaux. `doom-guard-box-v1`. | `641931804E4AB7D1` |
| H16 validé | `monster_large`, owner 10 · ogre `OGRE01/0x9000`. Sept feuilles `MOGR*` corrigées pour toutes ses animations. Sonde · 856 créneaux, 543 intermédiaires. `ogre-9000-full-v1`. | `04EF48D57E2AE823` |

Le correctif C recale les poses HD natives pour produire les images intermédiaires. Si le recalage risque de perdre des pixels, le moteur reprend la pose HD native. [Recette des familles Monster](../../../pipeline/recipes/creature-native-recalage-r13/README.md) · commit `84dac999c` pour Monster Layered. Les builds locaux et leurs reçus Steam dev conservent les autres étapes.

## Projection dans le prochain paquet

- [ ] Projeter le **catalogue final unique** et l’ensemble des feuilles qu’il référence dans `bg2hd/payload/sprites-approved-creatures-x2/` (composant 4200). Destination Steam · `iee-assets/creature-sprites/`. Garder les feuilles par SHA-256, une copie par empreinte. Les catalogues intermédiaires servent à l’audit et au retour arrière.
- [ ] Générer le plan JSON des sources et suppressions avec `python -B pipeline/recipes/creature-native-recalage-r13/plan_release.py`. Écart vérifié · **1 184 nouvelles feuilles** (853 dans `skeleton-6403-full-v1/shards/`, 69 dans `character-old-full-v1/shards/`, 63 dans `monster-layered-full-v1/shards/`, 192 dans `monster-old-full-v1/shards/`, 7 dans `ogre-9000-full-v1/shards/`) et **2 136 feuilles parentes hors du catalogue final**. Les **12 194 autres feuilles** sont reprises du ZIP parent. En secours, chercher une feuille par son SHA-256 dans Steam dev authentifié ou dans `steam-dev-transactions/<id>/candidate/iee-assets/creature-sprites/`.
- [ ] Contrôle d’intégration · catalogue final à **13 378 feuilles, 331 IDs et 63 029 routes**. Comparer les routes par `(animation_id, resref) → SHA-256`. Écart attendu · **4 816 routes modifiées**, réparties entre `character_old` (4 554), `monster_layered` (63), `monster_old` (192) et `monster_large` (7). Garder les 952 feuilles V7 des deux gardes mutualisées après projection.
- [ ] Actualiser les entrées 4200 dans `bg2hd/manifests/content.json`, les empreintes d’actualisation de `runtime-compatibility.json` si 4200 y est épinglé, puis `checksums.sha256`, les métadonnées et le reçu du nouveau ZIP. Utiliser les contrôles de la [chaîne de release x2](MANIFESTS.md#installeur-x2-ou-x4-animations-de-décor--beta2).
- [ ] Vérifier le paquet sur installation Steam neuve et en mise à niveau · chargement du catalogue final, rendu HD avec le filtre `Box` pour `BODFGT01` et `SHALT01`, et absence de pixels blancs sur `SKELSU07`, `FIRMON01`, `IOGREMAG`, `OGRHAL01`, `OGRILL01` et `OGRE01`. Contrôler les choix agrandissement / 30 i/s, le profil vidéo neuf et existant et le retrait du paquet.
