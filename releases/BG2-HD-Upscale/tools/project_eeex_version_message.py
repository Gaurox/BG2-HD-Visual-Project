"""Project the message shown when another EEex version is installed: Install-BG2HD.ps1, its translations, and the GUI."""
from build_volume_candidate import RELEASE
import project_uninstall_later_mods

CANDIDATE = RELEASE / 'manifests/eeex-version-message-20261224-v1.json'


def project(parent, metadata):
    return project_uninstall_later_mods.project(parent, metadata, CANDIDATE)
