# BG2 HD Visual Project — user guide

The sprite component includes 331 acquired creature animations in Q3m x2 /
Nearest. The separate inventory component covers the human female fighter
(body 0x6110, four armor variants) and 77 shared equipment resources. Other
inventory bodies remain native. Both optional components restore their prior
settings on uninstall.

## Status and requirements

The exact version and status are authoritative in
[`manifests/release.json`](manifests/release.json). The current build is a blocked local alpha.

- Steam BG2EE 2.7.3.0 on Windows x64;
- game, Steam, and InfinityLoader closed during install or restore;
- compatible EEex/InfinityLoader installed separately or through the guided official bootstrap;
- enough space for the payload and WeiDU backups.

Linux, Steam Deck, Proton, macOS, other stores, and unknown builds are unsupported. The package
does not redistribute the game, EEex, or InfinityLoader.

## Install

1. Verify the published archive SHA-256.
2. Extract its contents into the root containing `Baldur.exe`, `chitin.key`, and `WeiDU.log`, never
   into `override`.
3. Run `Install-BG2HD-GUI.exe` for the visual installer if the archive includes it. `Install-BG2HD.exe` opens the text installer.
4. Choose full installation, custom installation, or the detailed WeiDU menu, then follow the official EEex bootstrap when offered.

Custom installation includes Core and lets you select content families, areas and interface
modules. Faster map opening is offered with HD maps. Ground item icons come with effects.
Use the detailed WeiDU menu to remove an individual option.

The exact scope comes from `manifests/content.json` and `components.json`: validated x4 maps,
approved UI, selected overlays, and approved area-animation packs. Pending-QA maps, development
builds, backups, and captures are excluded.

Component 120 covers 133 x4 menu and HUD resources, including 39 resources
converted from V1 to V2. Component 125 adds 71 x4 atlases awaiting final in-game validation.

Component 4100 retains the alpha.13 x4 effects, lossless shared storage and
native projectile routes. Components 4310 and 4320 ship 976 x4 description icons
and 67 x2 ground icons. Component 4300 ships 37 movie variants whose packaged
encodes await in-game validation.

### In-game options

Packages that include **BG2 HD Options** make the English-language panel available from the main options screen and the Esc menu. Its button appears below **EEex Options** where space permits. You can also open it from the **BG2 HD** tab in EEex.

Visual settings take effect on restart. WeiDU applies cinematic changes after the game closes. The panel displays HD map status as read-only. Use the installer to select maps and faster map opening.

### Steam launch

Core installs the verified `Baldur.exe → InfinityLoader → BaldurReal.exe` path, renderer, and
save-neutral `M_IEEE.lua` guard. The guard prevents new vanilla-compatible save chains from
receiving EEex `X-BIV1.0` records; it does not repair old saves that already contain them.

## Launch, update, and remove

- Launch through Steam **Play** or the HD shortcut.
- To update, close the game, replace the archive source files, run `Install-BG2HD.exe`, and let
  WeiDU reinstall components.
- To remove BG2 HD, close the game and InfinityLoader. From the game folder, run
  `Uninstall-BG2HD-GUI.exe` or `Uninstall-BG2HD.exe` for the console menu.

The uninstaller either removes BG2 HD Visual Project while retaining EEex or performs a double-confirmed full
vanilla restore. Removing Core directly through `setup-bg2hd.exe` always retains EEex. Never copy
or rename executables manually; after Steam Verify, use the Repair flow in
[`docs/STEAM_INTEGRATION.md`](docs/STEAM_INTEGRATION.md).

## Licenses and credits

Original code and documentation are MIT (Gaurox), with notices retained. The original engine
keeps MIT (Gabriel / TheForgotten69). WeiDU is a separate GPL-2.0 executable, accompanied by its
source in new packages. HD assets and third-party resources are outside MIT: see
[licenses](docs/LICENCES.md) and [asset policy](docs/DISTRIBUTION_POLICY.md).
Visible project acknowledgement is optional. Adding notices does not approve alpha publication.

For support, read [`docs/RECOVERY.md`](docs/RECOVERY.md) and
[`KNOWN_ISSUES.md`](KNOWN_ISSUES.md). Share only sanitized `WeiDU.log` and relevant renderer-log
excerpts.
