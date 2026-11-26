"""Repack the accepted local ZIP for a clean Steam laptop test."""

import argparse
from pathlib import Path
import zipfile

from repack_local_candidate import repack
from workspace_paths import get_path


VERSION = '0.1.0-alpha.16-water-route2.1'
RUN = 'portable-steam-20261126-v1'
GUIDE = 'TEST-PORTABLE-FR.txt'


def project_notes(source, unpacked):
    def project(archive, build):
        if build['version'] != VERSION or GUIDE in archive.namelist():
            raise ValueError('Expected the original Route 2 / SPHINCT local candidate')
        build['local_test'] = {'id': RUN, 'scope': 'clean-steam-windows-x64',
                               'instructions': GUIDE, 'parent_zip': source.name}
        installed = (build['installed_payload']['content_bytes'] +
                     build['installed_payload']['renderer_manifest_bytes'])
        guide = f'''BG2 HD Visual Project — essai sur portable Windows

Cible du paquet : Baldur’s Gate II: Enhanced Edition Steam 2.7.3.0, Windows x64.
Candidat local {VERSION}. Usage de test privé.
ZIP : {source.stat().st_size/1e9:.1f} Go. Extraction : {unpacked/1e9:.1f} Go.
Installation complète : environ {installed/1e9:.1f} Go de fichiers du patch.
Laisser environ 50 Go libres sur le volume du jeu si le ZIP est sur un autre disque,
ou 65 Go si le ZIP reste sur ce même volume.

1. Dans Steam, lancer BG2EE une première fois et faire un court essai vanilla.
2. Fermer le jeu, InfinityLoader et Steam. Dans Steam, « Parcourir les fichiers
   locaux » permet de trouver la racine du jeu, celle de Baldur.exe et chitin.key.
3. Vérifier le SHA-256 du ZIP et extraire son contenu directement à cette racine.
4. Lancer Install-BG2HD.exe. Le bootstrap propose EEex 1.2.0 officiel avec ton
   accord si nécessaire. Microsoft Visual C++ x64 est vérifié au démarrage.
5. Dans WeiDU, installer le Core et les composants à tester. Pour un premier
   comparatif ciblé, prendre le Core et les cartes HD du parcours choisi.
6. Lancer via Steam. Conserver la même résolution, le même parcours et les mêmes
   actions : entrée en zone, ouverture de la carte, déplacement du cadre, Échap.
   Noter les composants installés et la cadence. Le garde livré initialise la
   limite EEex à 30 images/s si les deux préférences sont encore absentes.
7. Si utile, ajouter les composants optionnels dans WeiDU avec ce même paquet
   pour comparer leur coût. Pour retirer le patch, lancer Uninstall-BG2HD.exe.

À conserver en cas de souci : le message exact, WeiDU.log et
InfinityEngine-Enhancer.log. Le fichier README_FR.md détaille la procédure.
'''
        return {GUIDE: guide.encode('utf-8-sig')}, set()

    return project


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.source is None or args.output is None:
        root = get_path('installer_backup_root', required=True) / 'installateur' / VERSION
    source = args.source or root / 'sphinct-x4-20261123-v1' / f'BG2HD-{VERSION}-windows-local-sphinct-x4.zip'
    output = args.output or root / RUN / f'BG2HD-{VERSION}-windows-test-portable.zip'
    guide_path = output.with_name(GUIDE)
    if guide_path.exists():
        raise FileExistsError(guide_path)
    with zipfile.ZipFile(source) as archive:
        unpacked = sum(info.file_size for info in archive.infolist())
    repack(source, output, project=project_notes(source, unpacked))
    with zipfile.ZipFile(output) as archive, guide_path.open('xb') as guide:
        guide.write(archive.read(GUIDE))


if __name__ == '__main__':
    main()
