# Installer localization

## WeiDU contract

Regenerate the TP2 and package metadata during explicit finalization.

`manifests/languages.json` is authoritative for languages, encoding and review status. English is
loaded first as fallback; the selected TRA is loaded second. The game language and WeiDU language
are independent.

### Change a WeiDU string

1. Read the current identifiers from `bg2hd/tra/english/setup.tra`.
2. Add the same identifier to every `bg2hd/tra/*/setup.tra` in one change.
3. Keep UTF-8 without BOM and do not renumber existing identifiers.
4. Regenerate TP2/package metadata and run Phase 2.

English and French are reviewed. Languages marked `needs-native-review` in the manifest require
native review before public release. Missing translated keys fall back to English, but they still
violate the project contract that every TRA contains the complete current identifier set.

`HANDLE_CHARSETS` is intentionally unused because this package targets BG2EE only.

## Graphical installer plan

Status: planned. Scope: WinForms, BG2 HD setup messages, and WeiDU translation selection.

| Setting | Resolution |
|---|---|
| Installer interface | Offer `Automatique` and the available UI languages by native name. Persist manual choice per Windows user. In automatic mode, start in the Windows UI language, then switch to the detected game language when supported. Fall back to the supported Windows UI language, then English. Re-evaluate when the selected game folder changes. |
| Game language for WeiDU | Keep the valid `lang_dir` from the selected game's `weidu.conf`. On a fresh setup, try the active BG2EE profile language once its source and format are confirmed on the target build. Match against the selected game's `lang/*/dialog.tlk` and preselect it. Otherwise preselect the matching Windows language, then English if available, then the first available TLK. Let the user confirm or change the fresh selection. Preserve the existing `weidu.conf` contract. |
| BG2 HD translation in WeiDU | Keep the mod's recorded language on updates and repairs. For a first install, resolve the game language through the package language catalog, fall back to English, and pass the published WeiDU index. Keep existing `LANGUAGE` declaration order and append new languages. |

- **FR and EN first.** Externalize WinForms strings, including component family and component names, accessible labels, progress, diagnostics, and prompts. Localize BG2 HD messages from the PowerShell backend using message identifiers and arguments. Keep raw WeiDU and EEex output available in the journal. Store catalogs as UTF-8 and use English per missing UI key.
- **Expand to 9.** FR, EN, DE, ES, IT, PL, RU, KO, simplified Chinese. Keep language codes as identifiers and display full language names. Review each added GUI translation and the seven existing WeiDU translations marked `needs-native-review` before public release.
- **Target 12.** Add Brazilian Portuguese, Czech, and Ukrainian after confirming their game locale IDs on the supported BG2EE build. Extend the GUI and TRA catalogs. Register the new WeiDU entries through `manifests/languages.json` and `tools/Generate-BG2HD-Tp2.ps1` during explicit finalization.
- **Implementation points.** `bootstrap/Install-BG2HD-GUI.cs` owns language choice and re-rendering. `bootstrap/BG2HDGuiBackend.cs` carries resolved locales and status codes. `bg2hd/tools/Install-BG2HD.ps1` and `bg2hd/tools/bg2hd-install-selection.ps1` resolve the installed language and WeiDU index. Use the extracted package's catalog when invoking its setup.
- **Targeted verification.** Test Windows/game language mismatch, fresh game with and without a detectable profile, existing `weidu.conf`, existing BG2 HD log, folder switch, manual UI override, and missing translation fallback. Check the complete and custom modes, disabled states, errors and progress at minimum window size and high DPI, including long German labels and Korean/Chinese glyphs. Run Phase 2 when regenerating release metadata and TP2.
