# Audit des ombres internes des sprites BG2EE — 2026-12-18

## Résultat

Critère structurel identique au correctif MPFIX v12. Un îlot 8-connexe d'indice palette 1 entièrement entouré de matière, sans contact avec l'indice transparent 0 ni le bord du canvas, est candidat à une opacité complète. Confirmation visuelle par famille avant toute généralisation.

| Périmètre | Unités totales | Candidats accessibles en jeu |
|---|---:|---:|
| Catalogue HD ×2, ressources physiques uniques | 13 378 | 4 984 (37,3 %) |
| Catalogue HD, noms BAM distincts | 9 484 | 3 552 (37,5 %) |
| Catalogue HD, IDs d'animation | 331 | 294 (88,8 %) |
| Catalogue HD, frames accessibles | 4 599 133 | 72 262 (1,57 %) |
| Stock BG2EE, BAM inventoriés | 8 527 | 3 315 (38,9 %) |
| Stock BG2EE, IDs ayant au moins un BAM identifié | 338 | 295 (87,3 %) |
| Stock BG2EE, frames accessibles | 2 218 817 | 34 134 (1,54 %) |

- Couverture exhaustive des deux sources. HD 4 648 935 frames stockées ; stock 2 263 518 frames stockées. Détections sur les frames stockées, HD 5 015 ressources / 72 660 frames, stock 3 321 BAM / 34 402 frames.
- 504 IDs recensés dans l'inventaire général, dont 166 sans BAM associé dans les tables de familles. Ces IDs figurent dans `animations.csv` avec zéro ressource stock.
- Spatial assemblé sur les centres BAM, quatre/neuf parties. HD 613 groupes, 84 448 poses distinctes, 9 729 candidates. Stock 211 groupes, 26 041 poses, 2 342 candidates. Aucun groupe incomplet, aucune pose rejetée, aucune divergence de cycles.
- 2 061 tâches terminées, zéro erreur finale. Catalogue HD `04ef48d57e2ae823a798b7df60ee2cb95f0f6949fc60ad87982203298b16ab5e`, 63 029 associations ID/ressource, 13 378 shards SHA vérifiés. BAM stock source et canonique SHA vérifiés.
- Dragon MonsterMulti `0x1200..0x1208` déjà traité en DLL v12. Le catalogue conserve ses octets, donc les neuf variantes restent détectables dans l'audit. 285 autres IDs HD ont au moins une frame accessible candidate.

## Importance des candidats

Seuil = total de texels candidats dans la frame accessible la plus touchée d'une ressource, et non taille d'un seul îlot. Le seuil n'implique pas une validation visuelle.

| Seuil HD ×2 | Ressources | IDs |
|---|---:|---:|
| ≥1 texel | 4 984 | 294 |
| ≥4 texels | 4 586 | 290 |
| ≥16 texels (4 px logiques équivalents) | 3 188 | 274 |
| ≥64 texels | 1 845 | 163 |
| ≥256 texels (64 px logiques équivalents) | 919 | 56 |

| ID HD hors dragons v12 | Animation | Ressource / frame | Max texels candidats |
|---|---|---|---:|
| 0x7F2E | RAVER | MRAVG25 / 330 | 1 826 |
| 0x7F11 | UMBER_HULK | MUMBG11 / 4 | 1 761 |
| 0x1300 | DEMOGORGON | MDEMG236 / 283 | 1 474 |
| 0x7F08 / 0x7F43 | OTYUGH / YOCHLOL | MOTYG11 / 260 | 996 |
| 0x1100 / 0x1102–0x1104 | TANARRI / FIEND | MTANG34 / 54 | 884 |
| 0xE020 / 0xE090 | DONOT_USE / MARILITH | MTANGU / 9 | 749 |
| 0xE010 / 0xE292 | ETTIN / ETTIN_GHOST | METNSDE / 73 | 747 |
| 0x7F07 | GOLEM_CLAY | MGLCG21 / 22 | 707 |

## Origine et décision

- Correspondance SHA source stock ↔ HD sur 12 455 ressources HD, comprenant 4 967 ressources candidates sur frame native.
- Parmi leurs 54 342 frames natives candidates, 45 733 (84,2 %) portent déjà une détection au même numéro de frame dans le BAM stock. Les 8 609 autres indiquent une topologie différente après reconstruction HD ou assemblage.
- 15 ressources HD candidates uniquement sur frames intermédiaires. Le reste des ressources candidates comprend au moins une détection native.
- L'indice 1 peut représenter une ombre voulue dans un espace fermé. Les couches Character, équipements, alpha dynamique et profils SDF réclament une vérification de leur contrat avant correction. Pour les groupes spatiaux, l'assemblage est indispensable. Aucun changement de jeu, de catalogue ni de DLL effectué.

## Fichiers

- [animations.csv](animations.csv) — 504 IDs, compteurs stock/HD et ressource/frame la plus touchée.
- [resources-hd.csv](resources-hd.csv) — 13 378 ressources, SHA, IDs, frames candidates, provenance stock.
- [resources-stock.csv](resources-stock.csv) — 8 527 BAM, SHA et frames candidates.
- [spatial-groups.csv](spatial-groups.csv) — 824 groupes, poses, max et références des parties.
- [summary.json](summary.json) — compteurs précis, seuils et 25 IDs HD prioritaires hors dragons.
- `audit_native.cpp` réutilise `src/iee/core/multipart_shadow_alpha.h`. `audit.py` décode V6/V7 compacts V10 et BAM/BAMC stock. `report.py` consolide `.work/sprite-interior-shadow-audit-20261218-v1/metrics-v2/results.jsonl`.
