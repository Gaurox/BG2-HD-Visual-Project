# File de test — mouvement de l'eau généralisé (2026-12-14)

Socle des essais = DLL v6 + shaders v5, avec les exceptions répertoriées sous [Paramètres à reprendre au build](#paramètres-à-reprendre-au-build).
Pour chaque ligne cochée, la valeur après `→` est le `q` validé. Une ligne ouverte donne la cible de test.

| ✓ | Zone | WED | Liquide | q avant → test | Commande | Verdict |
|---|---|---|---|---|---|---|
| [x] | AR0011 | AR0011 | eau | 0 → 0.5 | `C:MoveToArea("AR0011")` | OK |
| [x] | AR0046 | AR0046 | eau | 0 → 0.5 | `C:MoveToArea("AR0046")` | OK |
| [x] | AR0046 | AR0046N (nuit) | eau | 0 → 0.5 | `C:MoveToArea("AR0046")` | OK |
| [x] | AR0204 | AR0204 | eau | 0 → 0.5 | `C:MoveToArea("AR0204")` | OK |
| [x] | AR0300 | AR0300 | eau | 0 → 0.5 | `C:MoveToArea("AR0300")` | OK |
| [x] | AR0300 | AR0300N (nuit) | eau | 0.4 → 0.4 | `C:MoveToArea("AR0300")` | OK |
| [x] | AR0310 | AR0310 | marais | 0.4 → 0.4 | `C:MoveToArea("AR0310")` | OK |
| [x] | AR0404 | AR0404 | égout | 0 → 0.5 | `C:MoveToArea("AR0404")` | OK |
| [x] | AR0408 | AR0408 | eau | 0.4 → 0.4 | `C:MoveToArea("AR0408")` | OK (A/B : peu de différence avec l'original) |
| [x] | AR0413 | AR0413 | huile | 0.25 → 0.25 | `C:MoveToArea("AR0413")` | OK |
| [x] | AR0500 | AR0500 | marais | 0.4 → 0.4 | `C:MoveToArea("AR0500")` | OK |
| [x] | AR0500 | AR0500N (nuit) | marais | 0.4 → 0.4 | `C:MoveToArea("AR0500")` | OK |
| [x] | AR0503 | AR0503 | huile | 0 → 0.25 | `C:MoveToArea("AR0503")` | OK |
| [x] | AR0506 | AR0506 | eau | 0.4 → 0.4 | `C:MoveToArea("AR0506")` | OK |
| [x] | AR0512 | AR0512 | eau | 0 → 0.1 | `C:MoveToArea("AR0512")` | Validée en jeu à q 0,10 |
| [x] | AR0603 | AR0603 | huile | 0 → 0.25 | `C:MoveToArea("AR0603")` | Validée en jeu (v5) : mouvement OK, liseré corrigé, trame presque disparue, quelques points près du bord acceptés |
| [x] | AR0604 | AR0604 | marais | 0.4 → 0.4 | `C:MoveToArea("AR0604")` | Validée en jeu |
| [x] | AR0703 | AR0703 | eau | 0.4 → 0.4 | `C:MoveToArea("AR0703")` | Validée en jeu |
| [x] | AR0900 | AR0900 | eau | 0 → 0.5 | `C:MoveToArea("AR0900")` | OK (q0,50, v5) |
| [x] | AR0900 | AR0900N (nuit) | eau | 0 → 0.5 | `C:MoveToArea("AR0900")` | OK (q0,50, v5) |
| [x] | AR1000 | AR1000 | eau | 0.4 → 0.4 | `C:MoveToArea("AR1000")` | Validée en jeu |
| [x] | AR1000 | AR1000N (nuit) | marais | 0.4 → 0.4 | `C:MoveToArea("AR1000")` | Validée en jeu |
| [x] | AR1003 | AR1003 | eau | 0.4 → 0.4 | `C:MoveToArea("AR1003")` | Validée en jeu |
| [x] | AR1004 | AR1004 | eau | 0.4 → 0.4 | `C:MoveToArea("AR1004")` | Validée en jeu |
| [x] | AR1100 | AR1100 | eau | 0.4 → 0.4 | `C:MoveToArea("AR1100")` | Validée en jeu |
| [x] | AR1100 | AR1100 | marais | 0.4 → 0.4 | `C:MoveToArea("AR1100")` | Validée en jeu |
| [x] | AR1106 | AR1106 | marais | 0.4 → 0.4 | `C:MoveToArea("AR1106")` | Validée en jeu |
| [x] | AR1200 | AR1200 | eau | 0 → 0.5 | `C:MoveToArea("AR1200")` | Validée en jeu |
| [x] | AR1201 | AR1201 | marais | 0.4 → 0.4 | `C:MoveToArea("AR1201")` | Validée en jeu |
| [x] | AR1203 | AR1203 | huile | 0 → 0.25 | `C:MoveToArea("AR1203")` | Validée en jeu |
| [x] | AR1401 | AR1401 | lave | 0 → 0 | `C:MoveToArea("AR1401")` | Validée en jeu : q 0, lave x3 (72 phases), deux raccords PVRZ corrigés |
| [x] | AR1403 | AR1403 | marais | 0.4 → 0.4 | `C:MoveToArea("AR1403")` | Validée en jeu |
| [x] | AR1500 | AR1500 | marais | 0.4 → 0.4 | `C:MoveToArea("AR1500")` | Validée en jeu de jour et de nuit |
| [x] | AR1600 | AR1600 | eau | 0 → 0.5 | `C:MoveToArea("AR1600")` | Validée en jeu |
| [x] | AR1601 | AR1601 | eau | 0.4 → 0.4 | `C:MoveToArea("AR1601")` | Validée en jeu |
| [x] | AR1604 | AR1604 | eau | 0 → 0.1 | `C:MoveToArea("AR1604")` | Validée en jeu à q 0,10 |
| [x] | AR1607 | AR1607 | marais | 0.4 → 0.4 | `C:MoveToArea("AR1607")` | Validée en jeu |
| [x] | AR1700 | AR1700 | eau | 0 → 0.5 | `C:MoveToArea("AR1700")` | Validée en jeu |
| [x] | AR1800 | AR1800 | marais | 0.4 → 0.4 | `C:MoveToArea("AR1800")` | Validée en jeu |
| [x] | AR1901 | AR1901 | eau | 0 → 0.5 | `C:MoveToArea("AR1901")` | Validée en jeu |
| [x] | AR2000 | AR2000 | eau | 0.4 → 0.4 | `C:MoveToArea("AR2000")` | Validée en jeu |
| [x] | AR2000 | AR2000N (nuit) | eau | 0.4 → 0.4 | `C:MoveToArea("AR2000")` | Validée en jeu |
| [x] | AR2011 | AR2011 | eau | 0.4 → 0.4 | `C:MoveToArea("AR2011")` | Validée en jeu |
| [x] | AR2012 | AR2012 | eau | 0.4 → 0.4 | `C:MoveToArea("AR2012")` | Validée en jeu |
| [x] | AR2100 | AR2100 | égout | 0 → 0.5 | `C:MoveToArea("AR2100")` | Validée en jeu |
| [x] | AR2102 | AR2102 | huile | 0 → 0.25 | `C:MoveToArea("AR2102")` | Validée en jeu |
| [x] | AR2210 | AR2210 | marais | 0.4 → 0.4 | `C:MoveToArea("AR2210")` | Validée en jeu |
| [x] | AR2300 | AR2300 | eau | 0 → 0.5 | `C:MoveToArea("AR2300")` | Validée en jeu |
| [x] | AR2500 | AR2500 | marais | 0.4 → 0.4 | `C:MoveToArea("AR2500")` | Validée en jeu |
| [x] | AR2600 | AR2600 | marais | 0.4 → 0.4 | `C:MoveToArea("AR2600")` | Validée en jeu |
| [x] | AR2602 | AR2602 | marais | 0.4 → 0.4 | `C:MoveToArea("AR2602")` | Validée en jeu |
| [x] | AR2700 | AR2700 | marais | 0.4 → 0.4 | `C:MoveToArea("AR2700")` | Validée en jeu |
| [x] | AR2903 | AR2903 | lave | 0.6 → 0.6 | `C:MoveToArea("AR2903")` | Validée en jeu |
| [x] | AR3000 | AR3000 | eau | 0.4 → 0.4 | `C:MoveToArea("AR3000")` | Validée en jeu |
| [x] | AR3024 | AR3024 | huile | 0 → 0.25 | `C:MoveToArea("AR3024")` | Validée en jeu |
| [x] | AR3025 | AR3025 | marais | 0.4 → 0.4 | `C:MoveToArea("AR3025")` | Validée en jeu |
| [x] | AR5000 | AR5000 | eau | 0 → 0.5 | `C:MoveToArea("AR5000")` | Validée en jeu |
| [x] | AR5010 | AR5010 | eau | 0.4 → 0.4 | `C:MoveToArea("AR5010")` | Validée en jeu |
| [x] | AR5201 | AR5201 | eau | 0 → 0.5 | `C:MoveToArea("AR5201")` | Validée en jeu |
| [x] | AR5203 | AR5203 | eau | 0.4 → 0.4 | `C:MoveToArea("AR5203")` | Validée en jeu |
| [x] | AR5204 | AR5204 | lave | 0 → 0.1 | `C:MoveToArea("AR5204")` | Validée en jeu : q 0,10, lave x3 (72 phases) |
| [x] | AR6008 | AR6008 | marais | 0.4 → 0.4 | `C:MoveToArea("AR6008")` | Validée en jeu |
| [x] | AR6300 | AR6300 | eau | 0.4 → 0.4 | `C:MoveToArea("AR6300")` | Validée en jeu |

File clôturée en jeu le 2026-12-14 · 63 lignes, 62 WED sur 63 à liquide actif, 56 zones.
Hors file · AR5200 (lave, q0, [QA antérieure](../../manifests/ar5200-temporal-30fps-user-qa-20260924-v2.json)) · variantes pluie (q0, QA météo [suivie séparément](../../ingame-map-tracking-v1.json)).

## Paramètres à reprendre au build

[reprise-release.json](reprise-release.json) fige les 40 identités vérifiées dans la DLL de test, les deux shaders et les 15 fichiers de carte retenus. Les chemins sont relatifs à la racine du dépôt. Les WED, PVRZ et DLL restent dans les runs locaux sur G:.

1. Partir du [registre Route 2 courant](../../route2-registry-current.json). Appliquer les `approved_strength` de `reprise-release.json` par `id` / `wed` / `overlay` / `slot`. Conserver les autres identités et les réglages sec/pluie du registre de départ. Le SHA-256 de la DLL de test sert de témoin. Les offsets de [q-patch-list.json](q-patch-list.json) sont propres à la DLL v6.
2. Prendre les sources WED/PVRZ de `map_overrides` aux empreintes indiquées. Reporter dans le registre du build les tailles et SHA-256 des fichiers effectivement sélectionnés. AR1401 et AR5204 gardent des atlas de 216 tuiles avec 72 index de lecture natifs dans le WED. Les identités sec/pluie d’un même WED partagent son empreinte.
3. Générer la DLL du build avec ce registre et intégrer la paire de shaders aux empreintes indiquées, avec les clés INI relevées. À la validation du paquet, vérifier la reconnaissance des identités Route 2 au démarrage et le rendu des cartes modifiées avec les octets du paquet.

- Socle shader commun validé avec les verdicts de la file · [fpSEAM v5](fpSEAM.test.glsl) `4ff308f0…f197` et [fpTone v5](fpTone.test.glsl) `0da6b1c6…fa41e` · dérive ×1,8, vitesse DuDv ×1,8, amplitude DuDv ×1,5, paramètres lac `1.4 / 0.10 / 0.32 / 1.0`, alpha de l’art `1.0`. Référence INI `EnableWaterEffect=true`, `EnableWaterOverlayRoute2=true`, `WaterOverlayStrength=1.00`.
- **AR0512 / AR1604** · `q = 0,10` validé en jeu pour les alias secs `YFJWAC` (Helm) et `YFYQYT` (Umberlee). [Rapport commun](runs/ar0512-ar1604-q010-20261214-v1/report.json).
- **AR0603** · `q = 0,25` · pages `A060320`–`A060329.PVRZ`. Prendre [v2](../../../../maps/AR0603/runs/ar0603-void-rim-alpha-20261214-v2/report.json), superposer [v3](../../../../maps/AR0603/runs/ar0603-void-rim-alpha-20261214-v3/report.json) puis [v5](../../../../maps/AR0603/runs/ar0603-void-rim-alpha-20261214-v5/report.json). Les quelques points résiduels au bord sont acceptés.
- **AR1401** · `q = 0` pour `YFXQK8`, `YFI0NG`, `YFW0C4`, `YFVX1A`. [WED validé](../../../../maps/AR1401/runs/ar1401-lava-q0-speed300-20261214-v3/report.json) · vitesse x3, 72 index synchronisés dans le WED, 216 tuiles dans chaque atlas. [Raccords validés](../../../../maps/AR1401/runs/ar1401-lava-tile-edges-20261214-v1/report.json) · `A140111`, `A140113`, `A140122.PVRZ`. Relever les empreintes des fichiers retenus lors de la génération du registre de release.
- **AR5204** · `q = 0,10` pour `YF94II`, `YFEEUT`, `YFT7LF`, `YFA687` à sec. [WED validé](../../../../maps/AR5204/runs/ar5204-lava-q010-speed300-20261214-v2/report.json) · vitesse x3, 72 index WED, atlas de 216 tuiles. Reporter le SHA-256 du WED sur les huit identités sec/pluie du registre. `q` pluie à 0.
