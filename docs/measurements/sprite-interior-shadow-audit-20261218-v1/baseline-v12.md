# Référence Steam dev — MPFIX v12, 2026-12-18

- QA utilisateur : dragon v12 validé en jeu, après validation des raccords et du maintien HD sur dragon, wyvern et tanar'ri. QA globale à refaire après généralisation.
- Source runtime : `d32df9817` ; DLL exacte installée issue de `.work/multipart-hd-fix-20261217-v12/build/InfinityEngine-Enhancer.dll`.
- Sauvegarde locale vérifiée : `backups/bg2ee-installations/2026-12-18_mpfix-v12-stable/`.
- Steam dev : `G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition`.

| Fichier sauvegardé | SHA-256 |
|---|---|
| InfinityEngine-Enhancer.dll | B0EFA3AF22B89682BE7B2AB15C4E5F7CD8A32F6BDC1ED5A3FCB5BFE8D559A460 |
| InfinityEngine-Enhancer.ini | 417CF4877F8E4436A934F0304E0289ED10051C733A0150EBA3912D2D953A5F96 |
| CreatureSprites-XN.catalog | 04EF48D57E2AE823A798B7DF60EE2CB95F0F6949FC60AD87982203298B16AB5E |

Retour arrière du retraitement global : fermer le jeu et InfinityLoader, vérifier le SHA de la DLL sauvegardée, remplacer uniquement la DLL installée par celle-ci et vérifier son SHA. Le catalogue et les assets ne sont pas modifiés par le retraitement runtime. Le commit contenant cette note est le point de retour source avant généralisation.
