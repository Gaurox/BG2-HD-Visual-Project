# BG2 HD Visual Project 1.0.0

An unofficial, free HD graphics mod for *Baldur's Gate II: Enhanced Edition*. It reworks the maps, water, animated
scenery, creatures, spell effects, interface and cinematics while keeping the original style. Rules, quests and
dialogues are unchanged.

## What you need

- **Baldur's Gate II: Enhanced Edition on Steam, version 2.7.3.0**, on 64-bit Windows. The GOG, Beamdog, Mac, Linux
  and Steam Deck versions are not supported.
- **About 70 GB free** on the game's drive during installation: 19 GB for the ZIP, 24 GB once extracted and 25 GB of
  installed files. About 50 GB remain in use after you delete the ZIP.
- An NVIDIA or AMD graphics card is recommended. On an Intel chip, the scenery may display incorrectly
  ([details](KNOWN_ISSUES.md)).
- **EEex 1.2.0 or 1.3.1.** You do not need to install it yourself: if it is missing, the installer offers to download
  the official 1.2.0 version.

## Install

1. Close the game. Make a copy of your saves: `Documents\Baldur's Gate II - Enhanced Edition\save`.
2. In Steam, right-click the game, then **Manage** and **Browse local files**. The folder that opens contains
   `Baldur.exe`.
3. Extract the **whole** ZIP into that folder, next to `Baldur.exe`. Do not extract it into `override`.
4. Run `Install-BG2HD-GUI.exe`.
5. Keep **Complete**, or pick **Custom** to choose what to install.
6. Click **Install BG2 HD**. If EEex is missing, accept the download: it installs by itself.
7. When it is done, start the game from Steam as usual.

Installation takes a few minutes, longer on a hard disk. The programs are not signed, so Windows may show a warning
the first time. `Install-BG2HD.cmd` does the same installation in text mode.

**Keep the `bg2hd` folder** for as long as the mod is installed: settings, repair and removal need it. You can delete
the ZIP.

## With other mods

Installation order matters, and it depends on the mod. Thirty-one mods have been tried: see
[Other mods](docs/COMPATIBILITY.md) for the order to follow, and [the website](https://bg2hd.gaurox.dev/mods) for details.

Want optional EEex modules? Install EEex with those modules **before** BG2 HD.

## Change settings in the game

Open **BG2 HD Options** from the main menu options or the Esc menu. You can turn on or off the HD creatures, their
30 fps animation, the effects, the animated scenery and the custom scenes. Restart the game to apply. Changes to the
cinematics are made when the game closes. HD maps are chosen in the installer.

## Update

From the beta or any other version:

1. Remove the old version with **its own** uninstaller, choosing **Keep EEex**.
2. Delete the old `bg2hd` folder.
3. Install the new version as described above.

If you installed other mods after the beta, reinstall them: removing older versions could damage their dialogues.

## Remove

1. Close the game and run `Uninstall-BG2HD-GUI.exe`.
2. Choose:
   - **Keep EEex**: removes BG2 HD only. Pick this if other mods use EEex, or with EET.
   - **Restore the original game**: also removes EEex. Mods that rely on it will stop working.
3. Once removal is finished, you can delete the `bg2hd` folder and the files extracted from the ZIP.

Do not delete `bg2hd` before removing the mod. Do not rename `Baldur.exe` or `BaldurReal.exe`.

## Something wrong?

Check the [known issues](KNOWN_ISSUES.md) and [troubleshooting](docs/RECOVERY.md) first. Otherwise, write to
<https://github.com/Gaurox/BG2-HD-Visual-Project/issues>, in English or French. Use the same address for any credit,
correction or removal request.

## Credits

- BG2 HD Visual Project: Gaurox.
- Rendering engine: adapted from [InfinityEngine-Enhancer](https://github.com/TheForgotten69/InfinityEngine-Enhancer)
  by TheForgotten69, with shaders from [Dshaders](https://github.com/dtiefling/dshaders).
- [EEex](https://github.com/Bubb13/EEex) by Bubb13, and [WeiDU](https://github.com/WeiDUorg/weidu).

A fan mod, not affiliated with Beamdog, Wizards of the Coast or Steam. It requires a legal copy of the game and does
not contain its programs. [Licenses](docs/LICENCES.md).
