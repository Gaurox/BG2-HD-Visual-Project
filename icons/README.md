# Iconographie ITM/SPL

Ce domaine suit un asset physique par resref BAM référencé par un champ graphique ITM ou SPL.
Un BAM partagé entre plusieurs familles reste un seul asset et un seul remplacement runtime.
La production quotidienne suit [`../docs/PRODUCTION_RAPIDE.md`](../docs/PRODUCTION_RAPIDE.md) ; les
inventaires globaux ne sont pas reconstruits après chaque icône.

## Autorités

| Information | Fichier | Édition |
|---|---|---|
| Inventaire source et compteurs bruts | `index/manifest.json` | généré |
| Périmètre de production actif | `index/production-scope.json` | décision utilisateur |
| BAM, format, provenance et extraction | `index/resources.csv` | généré |
| Appartenance normalisée aux familles | `index/families.csv` | généré |
| Références propriétaires ITM/SPL | `index/usages.csv` | généré |
| Géométrie des frames | `index/frames.csv` | généré |
| Pages PVRZ des BAM V2 | `index/dependencies.csv` | généré |
| Resrefs référencées mais absentes | `index/missing-resources.csv` | généré |
| Production, sélection, QA, installation, release | `index/processing.csv` | autorité métier |
| Décisions QA | `index/qa-decisions/<RESREF>/*.json` ou `index/qa-decisions/batches/*.json` | immuable |

Familles inventoriées : `item-inventory`, `item-description`, `item-ground`, `spellbook`.
Périmètre actif au 2026-11-22 : **1043 BAM uniques** = 976 `item-description` +
67 `item-ground`. Les 1043 sont produits, installés et validés en jeu dans `index/processing.csv`.
`item-inventory` est hors production depuis le 2026-11-12. Les 408 BAM `spellbook`, dont
`IBLUN04` et `ISTAF01` partagés avec l’inventaire, sortent du suivi le 2026-11-22.
`FIST` et `OHNIKEY1` restent actifs pour leur usage description.
L’inventaire source compte 2931 BAM.
Ne jamais déduire la famille depuis le nom du resref. Une resref multirôle possède plusieurs lignes
dans `families.csv`; elle n'est ni copiée ni classée dans un dossier de famille.

## Layout

```text
icons/
  index/
  ressources/<RESREF>/
    source.bam
    runs/<run-id>/
      run.json
  dependencies/pvrz/<RESREF>.pvrz
  batches/<run-id>/assets/<RESREF>/
```

- `ressources/<RESREF>/source.bam` : octets BAM stock, ignorés Git, hashés dans `resources.csv`.
- `dependencies/pvrz/` : pages partagées extraites une fois, hashées dans `dependencies.csv`.
- `runs/` : nouveaux runs mono-asset immuables.
- `batches/` : réservé aux runs multi-assets avec `asset_ids` et sorties par resref explicites.
- `icons/runs/` et les dossiers physiques par famille sont interdits.
- Le layout historique `icons/source/` reste une extraction locale legacy ; aucun nouveau chemin
  canonique ne doit le référencer.

Un nouveau `run.json` suit `../docs/workspace-run.schema.json`. La sélection reste dans
`index/processing.csv`; ni la présence d'un run ni un fichier interne ne prouvent QA, installation
ou release. Le contenu interne des runs sera défini avec le pipeline d'upscale, pas par ce document.

## Illustrations de description : SeedVR2 7B ×4

- Décision utilisateur 2026-11-12 : conserver l'essai SeedVR2 7B x4 ; reprendre ce traitement
  ultérieurement sur les **976 `item-description`**. Aucun lancement global maintenant.
- Essai local : `batches/item-description-seedvr7b-x4-20261112-v1/` ; assets :
  `CSW1H01`, `CHELM01`, `CAMUL01`, `CPOTN02`.
- Recette exacte : `workflows/four-items.api.json` ; paramètres/sorties : `run.json` ;
  comparaison : `comparison/four-items-comparison.png` (chemins relatifs à l'essai).
- Copie Git de la recette et des métadonnées :
  `../pipeline/recipes/icons-item-description-seedvr7b-x4-20261112-v1/`.
- Modèle `seedvr2_7b_int8_convrot.safetensors`, VAE `seedvr2_ema_vae_fp16.safetensors` ;
  x4 Lanczos, seed `959948902156062`, 1 step, CFG 1, Euler/simple, correction couleur LAB.
- Entrées RGB sur beige `(234,221,190)`, padding droite/bas au multiple de 64 ; crop final
  aux dimensions natives x4. Comparaison RGB ; variante RGBA avec alpha natif nearest x4 séparée.
- Résultats, entrées et workflow conservés localement ; médias ignorés Git. Cette décision
  conserve la piste de traitement ; aucune QA runtime, installation ou release déduite.
- Décision utilisateur 2026-11-22 : produire les 976 illustrations en ×4. Réduction ×2 différée.
- Lot : `batches/item-description-seedvr7b-x4-20261122-v1/`. Production :
  `python -B pipeline/scripts/build_item_description_seedvr7b_x4.py item-description-seedvr7b-x4-20261122-v1`.
  Sorties RGBA `assets/<RESREF>/frame-<index>-x4.png`. Les quatre quadrants de `CSHLD20`
  sont inférés ensemble, puis recoupés suivant la géométrie native.
- Validation utilisateur en jeu 2026-11-22 : **976 illustrations ×4, 979 frames**.
  Décision QA : `index/qa-decisions/batches/20261122-item-description-x4-ingame-accepted-v1.json`.
  Reçu `validated-installed` : `batches/item-description-x4-runtime-20261122-v1/installation.json`.
  Présentation `ITEM_DESCRIPTION` : texture ×4, géométrie native, filtrage linéaire.
  `FIST` et `OHNIKEY1` suivent cette décision pour leur usage description. Historique inventaire dans `index/processing.csv`.
  Installation, vérification et restauration :
  `pipeline/scripts/Install-ItemDescription-X4-Test.ps1 -Mode Install|Verify|Restore`.

## Objets au sol : ReboutCX et lissage renforcé

- Choix utilisateur 2026-11-22 : conserver ReboutCX avec lissage renforcé pour les objets au sol.
- Essai sur `GSW1H01`, `GSACK01`, `GPLAT01`. Masquer l'index cyan 1, inférer le RGB en ×4 avec
  ReboutCX, puis lisser la silhouette par couverture et prolonger les couleurs au bord.
- Lissage : iso-contour du masque à 0,5, couverture à 16 × 16 échantillons par pixel ×4,
  gaussien d'alpha σ 0,62 px natif, transition smoothstep ±0,19 et seuil ajusté à l'aire du
  masque de couverture. RGB pondéré au bord, σ 0,5 px natif. Dériver le ×2 du ×4 lissé
  par moyenne 2 × 2 en alpha prémultiplié.
- Essais locaux : `batches/item-ground-x4-edge-smooth-20261122-v1/` et
  `batches/item-ground-reboutcx-x2-x4-20261122-v1/` (`compare.py`, `planche.png`).
- Choix utilisateur 2026-11-22 : ×2 pour les 67 BAM `item-ground`, contour cyan masqué.
- Production : `python -B pipeline/scripts/build_ground_icon_reboutcx_x2.py item-ground-reboutcx-x2-20261122-v1`.
  Sorties locales : `batches/item-ground-reboutcx-x2-20261122-v1/assets/<RESREF>/reboutcx-lisse-x2.png`
  et `planche.png`. Géométrie et centres dans `geometry.json`, empreintes dans `run.json`.
- Surbrillance ×2 validée visuellement sur les trois objets d'essai : alpha du contour extérieur
  lissé à partir du BAM, calque cyan séparé composé sous le sprite ReboutCX. Les 67 calques et
  aperçus côte à côte sont dans `batches/item-ground-cyan-x2-20261122-v1/`.
- Commande : `python -B pipeline/scripts/build_ground_icon_cyan_x2.py item-ground-reboutcx-x2-20261122-v1 item-ground-cyan-x2-20261122-v1`.
- QA visuelle utilisateur : 67 sprites ×2 avec et sans surbrillance, voir
  `index/qa-decisions/batches/20261122-item-ground-x2-cyan-visual-accepted-v1.json`.
  La décision visuelle sur les planches reste la référence des pixels.
- Test local BG2EE 2.7.3 : `EnableGroundItemIconX2` dans `[Shaders]`, registre
  `iee-assets/icons/GroundItems-X2.registry`. Route `CGameContainer::Render` → `FXRender` →
  `FXBltFromClipped`, centres x1, texture physique x2. Filtrage `Nearest` figé en minification et
  magnification, sur le rendu normal et surligné. État de surbrillance natif
  `CVidCell::m_bShadowOn`, visibilité des polygones WED reprise du tampon FX.
- Registre : `python -B pipeline/scripts/build_ground_icon_x2_registry.py <DLL Release>`.
  Installation et restauration : `pipeline/scripts/Install-GroundIcon-X2-Test.ps1 -Mode Install|Verify|Restore`.
  Reçu dans `batches/item-ground-x2-runtime-20261122-v1/installation.json`.
- QA en jeu utilisateur 2026-11-22 : rendu ×2 `Nearest` accepté pour le lot de 67. Témoins
  normal et surligné dans `index/qa-decisions/batches/20261122-item-ground-x2-nearest-ingame-accepted-v1.json`.

### Remplacement par xBR lissé (2026-12-14)

- Choix utilisateur 2026-12-14 : xBR + lissage ReboutCX remplace ReboutCX pour les 67 `item-ground`.
  Raison : intérieur plus fidèle au dessin natif, silhouette identique à la version validée.
- Recette : même chaîne que ReboutCX, seul le producteur RGB ×4 change → Scalepix xBR4X sans
  mélange (`config://mmpx_scalepix`, `xbr2x_batch.js`) sur matte gris. Puis même lissage
  (couverture, silhouette, couleurs prolongées) et réduction ×2 en alpha prémultiplié.
- Essais écartés : xBR ×2 brut, silhouette en escalier (`batches/item-ground-xbr-x2-20261214-v1/`,
  `build_ground_icon_xbr_x2.py`).
- Commandes :
  - `python -B pipeline/scripts/build_ground_icon_xbr_lisse_x2.py item-ground-xbr-lisse-x2-20261214-v1`
  - `python -B pipeline/scripts/build_ground_icon_cyan_x2.py item-ground-xbr-lisse-x2-20261214-v1 item-ground-xbr-lisse-cyan-x2-20261214-v1`
  - `python -B pipeline/scripts/pack_ground_icon_x2_test.py item-ground-xbr-lisse-x2-20261214-v1 item-ground-xbr-lisse-cyan-x2-20261214-v1 item-ground-xbr-lisse-runtime-20261214-v1`
- Planche 4 colonnes sans perte : `batches/item-ground-xbr-lisse-x2-20261214-v1/planche-comparatif.png`.
- Registre `GroundItems-X2.registry` SHA-256 `F97DD9E998E032895CEA6CAFA972BB85E5E4021A05B6E3C21661E72B1B8AD08E`.
  Format `IEEGIX2` et taille (1 656 592 o) inchangés. Le même empaqueteur reproduit à l'octet
  l'ancien registre `C417C12F…`.
- Installation : registre seul, DLL et INI intacts.
  `pipeline/scripts/Install-GroundIcon-X2-Registry-Test.ps1 -Run item-ground-xbr-lisse-runtime-20261214-v1 -Mode Install|Verify|Restore`.
  `Restore` remet `C417C12F…`.
- QA en jeu utilisateur 2026-12-14 :
  `index/qa-decisions/batches/20261214-item-ground-xbr-lisse-x2-ingame-accepted-v1.json`.
  Elle remplace la décision du 2026-11-22.
- Release : à intégrer, voir [`MANIFESTS.md`](../releases/BG2-HD-Upscale/docs/historique/REVISIONS_ALPHA20_BETA2.md#release-finale--objets-au-sol-xbr-lissé).

## Test runtime x2 des icônes d'inventaire

- Source scellée : `batches/item-inventory-xbr2x-aa-v1/`.
- Correction RGB sous alpha nul : `batches/item-inventory-xbr2x-aa-alpha-bleed-v1/` ; alpha et
  géométrie inchangés.
- Registre dérivé : `batches/item-inventory-xbr2x-aa-runtime-v3/ItemIcons-X2.registry`.
- Builds : `build_item_icon_alpha_bleed.py`, puis `build_item_icon_x2_registry.py` avec les ids de
  runs et le suffixe de frame explicites.
- Installation : `pipeline/scripts/Install-ItemIcon-X2-Test.ps1`.
- Restauration : `pipeline/scripts/Restore-ItemIcon-X2-Test.ps1`.
- Contrat : scope propriétaire `CVidCell::Render`, identité `resref + cycle + slot`, substitution à
  la composition texture commune ; centres et géométrie UI x1, texture physique RGBA x2 dédiée ;
  repli vanilla si l’identité ou l’état OpenGL n’est pas sûr.
- Installation = `installed-pending-qa`; aucune validation ingame ou release implicite.
- État courant : proposition x2 conservée, `qa=pending`, installation restaurée. Réinstallation à
  la demande avec le script ci-dessus et le runtime v3.

`processing.csv` contient une ligne par `asset_key` :

```text
asset_key,asset_id,asset_directory,upscale_run,upscale_state,selected_run,
qa_state,qa_evidence,installation_state,installation_receipt,release_state,
release_candidate,notes
```

`sync_icon_processing.py` applique les exclusions de suivi de `index/production-scope.json`,
conserve les autres états et refuse les identités absentes de l’inventaire source.
`icons/index/processing.csv` fait autorité pour ces états.

## Extraction

Entrée : `config://bg2ee_game_root`. Aucun chemin absolu personnel.

```powershell
python pipeline/scripts/build_graphics_inventory.py --scope icons --extract-icons --run
python pipeline/scripts/sync_icon_processing.py
# Relire le plan, puis ajouter --run pour initialiser/compléter processing.csv.
```

L'extraction écrit chaque BAM présent et chaque PVRZ partagée, puis génère les index. Les resrefs
absentes restent dans `missing-resources.csv`; ne jamais créer de source fictive. Ne pas exporter
de PNG de frames hors d'un run.

## Nommage des runs

`<resref-lower>-<pipeline>-<correctif>-vN`, ASCII. Ne pas inclure QA, installation ou release dans
le nom. Ne jamais modifier un run scellé ; une correction crée un nouveau run avec parents/hashs.
