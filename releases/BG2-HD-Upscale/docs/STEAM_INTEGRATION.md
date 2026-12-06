# Steam integration and Repair

The complete installer ownership and content-integration rules are in the
[installer and upscale integration contract](INSTALLER_AND_UPSCALE_WORKFLOW.md).
For a clean-install test, see the
[local dev and vanilla backup and restore procedure](../../../docs/SAUVEGARDE_INSTALLATIONS_BG2EE.md).

## Normal state

Core preserves the verified Steam executable as `BaldurReal.exe`. The
installer publishes the BG2HD launcher as `Baldur.exe`. Steam and the existing Steam
desktop shortcut open it. It displays the 1920 × 1080 Athkatla banner on the
display saved by BG2EE, with the primary display as fallback. It starts the
official `InfinityLoader.exe` with its console hidden and closes the banner
when the game opens its window. Earlier packages use the official loader as
the Steam shim. InfinityLoader starts `BaldurReal.exe` in either layout.

The launcher and graphical installer embed the cropped icon from `bootstrap/BG2HD.ico`.
The launcher applies the original icon from `BaldurReal.exe` to the game window.
Build `engine/InfinityLoader/startup-splash` with CMake and pass the result to
`tools/prepare_alpha20_r20.py --stage <stage> --launcher <BG2HD-Splash.exe>`.

The helper backs up `InfinityLoader.ini`, merges its two owned mappings and
records a transaction in `bg2hd/state/steam-launcher.json`. During an update it
removes the old HD shortcut when it matches the transaction record. The original
Steam shortcut stays available.

## Steam Verify Files

Steam Verify may restore the original `Baldur.exe`. This is expected. Do not
rename or copy files manually.

1. Close Steam, BG2EE and InfinityLoader.
2. Run `Setup-BG2HD.exe` from the game root.
3. Select the Core repair option provided by the installer flow.
4. Start the game from Steam and confirm that it reaches the menu.

Repair is intentionally allowed only when the state journal, preserved
`BaldurReal.exe` and vanilla `Baldur.exe` have the exact expected hashes. Any
other layout is foreign and must be diagnosed first.

## Removing BG2 HD Visual Project or returning to vanilla

Uninstall optional content first, then remove Core. A direct WeiDU Core removal
restores BG2 HD Visual Project-owned files, renderer configuration and its shortcut. It restores
the official InfinityLoader shim at `Baldur.exe` and keeps `BaldurReal.exe`. It also
updates the loader mapping so Steam continues to launch EEex normally. This is
the safe default: EEex may be shared with other mods.

To choose the full-vanilla path, run `Uninstall-BG2HD.exe` from the game root
instead. Select option 2 and confirm twice. It first performs the safe BG2 HD Visual Project
removal, then invokes the official `setup-EEex.exe` uninstaller for components
1 and 0, validates their removal, removes the EEex launch guard and atomically
restores original `Baldur.exe`. When the game uses a language not translated by
EEex WeiDU, it temporarily selects `en_US` in `weidu.conf` solely for that
uninstall and restores the original configuration immediately afterwards.

The launcher records EEex provenance when possible. A pre-existing or unknown
EEex installation triggers an additional warning and confirmation before full
removal. If any file has changed outside BG2 HD Visual Project, or EEex cannot be removed and
verified, the helper stops rather than guessing which executable or
configuration should survive.

The full-vanilla path is also the supported save-compatibility test boundary:
create the new save while BG2 HD Visual Project is installed, close the game, run the confirmed
full uninstall, then load/save/reload through Steam. Renaming `Baldur.exe` or
launching `BaldurReal.exe` directly is not an equivalent supported test.
