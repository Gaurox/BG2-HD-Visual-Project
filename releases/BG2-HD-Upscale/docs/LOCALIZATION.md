# Installer and game menu languages

- Supported BG2EE locales: en_US, fr_FR, de_DE, es_ES, it_IT, pl_PL, ru_RU, ko_KR, zh_CN, cs_CZ, pt_BR, uk_UA.
- Graphical installation and uninstallation and console uninstall: automatic uses the BG2EE profile, then a valid WeiDU game locale, then Windows, then English. Choose a language by native name in either graphical tool or press `L` in the console menu. Shared per-user preference: `%LOCALAPPDATA%/BG2HD/InterfaceLanguage.txt`. Console override: `-UiLanguage es_ES`.
- Fresh WeiDU game text: valid `lang/*/dialog.tlk` only. Prefer the BG2EE profile, then Windows, then English, then the first available locale. The graphical installer can override this. Preserve an existing valid `weidu.conf` and the installed mod’s WeiDU index.
- In-game `BG2 HD Options`: automatic follows `Language/Text` in the game profile. The arrows below the menu title select a different menu language and persist `BG2HD/Options Language` in the game profile. Changing this setting leaves the game dialogue language intact.
- Catalog: `bg2hd/tools/bg2hd-locales.txt` (UTF-8, locale order stable). `manifests/languages.json` fixes the WeiDU order. Per-language diagnostics: `bg2hd/tra/*/setup.tra`. Packaging generates translated component labels in each TRA from the release inventory; component IDs remain stable.
- Raw engine, EEex and WeiDU output retains its original language and stays in the journal. `Bg2 HD Beta Test` and `Report a Bug` remain in English as requested for the beta badge.
- For the open beta update use `tools/prepare_beta_localization.py --output <staging>`. This validates catalog coverage, references and the Phase 6B archive. Native-speaker review and in-game layout checks are pending. Do not start the game for package verification.
