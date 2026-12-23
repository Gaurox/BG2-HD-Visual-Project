# Candidats antivirus retenus (2026-12-23)

Hors release : r1 inchangée. Suivi : [NEXUS_ANTIVIRUS_REMEDIATION.md](../../docs/NEXUS_ANTIVIRUS_REMEDIATION.md). Moteur WeiDU : `../weidu-251/`.

| Fichier | SHA-256 | VT |
|---|---|---|
| `gui/out/Install-BG2HD-GUI.exe` = `Uninstall-BG2HD-GUI.exe` (v5) | `93029AFB56CD2B4AC24622FBB10C6A8BAFDCD292D3BB14CBF6ABC6FC21F4D1FB` | 0/70 |
| `gui/out/Install-BG2HD.cmd` | `5EA42D34B5FA365675C493637B77947CAD2FC0E05EADACCCFF4CD935200309FD` | 0/62 |
| `gui/out/Uninstall-BG2HD.cmd` | `BAAE2ED55B9F3D235EF36B22A9CB1DBA8203E35966640D0C133D186C4B9BABEC` | 0/62 |
| `splash/out/BG2HD-Splash.exe` (v1) | `7A2D8C63F613F9189E6B877262197E75A92064536082572ED9E26EC5C8AA9841` | 1/70 Trapmine |
| `options/BG2HDOptions.dll` | `202BD78021155BA70FC2070C07EA390F6041A7BA54249818F9516046226243AF` | 1/70 Cynet |

- Binaires figés : ne pas recompiler sauf bug. `gui/build.ps1` redonne le SHA exact (vérifié hors dépôt) ; splash et options non revérifiés.
- `.gitattributes` `* -text` : ne pas retirer, la GUI contrôle le SHA des scripts.
- À ajouter au paquet : `gui/package/bg2hd/tools/`, `bg2hd/startup/BG2HD.ico` (= `../../bootstrap/BG2HD.ico`, `4C747CD8…9BB6BC`), `bg2hd/startup/BG2HD-Installer.png` (= `visuels/bannieres/sans-titre-ni-logo/athkatla-reconstitution-carte-hd-temple-gouvernement-architecture-v3-1080p-REF.png`, `EF1F2676…3F41C6`).
- `options/BG2HDOPT.menu` et `M_BG2HDO.lua` : versions sans résidus bêta accompagnant la DLL.
- Bloquant avant release : installation, réinstallation, lancement Steam et désinstallation sur vrai jeu.
