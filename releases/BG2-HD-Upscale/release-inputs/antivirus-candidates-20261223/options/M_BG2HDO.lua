if not EEex_Menu_AddAfterMainFileLoadedListener then return end

EEex_OpenLuaBindings("BG2HDOptions")
local readConfig, saveConfig = BG2HDOptions_ReadConfig, BG2HDOptions_SaveConfig
local readInstallLog = BG2HDOptions_ReadInstallLog
local readContentRequest, queueCinematics = BG2HDOptions_ReadContentRequest, BG2HDOptions_QueueCinematics
if not readConfig or not saveConfig then
    print("[BG2HD Options] Configuration bindings unavailable")
end

BG2HDOptions = {}
local options = BG2HDOptions
local menuName = "BG2HD_OPTIONS"
local buttonTemplate = "BG2HD_OPTIONS_OPEN"
local pages = {
    { "sprites", "spriteInterpolation", "paperdolls", "decor", "effects", "ground", "itemDescriptions" },
    { "mainMenu", "selector", "hud", "atlases" },
    { "maps", "movies", "mapOpening" },
}
local tabNames = { "visuals", "interface", "installation", "animations" }
-- Interpolation reuses the creature sprite catalogue: it needs the HD sprites switch.
local requires = { spriteInterpolation = "sprites" }
local customAnimations = {
    { area = "AR0204", component = 2130, name = "Lake drawbridge" },
    { area = "AR0606", component = 6100, name = "End of Kalah’s illusion" },
    { area = "AR0700", component = 6110, name = "Promenade collapse" },
    { area = "AR1300", component = 1200, name = "de’Arnise drawbridge" },
    { area = "AR1504", component = 3290, name = "Spellhold wall trap" },
    { area = "AR1512", component = 3370, name = "Spellhold block traps" },
    { area = "AR1514", component = 3390, name = "Spellhold moving wall" },
    { area = "AR1607", component = 6120, name = "Saemon’s shipwreck" },
    { area = "AR2100", component = 2650, name = "Underdark shaft trap" },
    { area = "AR2102", component = 2670, name = "Adalon’s transformation" },
    { area = "AR2800", component = 2840, name = "Palace gate" },
    { area = "AR2804", component = 6130, name = "Suldanessellar basin drain" },
    { area = "AR2806", component = 2900, name = "Four vines and three parasites" },
    { area = "AR2900", component = 2920, name = "Five eyes" },
    { area = "AR3017", component = 3920, name = "Carston’s glass dome" },
    { area = "AR3021", component = 3960, name = "Two illithid capsules" },
}
local animationByArea = {}
for _, choice in ipairs(customAnimations) do
    choice.flag = "EnableCustomAnimation" .. choice.area
    animationByArea[choice.area] = choice
end
local animationPageSize = 8
local animationPageCount = math.max(1, math.ceil(#customAnimations / animationPageSize))
local switches = {
    sprites = { component = 4200, flags = { "EnableCreatureSpriteUpscaleTest" } },
    spriteInterpolation = { component = 4200, flags = { "EnableCreatureSpriteInterpolation" } },
    paperdolls = { component = 4210, flags = { "EnablePaperdollQ3mTest" } },
    decor = { flags = { "EnableAreaAnimationX4" } },
    effects = { component = 4100, flags = { "EnableEffectAnimationX4" } },
    ground = { component = 4320, flags = { "EnableGroundItemIconX2" } },
    itemDescriptions = { component = 4310, flags = { "EnableItemDescriptionX4" } },
    mainMenu = { component = 100, flags = { "EnableMainMenuX4Test", "EnableBigLogoX4Test" } },
    selector = { component = 110, flags = { "EnableSelectorX4" } },
    hud = { component = 120, flags = { "EnableGameplayMenusX4" } },
}
local installOnly = { movies = 4300, atlases = 125, mapOpening = 6000 }
local legacySprites = "EnableCreatureSpriteX2Test"
local keys = { legacySprites }
for _, choice in ipairs(customAnimations) do keys[#keys + 1] = choice.flag end
for _, tab in ipairs(pages) do
    for _, name in ipairs(tab) do
        local setting = switches[name]
        if setting then
            for _, flag in ipairs(setting.flags) do keys[#keys + 1] = flag end
        end
    end
end
local keyNames = {}
for _, flag in ipairs(keys) do keyNames[flag:lower()] = flag end

local labels = {
    title = "BG2 HD Options",
    visuals = "Visuals", interface = "Interface", installation = "Installation",
    sprites = "HD Creature Sprites", paperdolls = "HD Inventory Paperdolls",
    decor = "HD Area Animations", effects = "HD Spell Effects", ground = "HD Ground Item Icons",
    itemDescriptions = "HD Item Description Icons",
    mainMenu = "HD Main Menu", selector = "HD Campaign Selector", hud = "HD In-Game UI and HUD",
    atlases = "Additional UI Atlases", atlasHelp = "Follow the interface settings.",
    decorHelp = "Choose individual areas in the installer.",
    maps = "HD Maps", movies = "HD Cinematics", mapOpening = "Fast Local Map Opening",
    animations = "Custom Animations", animationHelp = "Toggle installed scenes. Changes take effect after restart.",
    animationOn = "Enabled", animationOff = "Disabled",
    back = "Back", previous = "Previous", next = "Next",
    mapsHelp = "HD maps cannot be disabled here.",
    mapsRemove = "Uninstall BG2 HD to remove them.",
    installed = "Installed", absent = "Not installed", unknown = "WeiDU status unavailable",
    zones = "Areas installed: %d",
    apply = "Apply", close = "Close",
    applyAfterExit = "Apply after exit",
    contentReady = "Applies after the game closes.",
    contentPending = "Queued. Close the game to apply.",
    contentError = "Change failed. See the content log.",
    ready = "Changes take effect when the game restarts.",
    saved = "Settings saved. Restart the game.",
    readError = "Could not read the BG2 HD configuration.",
    writeError = "Could not save the settings.",
    native = "English", automatic = "Automatic", uiLanguage = "Interface language",
    openOptions = "Open BG2 HD options",
    spriteInterpolation = "30 fps Creature Animation",
    spritesInfo = "Upscaled creatures, characters and monsters. Turning them off also turns off the 30 fps animation.",
    spriteInterpolationInfo = "Smooths HD creature animations with interpolated in-between frames. Requires HD creature sprites.",
    paperdollsInfo = "HD character figures shown in the inventory.",
    decorInfo = "Upscaled animated scenery: water, fire, smoke and more. Areas are chosen in the installer.",
    effectsInfo = "Upscaled spell, projectile and impact effects.",
    groundInfo = "Upscaled icons of items lying on the ground.",
    itemDescriptionsInfo = "Large item pictures shown in item descriptions.",
    mainMenuInfo = "Upscaled main menu background and logo.",
    selectorInfo = "Upscaled campaign selection screen.",
    hudInfo = "Upscaled in-game menus, buttons and HUD.",
    atlasesInfo = "Extra interface pictures installed with the HD interface. They follow the interface settings.",
    mapsInfo = "HD area maps. They cannot be turned off here: uninstall BG2 HD to remove them.",
    moviesInfo = "HD cinematics. The change is applied after the game closes.",
    mapOpeningInfo = "Opens the local area map faster. Managed by the installer.",
    visualsInfo = "Select an option to read its description. Changes take effect when the game restarts.",
    interfaceInfo = "Select an option to read its description. Changes take effect when the game restarts.",
    installationInfo = "Content installed by the installer. Cinematics can be added or removed after the game closes.",
    requiresSprites = "Requires HD creature sprites",
    toApply = "Not applied yet", switchOn = "On", switchOff = "Off",
}

local localeOrder = { "en_US" }
local localized = { en_US = labels }
localeOrder = { "en_US", "fr_FR", "de_DE", "es_ES", "it_IT", "pl_PL", "ru_RU", "ko_KR", "zh_CN", "cs_CZ", "pt_BR", "uk_UA" }
localized = {
    en_US = {
        native = "English",
        automatic = "Automatic",
        uiLanguage = "Interface language",
        gameLanguage = "Game language",
        browse = "Browse…",
        recheck = "Check again",
        complete = "Complete",
        custom = "Custom",
        completeHelp = "Mod core and all available components.",
        customHelp = "Choose which components to install.",
        coreHint = "Core included. Custom scenes add their HD maps.",
        install = "Install BG2 HD",
        finishInstall = "Complete installation",
        journal = "Installation log",
        waiting = "Waiting",
        gameFolder = "Game folder",
        installType = "Installation type",
        progress = "Progress",
        busyWindow = "The BG2 HD installer is already open.",
        searchGame = "Looking for Baldur’s Gate II: Enhanced Edition…",
        chooseFolder = "Select the folder containing Baldur.exe and chitin.key.",
        gameMissing = "Game not found. Select its folder.",
        extract = "Extract the BG2 HD package into the game folder, then check again.",
        checking = "Checking the game and EEex…",
        modInstalled = "BG2 HD installed",
        countInstalled = "BG2 HD · {0}/{1} components installed",
        steamRepaired = "Steam game repaired",
        steamCompatible = "Compatible Steam version",
        vcRequired = "Visual C++ x64 required",
        compatible = "compatible",
        eeexAbsent = "not installed · installation offered",
        eeexInactive = "removed · reinstall available",
        eeexPartial = "Partial installation. Repair EEex and check again.",
        eeexMismatch = "Incompatible installed version.",
        checkFailed = "Check failed. See the log.",
        eeexPrompt = "Download the official EEex {0} installer? Choose No to use a local copy.",
        eeexHow = "In EEex, select the game folder shown above and choose 1 (Minimal).",
        eeexInstaller = "Official EEex installer",
        prepare = "Preparing installation…",
        done = "Installation complete",
        failed = "Installation interrupted",
        refresh = "Refreshing map opening…",
        verify = "Verifying installation…",
        weiduProgress = "WeiDU · Component {0} of {1}",
        repairInProgress = "Repair in progress…",
        uninstall = "Uninstall BG2 HD",
        uninstallJournal = "Uninstall log",
        busyUninstaller = "A BG2 HD window is already open.",
        keepEeexTitle = "Keep EEex",
        restoreVanillaTitle = "Restore the original game",
        continue = "Continue",
        uninstallUnavailable = "No BG2 HD installation available to remove.",
        removingBg2hd = "Removing BG2 HD…",
        restoringVanilla = "Removing EEex and restoring the original game…",
        eeexRetained = "BG2 HD removed. EEex and InfinityLoader retained.",
        vanillaRestored = "Original game restored.",
        vanillaSetupMissing = "setup-EEex.exe is missing from the game folder.",
        closeBeforeUninstall = "Close the game and InfinityLoader before uninstalling.",
        keepEeex = "Remove BG2 HD and keep EEex and InfinityLoader.",
        removeEeex = "Restore the original game. Also removes EEex and may affect other mods.",
        confirmRemove = "Confirm removal of BG2 HD and EEex.",
        eeexOrigin = "EEex may have been installed separately. Continue?",
        cancel = "Cancel",
        choice = "Your choice",
        yesNo = "1 = Yes, 0 = No",
        uninstallDone = "BG2 HD removed.",
        uninstallFailed = "Uninstall interrupted. See the diagnostic output.",
        title = "BG2 HD Options",
        visuals = "Visuals",
        interface = "Interface",
        installation = "Installation",
        sprites = "HD Creature Sprites",
        paperdolls = "HD Inventory Paperdolls",
        decor = "HD Area Animations",
        effects = "HD Spell Effects",
        ground = "HD Ground Item Icons",
        itemDescriptions = "HD Item Description Icons",
        mainMenu = "HD Main Menu",
        selector = "HD Campaign Selector",
        hud = "HD In-Game UI and HUD",
        atlases = "Additional UI Atlases",
        atlasHelp = "Follow the interface settings.",
        decorHelp = "Choose individual areas in the installer.",
        maps = "HD Maps",
        movies = "HD Cinematics",
        mapOpening = "Fast Local Map Opening",
        animations = "Custom Animations",
        animationHelp = "Toggle installed scenes. Restart to apply.",
        animationOn = "Enabled",
        animationOff = "Disabled",
        back = "Back",
        previous = "Previous",
        next = "Next",
        mapsHelp = "HD maps cannot be disabled here.",
        mapsRemove = "Uninstall BG2 HD to remove them.",
        installed = "Installed",
        absent = "Not installed",
        unknown = "WeiDU status unavailable",
        zones = "Areas installed: %d",
        apply = "Apply",
        close = "Close",
        applyAfterExit = "Apply after exit",
        contentReady = "Applies after the game closes.",
        contentPending = "Pending. Close the game to apply.",
        contentError = "Change failed. See the content log.",
        ready = "Restart the game to apply changes.",
        saved = "Settings saved. Restart the game.",
        readError = "Could not read the BG2 HD configuration.",
        writeError = "Could not save the settings.",
        openOptions = "Open BG2 HD options",
        dayNight = "day and night",
        overlay = "technical overlay",
        AR0606 = "Kalah’s illusion",
        AR0700 = "Promenade collapse",
        AR1607 = "Saemon’s shipwreck",
        AR2804 = "Suldanessellar basin",
        AR0204 = "Lake drawbridge",
        AR1300 = "de’Arnise drawbridge",
        AR1504 = "Spellhold wall trap",
        AR1512 = "Spellhold block traps",
        AR1514 = "Spellhold moving wall",
        AR2100 = "Underdark shaft trap",
        AR2102 = "Adalon’s transformation",
        AR2800 = "Palace gate",
        AR2806 = "Four vines and three parasites",
        AR2900 = "Five eyes",
        AR3017 = "Carston’s glass dome",
        AR3021 = "Two illithid capsules",
        core = "BG2 HD Visual Project Core",
        sharedArchive = "Shared area animation archive",
        download = "Download",
        closeGame = "Close the game and InfinityLoader, then try again.",
        unsupportedGame = "This game version is unsupported. Check the game files in Steam.",
        invalidLanguage = "Select a language installed in the game folder.",
        spriteInterpolation = "30 fps Creature Animation",
        spritesInfo = "Upscaled creatures, characters and monsters. Turning them off also turns off the 30 fps animation.",
        spriteInterpolationInfo = "Smooths HD creature animations with interpolated in-between frames. Requires HD creature sprites.",
        paperdollsInfo = "HD character figures shown in the inventory.",
        decorInfo = "Upscaled animated scenery: water, fire, smoke and more. Areas are chosen in the installer.",
        effectsInfo = "Upscaled spell, projectile and impact effects.",
        groundInfo = "Upscaled icons of items lying on the ground.",
        itemDescriptionsInfo = "Large item pictures shown in item descriptions.",
        mainMenuInfo = "Upscaled main menu background and logo.",
        selectorInfo = "Upscaled campaign selection screen.",
        hudInfo = "Upscaled in-game menus, buttons and HUD.",
        atlasesInfo = "Extra interface pictures installed with the HD interface. They follow the interface settings.",
        mapsInfo = "HD area maps. They cannot be turned off here: uninstall BG2 HD to remove them.",
        moviesInfo = "HD cinematics. The change is applied after the game closes.",
        mapOpeningInfo = "Opens the local area map faster. Managed by the installer.",
        visualsInfo = "Select an option to read its description. Changes take effect when the game restarts.",
        interfaceInfo = "Select an option to read its description. Changes take effect when the game restarts.",
        installationInfo = "Content placed by the installer. Cinematics can be added or removed after the game closes.",
        requiresSprites = "Requires HD creature sprites",
        toApply = "Not applied yet",
        switchOn = "On",
        switchOff = "Off",
    },
    fr_FR = {
        native = "Français",
        automatic = "Automatique",
        uiLanguage = "Langue de l’interface",
        gameLanguage = "Langue du jeu",
        browse = "Parcourir…",
        recheck = "Revérifier",
        complete = "Complète",
        custom = "Personnalisée",
        completeHelp = "Core du mod et tous les composants disponibles.",
        customHelp = "Choisissez les composants à installer.",
        coreHint = "Core inclus. Les scènes ajoutent leurs cartes HD.",
        install = "Installer BG2 HD",
        finishInstall = "Compléter l’installation",
        journal = "Journal d’installation",
        waiting = "En attente",
        gameFolder = "Dossier du jeu",
        installType = "Type d’installation",
        progress = "Progression",
        busyWindow = "L’installeur BG2 HD est déjà ouvert.",
        searchGame = "Recherche de Baldur’s Gate II: Enhanced Edition…",
        chooseFolder = "Sélectionnez le dossier contenant Baldur.exe et chitin.key.",
        gameMissing = "Jeu introuvable. Sélectionnez son dossier.",
        extract = "Extrayez le paquet BG2 HD dans le dossier du jeu, puis revérifiez.",
        checking = "Vérification du jeu et d’EEex…",
        modInstalled = "BG2 HD installé",
        countInstalled = "BG2 HD · {0}/{1} composants installés",
        steamRepaired = "Jeu Steam réparé",
        steamCompatible = "Version Steam compatible",
        vcRequired = "Visual C++ x64 requis",
        compatible = "compatible",
        eeexAbsent = "absent · installation proposée",
        eeexInactive = "désinstallé · réinstallation proposée",
        eeexPartial = "Installation partielle. Réparez EEex puis revérifiez.",
        eeexMismatch = "Version installée incompatible.",
        checkFailed = "Vérification impossible. Consultez le journal.",
        eeexPrompt = "Télécharger l’installeur officiel d’EEex {0} ? Choisissez Non pour utiliser une copie locale.",
        eeexHow = "Dans EEex, sélectionnez le dossier du jeu indiqué ci-dessus et choisissez 1 (Minimal).",
        eeexInstaller = "Installeur officiel EEex",
        prepare = "Préparation de l’installation…",
        done = "Installation terminée",
        failed = "Installation interrompue",
        refresh = "Actualisation de l’ouverture des cartes…",
        verify = "Vérification de l’installation…",
        weiduProgress = "WeiDU · Composant {0} sur {1}",
        repairInProgress = "Réparation en cours…",
        uninstall = "Désinstaller BG2 HD",
        uninstallJournal = "Journal de désinstallation",
        busyUninstaller = "Une fenêtre BG2 HD est déjà ouverte.",
        keepEeexTitle = "Conserver EEex",
        restoreVanillaTitle = "Rétablir le jeu d’origine",
        continue = "Continuer",
        uninstallUnavailable = "Aucune installation BG2 HD à désinstaller.",
        removingBg2hd = "Retrait de BG2 HD…",
        restoringVanilla = "Retrait d’EEex et restauration du jeu d’origine…",
        eeexRetained = "BG2 HD retiré. EEex et InfinityLoader conservés.",
        vanillaRestored = "Jeu d’origine rétabli.",
        vanillaSetupMissing = "setup-EEex.exe est absent du dossier du jeu.",
        closeBeforeUninstall = "Fermez le jeu et InfinityLoader avant la désinstallation.",
        keepEeex = "Retirer BG2 HD et conserver EEex et InfinityLoader.",
        removeEeex = "Restaurer le jeu d’origine. Retire aussi EEex et peut affecter d’autres mods.",
        confirmRemove = "Confirmez le retrait de BG2 HD et d’EEex.",
        eeexOrigin = "EEex a peut-être été installé séparément. Continuer ?",
        cancel = "Annuler",
        choice = "Votre choix",
        yesNo = "1 = Oui, 0 = Non",
        uninstallDone = "BG2 HD retiré.",
        uninstallFailed = "Désinstallation interrompue. Consultez le diagnostic.",
        title = "Options BG2 HD",
        visuals = "Graphismes",
        interface = "Interface",
        installation = "Installation",
        sprites = "Sprites HD des créatures",
        paperdolls = "Silhouettes HD d’inventaire",
        decor = "Décors animés HD",
        effects = "Effets de sorts HD",
        ground = "Icônes HD des objets au sol",
        itemDescriptions = "Icônes HD de description des objets",
        mainMenu = "Menu principal HD",
        selector = "Sélecteur de campagne HD",
        hud = "Interface et HUD en jeu HD",
        atlases = "Atlas d’interface supplémentaires",
        atlasHelp = "Suivent les réglages de l’interface.",
        decorHelp = "Choisissez les zones dans l’installeur.",
        maps = "Cartes HD",
        movies = "Cinématiques HD",
        mapOpening = "Ouverture rapide de la carte locale",
        animations = "Animations personnalisées",
        animationHelp = "Activez ou désactivez les scènes installées, puis redémarrez.",
        animationOn = "Activée",
        animationOff = "Désactivée",
        back = "Retour",
        previous = "Précédent",
        next = "Suivant",
        mapsHelp = "Les cartes HD ne peuvent pas être désactivées ici.",
        mapsRemove = "Désinstallez BG2 HD pour les retirer.",
        installed = "Installé",
        absent = "Non installé",
        unknown = "État WeiDU indisponible",
        zones = "Zones installées : %d",
        apply = "Appliquer",
        close = "Fermer",
        applyAfterExit = "Appliquer à la fermeture",
        contentReady = "S’applique à la fermeture du jeu.",
        contentPending = "En attente. Fermez le jeu pour appliquer.",
        contentError = "Échec de la modification. Consultez le journal du contenu.",
        ready = "Redémarrez le jeu pour appliquer les changements.",
        saved = "Réglages enregistrés. Redémarrez le jeu.",
        readError = "Impossible de lire la configuration BG2 HD.",
        writeError = "Impossible d’enregistrer les réglages.",
        openOptions = "Ouvrir les options BG2 HD",
        dayNight = "jour et nuit",
        overlay = "calque technique",
        AR0606 = "Illusion de Kalah",
        AR0700 = "Effondrement de la Promenade",
        AR1607 = "Naufrage de Saemon",
        AR2804 = "Bassin de Suldanessellar",
        AR0204 = "Pont-levis du lac",
        AR1300 = "Pont-levis de de’Arnise",
        AR1504 = "Piège mural de Spellhold",
        AR1512 = "Pièges de blocs de Spellhold",
        AR1514 = "Mur mobile de Spellhold",
        AR2100 = "Piège du puits de l’Ombreterre",
        AR2102 = "Transformation d’Adalon",
        AR2800 = "Porte du palais",
        AR2806 = "Quatre lianes et trois parasites",
        AR2900 = "Cinq yeux",
        AR3017 = "Dôme de verre de Carston",
        AR3021 = "Deux capsules illithids",
        core = "Socle BG2 HD Visual Project",
        sharedArchive = "Archive commune des animations de zone",
        download = "Télécharger",
        closeGame = "Fermez le jeu et InfinityLoader, puis réessayez.",
        unsupportedGame = "Version du jeu incompatible. Vérifiez les fichiers dans Steam.",
        invalidLanguage = "Sélectionnez une langue installée dans le dossier du jeu.",
        spriteInterpolation = "Animation des créatures à 30 i/s",
        spritesInfo = "Créatures, personnages et monstres agrandis. Les désactiver désactive aussi l’animation à 30 i/s.",
        spriteInterpolationInfo = "Fluidifie les animations des créatures HD avec des images intermédiaires interpolées. Nécessite les sprites HD des créatures.",
        paperdollsInfo = "Figurines HD des personnages dans l’inventaire.",
        decorInfo = "Décors animés agrandis : eau, feu, fumée, etc. Les zones se choisissent dans l’installeur.",
        effectsInfo = "Effets de sorts, de projectiles et d’impacts agrandis.",
        groundInfo = "Icônes agrandies des objets posés au sol.",
        itemDescriptionsInfo = "Grandes images des objets dans leurs descriptions.",
        mainMenuInfo = "Fond et logo du menu principal agrandis.",
        selectorInfo = "Écran de choix de campagne agrandi.",
        hudInfo = "Menus, boutons et interface de jeu agrandis.",
        atlasesInfo = "Images d’interface supplémentaires installées avec l’interface HD. Elles suivent les réglages de l’interface.",
        mapsInfo = "Cartes HD des zones. Elles ne se désactivent pas ici : désinstallez BG2 HD pour les retirer.",
        moviesInfo = "Cinématiques HD. Le changement s’applique après la fermeture du jeu.",
        mapOpeningInfo = "Ouvre plus vite la carte de la zone. Géré par l’installeur.",
        visualsInfo = "Sélectionnez une option pour lire sa description. Les changements prennent effet au redémarrage du jeu.",
        interfaceInfo = "Sélectionnez une option pour lire sa description. Les changements prennent effet au redémarrage du jeu.",
        installationInfo = "Contenu posé par l’installeur. Les cinématiques peuvent être ajoutées ou retirées après la fermeture du jeu.",
        requiresSprites = "Nécessite les sprites HD des créatures",
        toApply = "Pas encore appliqué",
        switchOn = "Activé",
        switchOff = "Désactivé",
    },
    de_DE = {
        native = "Deutsch",
        automatic = "Automatisch",
        uiLanguage = "Oberflächensprache",
        gameLanguage = "Spielsprache",
        browse = "Durchsuchen…",
        recheck = "Erneut prüfen",
        complete = "Vollständig",
        custom = "Benutzerdefiniert",
        completeHelp = "Mod-Kern und alle verfügbaren Komponenten.",
        customHelp = "Komponenten für die Installation auswählen.",
        coreHint = "Kern enthalten. Szenen fügen ihre HD-Karten hinzu.",
        install = "BG2 HD installieren",
        finishInstall = "Installation abschließen",
        journal = "Installationsprotokoll",
        waiting = "Warten",
        gameFolder = "Spielordner",
        installType = "Installationstyp",
        progress = "Fortschritt",
        busyWindow = "Das BG2-HD-Installationsprogramm ist bereits geöffnet.",
        searchGame = "Suche nach Baldur’s Gate II: Enhanced Edition…",
        chooseFolder = "Ordner mit Baldur.exe und chitin.key auswählen.",
        gameMissing = "Spiel nicht gefunden. Ordner auswählen.",
        extract = "BG2 HD in den Spielordner entpacken und erneut prüfen.",
        checking = "Spiel und EEex werden geprüft…",
        modInstalled = "BG2 HD installiert",
        countInstalled = "BG2 HD · {0}/{1} Komponenten installiert",
        steamRepaired = "Steam-Spiel repariert",
        steamCompatible = "Kompatible Steam-Version",
        vcRequired = "Visual C++ x64 erforderlich",
        compatible = "kompatibel",
        eeexAbsent = "fehlt · Installation verfügbar",
        eeexInactive = "entfernt · Neuinstallation verfügbar",
        eeexPartial = "Teilinstallation. EEex reparieren und erneut prüfen.",
        eeexMismatch = "Installierte Version nicht kompatibel.",
        checkFailed = "Prüfung fehlgeschlagen. Siehe Protokoll.",
        eeexPrompt = "Offiziellen EEex-{0}-Installer herunterladen? Nein verwendet eine lokale Kopie.",
        eeexHow = "In EEex den oben angezeigten Spielordner und 1 (Minimal) auswählen.",
        eeexInstaller = "Offizieller EEex-Installer",
        prepare = "Installation wird vorbereitet…",
        done = "Installation abgeschlossen",
        failed = "Installation unterbrochen",
        refresh = "Kartenladefunktion wird aktualisiert…",
        verify = "Installation wird geprüft…",
        weiduProgress = "WeiDU · Komponente {0} von {1}",
        repairInProgress = "Reparatur läuft…",
        uninstall = "BG2 HD deinstallieren",
        uninstallJournal = "Deinstallationsprotokoll",
        busyUninstaller = "Ein BG2-HD-Fenster ist bereits geöffnet.",
        keepEeexTitle = "EEex beibehalten",
        restoreVanillaTitle = "Originalspiel wiederherstellen",
        continue = "Weiter",
        uninstallUnavailable = "Keine BG2-HD-Installation zur Deinstallation gefunden.",
        removingBg2hd = "BG2 HD wird entfernt…",
        restoringVanilla = "EEex wird entfernt und das Originalspiel wiederhergestellt…",
        eeexRetained = "BG2 HD entfernt. EEex und InfinityLoader bleiben erhalten.",
        vanillaRestored = "Originalspiel wiederhergestellt.",
        vanillaSetupMissing = "setup-EEex.exe fehlt im Spielordner.",
        closeBeforeUninstall = "Spiel und InfinityLoader vor der Deinstallation schließen.",
        keepEeex = "BG2 HD entfernen, EEex und InfinityLoader beibehalten.",
        removeEeex = "Originalspiel wiederherstellen. Entfernt auch EEex und kann andere Mods beeinträchtigen.",
        confirmRemove = "Entfernen von BG2 HD und EEex bestätigen.",
        eeexOrigin = "EEex wurde möglicherweise separat installiert. Fortfahren?",
        cancel = "Abbrechen",
        choice = "Ihre Auswahl",
        yesNo = "1 = Ja, 0 = Nein",
        uninstallDone = "BG2 HD entfernt.",
        uninstallFailed = "Deinstallation unterbrochen. Siehe Diagnoseausgabe.",
        title = "BG2-HD-Optionen",
        visuals = "Grafik",
        interface = "Oberfläche",
        installation = "Installation",
        sprites = "HD-Kreaturensprites",
        paperdolls = "HD-Inventarfiguren",
        decor = "HD-Gebietsanimationen",
        effects = "HD-Zaubereffekte",
        ground = "HD-Bodensymbole",
        itemDescriptions = "HD-Symbole in Gegenstandsbeschreibungen",
        mainMenu = "HD-Hauptmenü",
        selector = "HD-Kampagnenauswahl",
        hud = "HD-Spieloberfläche und HUD",
        atlases = "Zusätzliche Oberflächenatlanten",
        atlasHelp = "Folgen den Oberflächeneinstellungen.",
        decorHelp = "Gebiete im Installer auswählen.",
        maps = "HD-Karten",
        movies = "HD-Filmsequenzen",
        mapOpening = "Lokale Karte schneller öffnen",
        animations = "Eigene Animationen",
        animationHelp = "Installierte Szenen umschalten. Danach neu starten.",
        animationOn = "Aktiv",
        animationOff = "Inaktiv",
        back = "Zurück",
        previous = "Zurück",
        next = "Weiter",
        mapsHelp = "HD-Karten lassen sich hier nicht deaktivieren.",
        mapsRemove = "Zum Entfernen BG2 HD deinstallieren.",
        installed = "Installiert",
        absent = "Nicht installiert",
        unknown = "WeiDU-Status nicht verfügbar",
        zones = "Installierte Gebiete: %d",
        apply = "Anwenden",
        close = "Schließen",
        applyAfterExit = "Nach Beenden anwenden",
        contentReady = "Wird nach Spielende angewandt.",
        contentPending = "Ausstehend. Spiel zum Anwenden beenden.",
        contentError = "Änderung fehlgeschlagen. Siehe Inhaltsprotokoll.",
        ready = "Spiel neu starten, um Änderungen anzuwenden.",
        saved = "Gespeichert. Spiel neu starten.",
        readError = "BG2-HD-Konfiguration konnte nicht gelesen werden.",
        writeError = "Einstellungen konnten nicht gespeichert werden.",
        openOptions = "BG2-HD-Optionen öffnen",
        dayNight = "Tag und Nacht",
        overlay = "technische Überlagerung",
        AR0606 = "Kalahs Illusion",
        AR0700 = "Einsturz der Promenade",
        AR1607 = "Saemons Schiffbruch",
        AR2804 = "Becken von Suldanessellar",
        AR0204 = "Zugbrücke am See",
        AR1300 = "Zugbrücke der de’Arnise",
        AR1504 = "Wandfalle der Zauberfeste",
        AR1512 = "Blockfallen der Zauberfeste",
        AR1514 = "Bewegliche Wand der Zauberfeste",
        AR2100 = "Schachtfalle im Unterreich",
        AR2102 = "Adalons Verwandlung",
        AR2800 = "Palasttor",
        AR2806 = "Vier Ranken und drei Parasiten",
        AR2900 = "Fünf Augen",
        AR3017 = "Carstons Glaskuppel",
        AR3021 = "Zwei Illithidenkapseln",
        core = "BG2 HD Visual Project – Kern",
        sharedArchive = "Gemeinsames Gebietsanimationsarchiv",
        download = "Herunterladen",
        closeGame = "Spiel und InfinityLoader schließen und erneut versuchen.",
        unsupportedGame = "Diese Spielversion wird nicht unterstützt. Spieldateien in Steam prüfen.",
        invalidLanguage = "Eine im Spielordner installierte Sprache auswählen.",
        spriteInterpolation = "Kreaturenanimation mit 30 fps",
        spritesInfo = "Hochskalierte Kreaturen, Figuren und Monster. Beim Ausschalten wird auch die 30-fps-Animation ausgeschaltet.",
        spriteInterpolationInfo = "Glättet HD-Kreaturenanimationen mit interpolierten Zwischenbildern. Erfordert HD-Kreaturensprites.",
        paperdollsInfo = "HD-Figuren der Charaktere im Inventar.",
        decorInfo = "Hochskalierte animierte Kulissen: Wasser, Feuer, Rauch und mehr. Gebiete werden im Installer gewählt.",
        effectsInfo = "Hochskalierte Zauber-, Projektil- und Treffereffekte.",
        groundInfo = "Hochskalierte Symbole von Gegenständen am Boden.",
        itemDescriptionsInfo = "Große Gegenstandsbilder in den Beschreibungen.",
        mainMenuInfo = "Hochskalierter Hintergrund und Logo des Hauptmenüs.",
        selectorInfo = "Hochskalierter Kampagnenauswahlbildschirm.",
        hudInfo = "Hochskalierte Spielmenüs, Schaltflächen und HUD.",
        atlasesInfo = "Zusätzliche Oberflächenbilder, die mit der HD-Oberfläche installiert werden. Sie folgen den Oberflächeneinstellungen.",
        mapsInfo = "HD-Gebietskarten. Sie lassen sich hier nicht abschalten: BG2 HD deinstallieren, um sie zu entfernen.",
        moviesInfo = "HD-Zwischensequenzen. Die Änderung wird nach dem Schließen des Spiels übernommen.",
        mapOpeningInfo = "Öffnet die Gebietskarte schneller. Wird vom Installer verwaltet.",
        visualsInfo = "Wähle eine Option, um ihre Beschreibung zu lesen. Änderungen gelten nach dem Neustart des Spiels.",
        interfaceInfo = "Wähle eine Option, um ihre Beschreibung zu lesen. Änderungen gelten nach dem Neustart des Spiels.",
        installationInfo = "Vom Installer abgelegte Inhalte. Zwischensequenzen können nach dem Schließen des Spiels hinzugefügt oder entfernt werden.",
        requiresSprites = "Erfordert HD-Kreaturensprites",
        toApply = "Noch nicht übernommen",
        switchOn = "Ein",
        switchOff = "Aus",
    },
    es_ES = {
        native = "Español",
        automatic = "Automático",
        uiLanguage = "Idioma de la interfaz",
        gameLanguage = "Idioma del juego",
        browse = "Examinar…",
        recheck = "Volver a comprobar",
        complete = "Completa",
        custom = "Personalizada",
        completeHelp = "Núcleo del mod y todos los componentes disponibles.",
        customHelp = "Elige los componentes que deseas instalar.",
        coreHint = "Núcleo incluido. Las escenas añaden sus mapas HD.",
        install = "Instalar BG2 HD",
        finishInstall = "Completar la instalación",
        journal = "Registro de instalación",
        waiting = "En espera",
        gameFolder = "Carpeta del juego",
        installType = "Tipo de instalación",
        progress = "Progreso",
        busyWindow = "El instalador de BG2 HD ya está abierto.",
        searchGame = "Buscando Baldur’s Gate II: Enhanced Edition…",
        chooseFolder = "Selecciona la carpeta que contiene Baldur.exe y chitin.key.",
        gameMissing = "No se encuentra el juego. Selecciona su carpeta.",
        extract = "Extrae BG2 HD en la carpeta del juego y vuelve a comprobar.",
        checking = "Comprobando el juego y EEex…",
        modInstalled = "BG2 HD instalado",
        countInstalled = "BG2 HD · {0}/{1} componentes instalados",
        steamRepaired = "Juego de Steam reparado",
        steamCompatible = "Versión de Steam compatible",
        vcRequired = "Se requiere Visual C++ x64",
        compatible = "compatible",
        eeexAbsent = "ausente · instalación disponible",
        eeexInactive = "desinstalado · reinstalación disponible",
        eeexPartial = "Instalación parcial. Repara EEex y vuelve a comprobar.",
        eeexMismatch = "Versión instalada incompatible.",
        checkFailed = "Falló la comprobación. Consulta el registro.",
        eeexPrompt = "¿Descargar el instalador oficial de EEex {0}? Elige No para usar una copia local.",
        eeexHow = "En EEex, selecciona la carpeta del juego indicada arriba y elige 1 (Minimal).",
        eeexInstaller = "Instalador oficial de EEex",
        prepare = "Preparando la instalación…",
        done = "Instalación completada",
        failed = "Instalación interrumpida",
        refresh = "Actualizando la apertura de mapas…",
        verify = "Verificando la instalación…",
        weiduProgress = "WeiDU · Componente {0} de {1}",
        repairInProgress = "Reparación en curso…",
        uninstall = "Desinstalar BG2 HD",
        uninstallJournal = "Registro de desinstalación",
        busyUninstaller = "Ya hay una ventana de BG2 HD abierta.",
        keepEeexTitle = "Conservar EEex",
        restoreVanillaTitle = "Restaurar el juego original",
        continue = "Continuar",
        uninstallUnavailable = "No hay ninguna instalación de BG2 HD que desinstalar.",
        removingBg2hd = "Eliminando BG2 HD…",
        restoringVanilla = "Eliminando EEex y restaurando el juego original…",
        eeexRetained = "BG2 HD eliminado. Se conservan EEex e InfinityLoader.",
        vanillaRestored = "Se ha restaurado el juego original.",
        vanillaSetupMissing = "Falta setup-EEex.exe en la carpeta del juego.",
        closeBeforeUninstall = "Cierra el juego e InfinityLoader antes de desinstalar.",
        keepEeex = "Quitar BG2 HD y conservar EEex e InfinityLoader.",
        removeEeex = "Restaurar el juego original. También elimina EEex y puede afectar a otros mods.",
        confirmRemove = "Confirma la eliminación de BG2 HD y EEex.",
        eeexOrigin = "Puede que EEex se instalara por separado. ¿Continuar?",
        cancel = "Cancelar",
        choice = "Tu elección",
        yesNo = "1 = Sí, 0 = No",
        uninstallDone = "BG2 HD eliminado.",
        uninstallFailed = "Desinstalación interrumpida. Consulta el diagnóstico.",
        title = "Opciones de BG2 HD",
        visuals = "Gráficos",
        interface = "Interfaz",
        installation = "Instalación",
        sprites = "Sprites HD de criaturas",
        paperdolls = "Figuras HD del inventario",
        decor = "Animaciones HD de zona",
        effects = "Efectos HD de hechizos",
        ground = "Iconos HD de objetos en el suelo",
        itemDescriptions = "Iconos HD de descripción de objetos",
        mainMenu = "Menú principal HD",
        selector = "Selector de campaña HD",
        hud = "Interfaz y HUD HD",
        atlases = "Atlas adicionales de interfaz",
        atlasHelp = "Siguen los ajustes de interfaz.",
        decorHelp = "Elige las zonas en el instalador.",
        maps = "Mapas HD",
        movies = "Cinemáticas HD",
        mapOpening = "Apertura rápida del mapa local",
        animations = "Animaciones personalizadas",
        animationHelp = "Activa o desactiva escenas instaladas y reinicia.",
        animationOn = "Activada",
        animationOff = "Desactivada",
        back = "Volver",
        previous = "Anterior",
        next = "Siguiente",
        mapsHelp = "Aquí no puedes desactivar los mapas HD.",
        mapsRemove = "Desinstala BG2 HD para quitarlos.",
        installed = "Instalado",
        absent = "No instalado",
        unknown = "Estado de WeiDU no disponible",
        zones = "Zonas instaladas: %d",
        apply = "Aplicar",
        close = "Cerrar",
        applyAfterExit = "Aplicar al salir",
        contentReady = "Se aplica al cerrar el juego.",
        contentPending = "Pendiente. Cierra el juego para aplicar.",
        contentError = "Falló el cambio. Consulta el registro de contenido.",
        ready = "Reinicia el juego para aplicar los cambios.",
        saved = "Ajustes guardados. Reinicia el juego.",
        readError = "No se pudo leer la configuración de BG2 HD.",
        writeError = "No se pudieron guardar los ajustes.",
        openOptions = "Abrir las opciones de BG2 HD",
        dayNight = "día y noche",
        overlay = "capa técnica",
        AR0606 = "Ilusión de Kalah",
        AR0700 = "Derrumbe del paseo",
        AR1607 = "Naufragio de Saemon",
        AR2804 = "Estanque de Suldanessellar",
        AR0204 = "Puente levadizo del lago",
        AR1300 = "Puente levadizo de los de’Arnise",
        AR1504 = "Trampa de pared de Spellhold",
        AR1512 = "Trampas de bloques de Spellhold",
        AR1514 = "Muro móvil de Spellhold",
        AR2100 = "Trampa del pozo de la Infraoscuridad",
        AR2102 = "Transformación de Adalon",
        AR2800 = "Puerta del palacio",
        AR2806 = "Cuatro lianas y tres parásitos",
        AR2900 = "Cinco ojos",
        AR3017 = "Cúpula de cristal de Carston",
        AR3021 = "Dos cápsulas ilítidas",
        core = "Núcleo de BG2 HD Visual Project",
        sharedArchive = "Archivo compartido de animaciones de zona",
        download = "Descargar",
        closeGame = "Cierra el juego e InfinityLoader y vuelve a intentarlo.",
        unsupportedGame = "Versión del juego no compatible. Comprueba los archivos en Steam.",
        invalidLanguage = "Selecciona un idioma instalado en la carpeta del juego.",
        spriteInterpolation = "Animación de criaturas a 30 fps",
        spritesInfo = "Criaturas, personajes y monstruos escalados. Al desactivarlos también se desactiva la animación a 30 fps.",
        spriteInterpolationInfo = "Suaviza las animaciones de criaturas HD con fotogramas intermedios interpolados. Requiere los sprites HD de criaturas.",
        paperdollsInfo = "Figuras HD de los personajes en el inventario.",
        decorInfo = "Escenarios animados escalados: agua, fuego, humo y más. Las zonas se eligen en el instalador.",
        effectsInfo = "Efectos de hechizos, proyectiles e impactos escalados.",
        groundInfo = "Iconos escalados de los objetos en el suelo.",
        itemDescriptionsInfo = "Imágenes grandes de objetos en sus descripciones.",
        mainMenuInfo = "Fondo y logotipo del menú principal escalados.",
        selectorInfo = "Pantalla de selección de campaña escalada.",
        hudInfo = "Menús, botones e interfaz de juego escalados.",
        atlasesInfo = "Imágenes de interfaz adicionales instaladas con la interfaz HD. Siguen los ajustes de interfaz.",
        mapsInfo = "Mapas HD de las zonas. No se pueden desactivar aquí: desinstala BG2 HD para quitarlos.",
        moviesInfo = "Cinemáticas HD. El cambio se aplica al cerrar el juego.",
        mapOpeningInfo = "Abre más rápido el mapa de la zona. Lo gestiona el instalador.",
        visualsInfo = "Selecciona una opción para leer su descripción. Los cambios se aplican al reiniciar el juego.",
        interfaceInfo = "Selecciona una opción para leer su descripción. Los cambios se aplican al reiniciar el juego.",
        installationInfo = "Contenido colocado por el instalador. Las cinemáticas se pueden añadir o quitar al cerrar el juego.",
        requiresSprites = "Requiere los sprites HD de criaturas",
        toApply = "Aún sin aplicar",
        switchOn = "Activado",
        switchOff = "Desactivado",
    },
    it_IT = {
        native = "Italiano",
        automatic = "Automatico",
        uiLanguage = "Lingua dell’interfaccia",
        gameLanguage = "Lingua del gioco",
        browse = "Sfoglia…",
        recheck = "Verifica di nuovo",
        complete = "Completa",
        custom = "Personalizzata",
        completeHelp = "Nucleo della mod e tutti i componenti disponibili.",
        customHelp = "Scegli i componenti da installare.",
        coreHint = "Nucleo incluso. Le scene aggiungono le mappe HD.",
        install = "Installa BG2 HD",
        finishInstall = "Completa l’installazione",
        journal = "Registro di installazione",
        waiting = "In attesa",
        gameFolder = "Cartella del gioco",
        installType = "Tipo di installazione",
        progress = "Avanzamento",
        busyWindow = "Il programma di installazione di BG2 HD è già aperto.",
        searchGame = "Ricerca di Baldur’s Gate II: Enhanced Edition…",
        chooseFolder = "Seleziona la cartella con Baldur.exe e chitin.key.",
        gameMissing = "Gioco non trovato. Seleziona la sua cartella.",
        extract = "Estrai BG2 HD nella cartella del gioco e verifica di nuovo.",
        checking = "Verifica del gioco e di EEex…",
        modInstalled = "BG2 HD installato",
        countInstalled = "BG2 HD · {0}/{1} componenti installati",
        steamRepaired = "Gioco Steam riparato",
        steamCompatible = "Versione Steam compatibile",
        vcRequired = "Visual C++ x64 richiesto",
        compatible = "compatibile",
        eeexAbsent = "assente · installazione disponibile",
        eeexInactive = "rimosso · reinstallazione disponibile",
        eeexPartial = "Installazione parziale. Ripara EEex e verifica di nuovo.",
        eeexMismatch = "Versione installata incompatibile.",
        checkFailed = "Verifica non riuscita. Consulta il registro.",
        eeexPrompt = "Scaricare il programma ufficiale di EEex {0}? Scegli No per usare una copia locale.",
        eeexHow = "In EEex, seleziona la cartella di gioco indicata sopra e scegli 1 (Minimal).",
        eeexInstaller = "Programma ufficiale di EEex",
        prepare = "Preparazione dell’installazione…",
        done = "Installazione completata",
        failed = "Installazione interrotta",
        refresh = "Aggiornamento dell’apertura delle mappe…",
        verify = "Verifica dell’installazione…",
        weiduProgress = "WeiDU · Componente {0} di {1}",
        repairInProgress = "Riparazione in corso…",
        uninstall = "Disinstalla BG2 HD",
        uninstallJournal = "Registro di disinstallazione",
        busyUninstaller = "È già aperta una finestra di BG2 HD.",
        keepEeexTitle = "Mantieni EEex",
        restoreVanillaTitle = "Ripristina il gioco originale",
        continue = "Continua",
        uninstallUnavailable = "Nessuna installazione di BG2 HD da rimuovere.",
        removingBg2hd = "Rimozione di BG2 HD…",
        restoringVanilla = "Rimozione di EEex e ripristino del gioco originale…",
        eeexRetained = "BG2 HD rimosso. EEex e InfinityLoader sono stati mantenuti.",
        vanillaRestored = "Gioco originale ripristinato.",
        vanillaSetupMissing = "setup-EEex.exe manca nella cartella del gioco.",
        closeBeforeUninstall = "Chiudi il gioco e InfinityLoader prima di disinstallare.",
        keepEeex = "Rimuovi BG2 HD e mantieni EEex e InfinityLoader.",
        removeEeex = "Ripristina il gioco originale. Rimuove anche EEex e può influire su altre mod.",
        confirmRemove = "Conferma la rimozione di BG2 HD ed EEex.",
        eeexOrigin = "EEex potrebbe essere stato installato separatamente. Continuare?",
        cancel = "Annulla",
        choice = "Scelta",
        yesNo = "1 = Sì, 0 = No",
        uninstallDone = "BG2 HD rimosso.",
        uninstallFailed = "Disinstallazione interrotta. Consulta la diagnostica.",
        title = "Opzioni di BG2 HD",
        visuals = "Grafica",
        interface = "Interfaccia",
        installation = "Installazione",
        sprites = "Sprite HD delle creature",
        paperdolls = "Figure HD dell’inventario",
        decor = "Animazioni HD delle aree",
        effects = "Effetti HD degli incantesimi",
        ground = "Icone HD degli oggetti a terra",
        itemDescriptions = "Icone HD delle descrizioni degli oggetti",
        mainMenu = "Menu principale HD",
        selector = "Selettore campagne HD",
        hud = "Interfaccia e HUD HD",
        atlases = "Atlanti aggiuntivi dell’interfaccia",
        atlasHelp = "Seguono le impostazioni dell’interfaccia.",
        decorHelp = "Scegli le aree nel programma di installazione.",
        maps = "Mappe HD",
        movies = "Filmati HD",
        mapOpening = "Apertura rapida della mappa locale",
        animations = "Animazioni personalizzate",
        animationHelp = "Attiva o disattiva le scene installate e riavvia.",
        animationOn = "Attiva",
        animationOff = "Disattiva",
        back = "Indietro",
        previous = "Precedente",
        next = "Successiva",
        mapsHelp = "Non puoi disattivare qui le mappe HD.",
        mapsRemove = "Disinstalla BG2 HD per rimuoverle.",
        installed = "Installato",
        absent = "Non installato",
        unknown = "Stato WeiDU non disponibile",
        zones = "Aree installate: %d",
        apply = "Applica",
        close = "Chiudi",
        applyAfterExit = "Applica all’uscita",
        contentReady = "Si applica alla chiusura del gioco.",
        contentPending = "In attesa. Chiudi il gioco per applicare.",
        contentError = "Modifica non riuscita. Consulta il registro dei contenuti.",
        ready = "Riavvia il gioco per applicare le modifiche.",
        saved = "Impostazioni salvate. Riavvia il gioco.",
        readError = "Impossibile leggere la configurazione di BG2 HD.",
        writeError = "Impossibile salvare le impostazioni.",
        openOptions = "Apri le opzioni di BG2 HD",
        dayNight = "giorno e notte",
        overlay = "livello tecnico",
        AR0606 = "Illusione di Kalah",
        AR0700 = "Crollo della Promenade",
        AR1607 = "Naufragio di Saemon",
        AR2804 = "Vasca di Suldanessellar",
        AR0204 = "Ponte levatoio del lago",
        AR1300 = "Ponte levatoio dei de’Arnise",
        AR1504 = "Trappola a parete di Spellhold",
        AR1512 = "Trappole a blocchi di Spellhold",
        AR1514 = "Parete mobile di Spellhold",
        AR2100 = "Trappola del pozzo del Sottosuolo",
        AR2102 = "Trasformazione di Adalon",
        AR2800 = "Porta del palazzo",
        AR2806 = "Quattro liane e tre parassiti",
        AR2900 = "Cinque occhi",
        AR3017 = "Cupola di vetro di Carston",
        AR3021 = "Due capsule illithid",
        core = "Nucleo di BG2 HD Visual Project",
        sharedArchive = "Archivio condiviso delle animazioni di area",
        download = "Scarica",
        closeGame = "Chiudi il gioco e InfinityLoader e riprova.",
        unsupportedGame = "Versione del gioco non supportata. Verifica i file in Steam.",
        invalidLanguage = "Seleziona una lingua installata nella cartella del gioco.",
        spriteInterpolation = "Animazione creature a 30 fps",
        spritesInfo = "Creature, personaggi e mostri ingranditi. Disattivandoli si disattiva anche l’animazione a 30 fps.",
        spriteInterpolationInfo = "Rende più fluide le animazioni delle creature HD con fotogrammi intermedi interpolati. Richiede gli sprite HD delle creature.",
        paperdollsInfo = "Figure HD dei personaggi nell’inventario.",
        decorInfo = "Scenari animati ingranditi: acqua, fuoco, fumo e altro. Le aree si scelgono nel programma di installazione.",
        effectsInfo = "Effetti di incantesimi, proiettili e impatti ingranditi.",
        groundInfo = "Icone ingrandite degli oggetti a terra.",
        itemDescriptionsInfo = "Immagini grandi degli oggetti nelle descrizioni.",
        mainMenuInfo = "Sfondo e logo del menu principale ingranditi.",
        selectorInfo = "Schermata di selezione della campagna ingrandita.",
        hudInfo = "Menu, pulsanti e HUD di gioco ingranditi.",
        atlasesInfo = "Immagini aggiuntive dell’interfaccia installate con l’interfaccia HD. Seguono le impostazioni dell’interfaccia.",
        mapsInfo = "Mappe HD delle aree. Non si possono disattivare qui: disinstalla BG2 HD per rimuoverle.",
        moviesInfo = "Filmati HD. La modifica si applica dopo la chiusura del gioco.",
        mapOpeningInfo = "Apre più velocemente la mappa dell’area. Gestito dal programma di installazione.",
        visualsInfo = "Seleziona un’opzione per leggerne la descrizione. Le modifiche hanno effetto al riavvio del gioco.",
        interfaceInfo = "Seleziona un’opzione per leggerne la descrizione. Le modifiche hanno effetto al riavvio del gioco.",
        installationInfo = "Contenuti posati dal programma di installazione. I filmati si possono aggiungere o rimuovere dopo la chiusura del gioco.",
        requiresSprites = "Richiede gli sprite HD delle creature",
        toApply = "Non ancora applicato",
        switchOn = "Attivo",
        switchOff = "Disattivo",
    },
    pl_PL = {
        native = "Polski",
        automatic = "Automatycznie",
        uiLanguage = "Język interfejsu",
        gameLanguage = "Język gry",
        browse = "Przeglądaj…",
        recheck = "Sprawdź ponownie",
        complete = "Pełna",
        custom = "Niestandardowa",
        completeHelp = "Rdzeń moda i wszystkie dostępne składniki.",
        customHelp = "Wybierz składniki do zainstalowania.",
        coreHint = "Rdzeń w zestawie. Sceny dodają swoje mapy HD.",
        install = "Zainstaluj BG2 HD",
        finishInstall = "Dokończ instalację",
        journal = "Dziennik instalacji",
        waiting = "Oczekiwanie",
        gameFolder = "Folder gry",
        installType = "Typ instalacji",
        progress = "Postęp",
        busyWindow = "Instalator BG2 HD jest już otwarty.",
        searchGame = "Wyszukiwanie Baldur’s Gate II: Enhanced Edition…",
        chooseFolder = "Wybierz folder zawierający Baldur.exe i chitin.key.",
        gameMissing = "Nie znaleziono gry. Wybierz jej folder.",
        extract = "Wypakuj BG2 HD do folderu gry i sprawdź ponownie.",
        checking = "Sprawdzanie gry i EEex…",
        modInstalled = "BG2 HD zainstalowany",
        countInstalled = "BG2 HD · zainstalowano {0}/{1} składników",
        steamRepaired = "Gra Steam naprawiona",
        steamCompatible = "Zgodna wersja Steam",
        vcRequired = "Wymagany Visual C++ x64",
        compatible = "zgodny",
        eeexAbsent = "brak · można zainstalować",
        eeexInactive = "usunięty · można zainstalować ponownie",
        eeexPartial = "Instalacja częściowa. Napraw EEex i sprawdź ponownie.",
        eeexMismatch = "Niezgodna zainstalowana wersja.",
        checkFailed = "Nie udało się sprawdzić. Zobacz dziennik.",
        eeexPrompt = "Pobrać oficjalny instalator EEex {0}? Wybierz Nie, aby użyć lokalnej kopii.",
        eeexHow = "W EEex wybierz powyższy folder gry i opcję 1 (Minimal).",
        eeexInstaller = "Oficjalny instalator EEex",
        prepare = "Przygotowywanie instalacji…",
        done = "Instalacja zakończona",
        failed = "Instalacja przerwana",
        refresh = "Aktualizowanie otwierania map…",
        verify = "Sprawdzanie instalacji…",
        weiduProgress = "WeiDU · Składnik {0} z {1}",
        repairInProgress = "Trwa naprawa…",
        uninstall = "Odinstaluj BG2 HD",
        uninstallJournal = "Dziennik odinstalowania",
        busyUninstaller = "Okno BG2 HD jest już otwarte.",
        keepEeexTitle = "Zachowaj EEex",
        restoreVanillaTitle = "Przywróć oryginalną grę",
        continue = "Kontynuuj",
        uninstallUnavailable = "Brak instalacji BG2 HD do usunięcia.",
        removingBg2hd = "Usuwanie BG2 HD…",
        restoringVanilla = "Usuwanie EEex i przywracanie oryginalnej gry…",
        eeexRetained = "Usunięto BG2 HD. Zachowano EEex i InfinityLoader.",
        vanillaRestored = "Przywrócono oryginalną grę.",
        vanillaSetupMissing = "Brak pliku setup-EEex.exe w folderze gry.",
        closeBeforeUninstall = "Zamknij grę i InfinityLoader przed odinstalowaniem.",
        keepEeex = "Usuń BG2 HD, zachowując EEex i InfinityLoader.",
        removeEeex = "Przywróć oryginalną grę. Usuwa też EEex i może wpłynąć na inne mody.",
        confirmRemove = "Potwierdź usunięcie BG2 HD i EEex.",
        eeexOrigin = "EEex mógł zostać zainstalowany osobno. Kontynuować?",
        cancel = "Anuluj",
        choice = "Twój wybór",
        yesNo = "1 = Tak, 0 = Nie",
        uninstallDone = "BG2 HD usunięty.",
        uninstallFailed = "Odinstalowanie przerwane. Sprawdź diagnostykę.",
        title = "Opcje BG2 HD",
        visuals = "Grafika",
        interface = "Interfejs",
        installation = "Instalacja",
        sprites = "Sprite’y HD stworzeń",
        paperdolls = "Sylwetki HD w ekwipunku",
        decor = "Animacje HD obszarów",
        effects = "Efekty HD czarów",
        ground = "Ikony HD przedmiotów na ziemi",
        itemDescriptions = "Ikony HD opisów przedmiotów",
        mainMenu = "Menu główne HD",
        selector = "Wybór kampanii HD",
        hud = "Interfejs gry i HUD HD",
        atlases = "Dodatkowe atlasy interfejsu",
        atlasHelp = "Zgodnie z ustawieniami interfejsu.",
        decorHelp = "Wybierz obszary w instalatorze.",
        maps = "Mapy HD",
        movies = "Filmy HD",
        mapOpening = "Szybkie otwieranie mapy lokalnej",
        animations = "Animacje niestandardowe",
        animationHelp = "Włącz lub wyłącz sceny i uruchom grę ponownie.",
        animationOn = "Włączona",
        animationOff = "Wyłączona",
        back = "Wstecz",
        previous = "Poprzednia",
        next = "Następna",
        mapsHelp = "Tu nie można wyłączyć map HD.",
        mapsRemove = "Odinstaluj BG2 HD, aby je usunąć.",
        installed = "Zainstalowano",
        absent = "Nie zainstalowano",
        unknown = "Stan WeiDU niedostępny",
        zones = "Zainstalowane obszary: %d",
        apply = "Zastosuj",
        close = "Zamknij",
        applyAfterExit = "Zastosuj po wyjściu",
        contentReady = "Zmiana po zamknięciu gry.",
        contentPending = "Oczekuje. Zamknij grę, aby zastosować.",
        contentError = "Zmiana nieudana. Zobacz dziennik zawartości.",
        ready = "Uruchom grę ponownie, aby zastosować zmiany.",
        saved = "Zapisano ustawienia. Uruchom grę ponownie.",
        readError = "Nie można odczytać konfiguracji BG2 HD.",
        writeError = "Nie można zapisać ustawień.",
        openOptions = "Otwórz opcje BG2 HD",
        dayNight = "dzień i noc",
        overlay = "nakładka techniczna",
        AR0606 = "Iluzja Kalaha",
        AR0700 = "Zawalenie się promenady",
        AR1607 = "Katastrofa statku Saemona",
        AR2804 = "Basen w Suldanessellar",
        AR0204 = "Most zwodzony nad jeziorem",
        AR1300 = "Most zwodzony de’Arnise",
        AR1504 = "Pułapka ścienna w Przytułku",
        AR1512 = "Pułapki blokowe w Przytułku",
        AR1514 = "Ruchoma ściana w Przytułku",
        AR2100 = "Pułapka w szybie Podmroku",
        AR2102 = "Przemiana Adalon",
        AR2800 = "Brama pałacu",
        AR2806 = "Cztery pnącza i trzy pasożyty",
        AR2900 = "Pięcioro oczu",
        AR3017 = "Szklana kopuła Carstona",
        AR3021 = "Dwie kapsuły illithidów",
        core = "Rdzeń BG2 HD Visual Project",
        sharedArchive = "Wspólne archiwum animacji obszarów",
        download = "Pobierz",
        closeGame = "Zamknij grę i InfinityLoader, a potem spróbuj ponownie.",
        unsupportedGame = "Ta wersja gry nie jest obsługiwana. Sprawdź pliki w Steam.",
        invalidLanguage = "Wybierz język zainstalowany w folderze gry.",
        spriteInterpolation = "Animacja stworzeń 30 kl./s",
        spritesInfo = "Powiększone stworzenia, postacie i potwory. Wyłączenie ich wyłącza też animację 30 kl./s.",
        spriteInterpolationInfo = "Wygładza animacje stworzeń HD interpolowanymi klatkami pośrednimi. Wymaga sprite’ów HD stworzeń.",
        paperdollsInfo = "Figurki HD postaci w ekwipunku.",
        decorInfo = "Powiększone animowane otoczenie: woda, ogień, dym i inne. Obszary wybiera się w instalatorze.",
        effectsInfo = "Powiększone efekty czarów, pocisków i trafień.",
        groundInfo = "Powiększone ikony przedmiotów leżących na ziemi.",
        itemDescriptionsInfo = "Duże obrazy przedmiotów w opisach.",
        mainMenuInfo = "Powiększone tło i logo menu głównego.",
        selectorInfo = "Powiększony ekran wyboru kampanii.",
        hudInfo = "Powiększone menu, przyciski i HUD w grze.",
        atlasesInfo = "Dodatkowe obrazy interfejsu instalowane z interfejsem HD. Działają według ustawień interfejsu.",
        mapsInfo = "Mapy HD obszarów. Nie można ich tu wyłączyć: odinstaluj BG2 HD, aby je usunąć.",
        moviesInfo = "Przerywniki HD. Zmiana zostanie zastosowana po zamknięciu gry.",
        mapOpeningInfo = "Szybciej otwiera mapę obszaru. Zarządzane przez instalator.",
        visualsInfo = "Wybierz opcję, aby przeczytać jej opis. Zmiany zadziałają po ponownym uruchomieniu gry.",
        interfaceInfo = "Wybierz opcję, aby przeczytać jej opis. Zmiany zadziałają po ponownym uruchomieniu gry.",
        installationInfo = "Zawartość dodana przez instalator. Przerywniki można dodać lub usunąć po zamknięciu gry.",
        requiresSprites = "Wymaga sprite’ów HD stworzeń",
        toApply = "Jeszcze niezastosowane",
        switchOn = "Włączone",
        switchOff = "Wyłączone",
    },
    ru_RU = {
        native = "Русский",
        automatic = "Автоматически",
        uiLanguage = "Язык интерфейса",
        gameLanguage = "Язык игры",
        browse = "Обзор…",
        recheck = "Проверить снова",
        complete = "Полная",
        custom = "Выборочная",
        completeHelp = "Ядро мода и все доступные компоненты.",
        customHelp = "Выберите компоненты для установки.",
        coreHint = "Ядро включено. Сцены добавляют свои карты HD.",
        install = "Установить BG2 HD",
        finishInstall = "Завершить установку",
        journal = "Журнал установки",
        waiting = "Ожидание",
        gameFolder = "Папка игры",
        installType = "Тип установки",
        progress = "Ход установки",
        busyWindow = "Установщик BG2 HD уже открыт.",
        searchGame = "Поиск Baldur’s Gate II: Enhanced Edition…",
        chooseFolder = "Выберите папку с Baldur.exe и chitin.key.",
        gameMissing = "Игра не найдена. Выберите её папку.",
        extract = "Распакуйте BG2 HD в папку игры и проверьте снова.",
        checking = "Проверка игры и EEex…",
        modInstalled = "BG2 HD установлен",
        countInstalled = "BG2 HD · установлено компонентов: {0}/{1}",
        steamRepaired = "Игра Steam восстановлена",
        steamCompatible = "Совместимая версия Steam",
        vcRequired = "Требуется Visual C++ x64",
        compatible = "совместим",
        eeexAbsent = "не установлен · доступна установка",
        eeexInactive = "удалён · доступна переустановка",
        eeexPartial = "Частичная установка. Восстановите EEex и проверьте снова.",
        eeexMismatch = "Установленная версия несовместима.",
        checkFailed = "Ошибка проверки. См. журнал.",
        eeexPrompt = "Скачать официальный установщик EEex {0}? Выберите «Нет», чтобы использовать локальную копию.",
        eeexHow = "В EEex выберите указанную выше папку игры и нажмите 1 (Minimal).",
        eeexInstaller = "Официальный установщик EEex",
        prepare = "Подготовка установки…",
        done = "Установка завершена",
        failed = "Установка прервана",
        refresh = "Обновление загрузки карт…",
        verify = "Проверка установки…",
        weiduProgress = "WeiDU · Компонент {0} из {1}",
        repairInProgress = "Выполняется восстановление…",
        uninstall = "Удалить BG2 HD",
        uninstallJournal = "Журнал удаления",
        busyUninstaller = "Окно BG2 HD уже открыто.",
        keepEeexTitle = "Оставить EEex",
        restoreVanillaTitle = "Восстановить исходную игру",
        continue = "Продолжить",
        uninstallUnavailable = "Не найдена установка BG2 HD для удаления.",
        removingBg2hd = "Удаление BG2 HD…",
        restoringVanilla = "Удаление EEex и восстановление исходной игры…",
        eeexRetained = "BG2 HD удалён. EEex и InfinityLoader сохранены.",
        vanillaRestored = "Исходная игра восстановлена.",
        vanillaSetupMissing = "В папке игры отсутствует setup-EEex.exe.",
        closeBeforeUninstall = "Перед удалением закройте игру и InfinityLoader.",
        keepEeex = "Удалить BG2 HD, оставив EEex и InfinityLoader.",
        removeEeex = "Восстановить исходную игру. Также удаляет EEex и может затронуть другие моды.",
        confirmRemove = "Подтвердите удаление BG2 HD и EEex.",
        eeexOrigin = "EEex мог быть установлен отдельно. Продолжить?",
        cancel = "Отмена",
        choice = "Ваш выбор",
        yesNo = "1 = Да, 0 = Нет",
        uninstallDone = "BG2 HD удалён.",
        uninstallFailed = "Удаление прервано. См. диагностику.",
        title = "Настройки BG2 HD",
        visuals = "Графика",
        interface = "Интерфейс",
        installation = "Установка",
        sprites = "Спрайты существ HD",
        paperdolls = "Фигуры HD в инвентаре",
        decor = "Анимации зон HD",
        effects = "Эффекты заклинаний HD",
        ground = "Значки предметов на земле HD",
        itemDescriptions = "Значки описаний предметов HD",
        mainMenu = "Главное меню HD",
        selector = "Выбор кампании HD",
        hud = "Интерфейс и HUD HD",
        atlases = "Дополнительные атласы интерфейса",
        atlasHelp = "Используют настройки интерфейса.",
        decorHelp = "Выберите зоны в установщике.",
        maps = "Карты HD",
        movies = "Ролики HD",
        mapOpening = "Быстрое открытие карты области",
        animations = "Пользовательские анимации",
        animationHelp = "Переключите установленные сцены и перезапустите игру.",
        animationOn = "Включена",
        animationOff = "Отключена",
        back = "Назад",
        previous = "Предыдущая",
        next = "Следующая",
        mapsHelp = "Здесь нельзя отключить карты HD.",
        mapsRemove = "Удалите BG2 HD, чтобы убрать их.",
        installed = "Установлено",
        absent = "Не установлено",
        unknown = "Статус WeiDU недоступен",
        zones = "Установлено зон: %d",
        apply = "Применить",
        close = "Закрыть",
        applyAfterExit = "Применить при выходе",
        contentReady = "Вступит в силу после выхода из игры.",
        contentPending = "Ожидание. Закройте игру для применения.",
        contentError = "Ошибка изменения. См. журнал содержимого.",
        ready = "Перезапустите игру для применения изменений.",
        saved = "Настройки сохранены. Перезапустите игру.",
        readError = "Не удалось прочитать конфигурацию BG2 HD.",
        writeError = "Не удалось сохранить настройки.",
        openOptions = "Открыть настройки BG2 HD",
        dayNight = "день и ночь",
        overlay = "технический слой",
        AR0606 = "Иллюзия Калаха",
        AR0700 = "Обрушение на Променаде",
        AR1607 = "Кораблекрушение Сэймона",
        AR2804 = "Бассейн Сулданесселлара",
        AR0204 = "Подъёмный мост у озера",
        AR1300 = "Подъёмный мост де’Арниз",
        AR1504 = "Стенная ловушка в Спеллхолде",
        AR1512 = "Ловушки с блоками в Спеллхолде",
        AR1514 = "Движущаяся стена в Спеллхолде",
        AR2100 = "Ловушка в шахте Подземья",
        AR2102 = "Превращение Адалон",
        AR2800 = "Дворцовые ворота",
        AR2806 = "Четыре лозы и три паразита",
        AR2900 = "Пять глаз",
        AR3017 = "Стеклянный купол Карстона",
        AR3021 = "Две капсулы иллитидов",
        core = "Ядро BG2 HD Visual Project",
        sharedArchive = "Общий архив анимаций зон",
        download = "Скачать",
        closeGame = "Закройте игру и InfinityLoader и повторите попытку.",
        unsupportedGame = "Версия игры не поддерживается. Проверьте файлы в Steam.",
        invalidLanguage = "Выберите язык, установленный в папке игры.",
        spriteInterpolation = "Анимация существ 30 кадр/с",
        spritesInfo = "Увеличенные существа, персонажи и монстры. Их отключение отключает и анимацию 30 кадр/с.",
        spriteInterpolationInfo = "Сглаживает анимацию HD-существ промежуточными интерполированными кадрами. Требует HD-спрайтов существ.",
        paperdollsInfo = "HD-фигурки персонажей в инвентаре.",
        decorInfo = "Увеличенные анимации окружения: вода, огонь, дым и другое. Зоны выбираются в установщике.",
        effectsInfo = "Увеличенные эффекты заклинаний, снарядов и попаданий.",
        groundInfo = "Увеличенные значки предметов на земле.",
        itemDescriptionsInfo = "Крупные изображения предметов в описаниях.",
        mainMenuInfo = "Увеличенные фон и логотип главного меню.",
        selectorInfo = "Увеличенный экран выбора кампании.",
        hudInfo = "Увеличенные игровые меню, кнопки и HUD.",
        atlasesInfo = "Дополнительные изображения интерфейса, устанавливаемые с HD-интерфейсом. Следуют настройкам интерфейса.",
        mapsInfo = "HD-карты зон. Здесь их нельзя отключить: удалите BG2 HD, чтобы убрать их.",
        moviesInfo = "HD-ролики. Изменение применяется после закрытия игры.",
        mapOpeningInfo = "Быстрее открывает карту зоны. Управляется установщиком.",
        visualsInfo = "Выберите параметр, чтобы прочитать его описание. Изменения вступят в силу после перезапуска игры.",
        interfaceInfo = "Выберите параметр, чтобы прочитать его описание. Изменения вступят в силу после перезапуска игры.",
        installationInfo = "Содержимое, размещённое установщиком. Ролики можно добавить или убрать после закрытия игры.",
        requiresSprites = "Требует HD-спрайтов существ",
        toApply = "Ещё не применено",
        switchOn = "Включено",
        switchOff = "Выключено",
    },
    ko_KR = {
        native = "한국어",
        automatic = "자동",
        uiLanguage = "인터페이스 언어",
        gameLanguage = "게임 언어",
        browse = "찾아보기…",
        recheck = "다시 확인",
        complete = "전체",
        custom = "사용자 지정",
        completeHelp = "모드 코어와 사용 가능한 모든 구성 요소.",
        customHelp = "설치할 구성 요소를 선택합니다.",
        coreHint = "코어 포함. 장면의 HD 지도가 추가됩니다.",
        install = "BG2 HD 설치",
        finishInstall = "설치 완료",
        journal = "설치 로그",
        waiting = "대기 중",
        gameFolder = "게임 폴더",
        installType = "설치 유형",
        progress = "진행 상황",
        busyWindow = "BG2 HD 설치 프로그램이 이미 열려 있습니다.",
        searchGame = "Baldur’s Gate II: Enhanced Edition 검색 중…",
        chooseFolder = "Baldur.exe와 chitin.key가 있는 폴더를 선택하세요.",
        gameMissing = "게임을 찾을 수 없습니다. 폴더를 선택하세요.",
        extract = "BG2 HD 패키지를 게임 폴더에 풀고 다시 확인하세요.",
        checking = "게임 및 EEex 확인 중…",
        modInstalled = "BG2 HD 설치됨",
        countInstalled = "BG2 HD · 구성 요소 {0}/{1}개 설치됨",
        steamRepaired = "Steam 게임 복구됨",
        steamCompatible = "호환되는 Steam 버전",
        vcRequired = "Visual C++ x64 필요",
        compatible = "호환됨",
        eeexAbsent = "미설치 · 설치 가능",
        eeexInactive = "제거됨 · 재설치 가능",
        eeexPartial = "부분 설치. EEex를 복구하고 다시 확인하세요.",
        eeexMismatch = "설치된 버전이 호환되지 않습니다.",
        checkFailed = "확인 실패. 로그를 참조하세요.",
        eeexPrompt = "공식 EEex {0} 설치 프로그램을 다운로드할까요? 로컬 파일을 쓰려면 아니요를 선택하세요.",
        eeexHow = "EEex에서 위 게임 폴더를 선택하고 1(Minimal)을 누르세요.",
        eeexInstaller = "공식 EEex 설치 프로그램",
        prepare = "설치 준비 중…",
        done = "설치 완료",
        failed = "설치 중단됨",
        refresh = "지도 열기 갱신 중…",
        verify = "설치 확인 중…",
        weiduProgress = "WeiDU · 구성 요소 {0}/{1}",
        repairInProgress = "복구 중…",
        uninstall = "BG2 HD 제거",
        uninstallJournal = "제거 로그",
        busyUninstaller = "BG2 HD 창이 이미 열려 있습니다.",
        keepEeexTitle = "EEex 유지",
        restoreVanillaTitle = "원본 게임 복원",
        continue = "계속",
        uninstallUnavailable = "제거할 BG2 HD 설치를 찾을 수 없습니다.",
        removingBg2hd = "BG2 HD 제거 중…",
        restoringVanilla = "EEex 제거 및 원본 게임 복원 중…",
        eeexRetained = "BG2 HD를 제거했습니다. EEex와 InfinityLoader는 유지했습니다.",
        vanillaRestored = "원본 게임을 복원했습니다.",
        vanillaSetupMissing = "게임 폴더에 setup-EEex.exe가 없습니다.",
        closeBeforeUninstall = "제거하기 전에 게임과 InfinityLoader를 종료하세요.",
        keepEeex = "BG2 HD를 제거하고 EEex와 InfinityLoader를 유지합니다.",
        removeEeex = "원본 게임을 복원합니다. EEex도 제거되며 다른 모드에 영향을 줄 수 있습니다.",
        confirmRemove = "BG2 HD와 EEex 제거를 확인하세요.",
        eeexOrigin = "EEex가 별도로 설치되었을 수 있습니다. 계속할까요?",
        cancel = "취소",
        choice = "선택",
        yesNo = "1 = 예, 0 = 아니요",
        uninstallDone = "BG2 HD 제거됨.",
        uninstallFailed = "제거가 중단되었습니다. 진단 출력을 확인하세요.",
        title = "BG2 HD 옵션",
        visuals = "그래픽",
        interface = "인터페이스",
        installation = "설치",
        sprites = "크리처 HD 스프라이트",
        paperdolls = "인벤토리 HD 캐릭터",
        decor = "지역 HD 애니메이션",
        effects = "주문 HD 효과",
        ground = "바닥 아이템 HD 아이콘",
        itemDescriptions = "아이템 설명 HD 아이콘",
        mainMenu = "HD 메인 메뉴",
        selector = "HD 캠페인 선택",
        hud = "게임 인터페이스 및 HUD HD",
        atlases = "추가 UI 아틀라스",
        atlasHelp = "인터페이스 설정을 따릅니다.",
        decorHelp = "설치 프로그램에서 지역을 선택하세요.",
        maps = "HD 지도",
        movies = "HD 영상",
        mapOpening = "지역 지도 빠르게 열기",
        animations = "맞춤 애니메이션",
        animationHelp = "설치된 장면을 전환한 후 게임을 다시 시작하세요.",
        animationOn = "켜짐",
        animationOff = "꺼짐",
        back = "뒤로",
        previous = "이전",
        next = "다음",
        mapsHelp = "이곳에서는 HD 지도를 끌 수 없습니다.",
        mapsRemove = "HD 지도를 없애려면 BG2 HD를 제거하세요.",
        installed = "설치됨",
        absent = "미설치",
        unknown = "WeiDU 상태를 확인할 수 없음",
        zones = "설치된 지역: %d",
        apply = "적용",
        close = "닫기",
        applyAfterExit = "종료 후 적용",
        contentReady = "게임을 닫으면 적용됩니다.",
        contentPending = "대기 중입니다. 게임을 종료하세요.",
        contentError = "변경 실패. 콘텐츠 로그를 참조하세요.",
        ready = "게임을 다시 시작하여 변경 사항을 적용하세요.",
        saved = "설정을 저장했습니다. 게임을 다시 시작하세요.",
        readError = "BG2 HD 설정을 읽을 수 없습니다.",
        writeError = "설정을 저장할 수 없습니다.",
        openOptions = "BG2 HD 옵션 열기",
        dayNight = "낮과 밤",
        overlay = "기술 오버레이",
        AR0606 = "칼라의 환영",
        AR0700 = "산책로 붕괴",
        AR1607 = "세이먼의 난파",
        AR2804 = "술다네셀라 수조",
        AR0204 = "호수 도개교",
        AR1300 = "드아르니스 도개교",
        AR1504 = "스펠홀드 벽 함정",
        AR1512 = "스펠홀드 블록 함정",
        AR1514 = "스펠홀드 이동 벽",
        AR2100 = "언더다크 수직 통로 함정",
        AR2102 = "아달론의 변신",
        AR2800 = "궁전 문",
        AR2806 = "덩굴 네 개와 기생충 세 마리",
        AR2900 = "다섯 눈",
        AR3017 = "카스턴의 유리 돔",
        AR3021 = "일리시드 캡슐 두 개",
        core = "BG2 HD Visual Project 코어",
        sharedArchive = "지역 애니메이션 공유 아카이브",
        download = "다운로드",
        closeGame = "게임과 InfinityLoader를 닫은 후 다시 시도하세요.",
        unsupportedGame = "지원하지 않는 게임 버전입니다. Steam에서 파일을 확인하세요.",
        invalidLanguage = "게임 폴더에 설치된 언어를 선택하세요.",
        spriteInterpolation = "30fps 생물 애니메이션",
        spritesInfo = "업스케일된 생물, 캐릭터, 몬스터입니다. 끄면 30fps 애니메이션도 꺼집니다.",
        spriteInterpolationInfo = "보간된 중간 프레임으로 HD 생물 애니메이션을 부드럽게 합니다. HD 생물 스프라이트가 필요합니다.",
        paperdollsInfo = "인벤토리에 표시되는 HD 캐릭터 인형입니다.",
        decorInfo = "업스케일된 배경 애니메이션: 물, 불, 연기 등. 지역은 설치 프로그램에서 선택합니다.",
        effectsInfo = "업스케일된 주문, 투사체, 충돌 효과입니다.",
        groundInfo = "바닥에 놓인 아이템의 업스케일 아이콘입니다.",
        itemDescriptionsInfo = "아이템 설명에 표시되는 큰 아이템 그림입니다.",
        mainMenuInfo = "업스케일된 메인 메뉴 배경과 로고입니다.",
        selectorInfo = "업스케일된 캠페인 선택 화면입니다.",
        hudInfo = "업스케일된 게임 내 메뉴, 버튼, HUD입니다.",
        atlasesInfo = "HD 인터페이스와 함께 설치되는 추가 인터페이스 이미지입니다. 인터페이스 설정을 따릅니다.",
        mapsInfo = "HD 지역 지도입니다. 여기서는 끌 수 없으며, 제거하려면 BG2 HD를 제거하세요.",
        moviesInfo = "HD 시네마틱입니다. 변경 사항은 게임을 닫은 뒤 적용됩니다.",
        mapOpeningInfo = "지역 지도를 더 빠르게 엽니다. 설치 프로그램이 관리합니다.",
        visualsInfo = "옵션을 선택하면 설명이 표시됩니다. 변경 사항은 게임을 다시 시작하면 적용됩니다.",
        interfaceInfo = "옵션을 선택하면 설명이 표시됩니다. 변경 사항은 게임을 다시 시작하면 적용됩니다.",
        installationInfo = "설치 프로그램이 배치한 콘텐츠입니다. 시네마틱은 게임을 닫은 뒤 추가하거나 제거할 수 있습니다.",
        requiresSprites = "HD 생물 스프라이트 필요",
        toApply = "아직 적용되지 않음",
        switchOn = "켜짐",
        switchOff = "꺼짐",
    },
    zh_CN = {
        native = "简体中文",
        automatic = "自动",
        uiLanguage = "界面语言",
        gameLanguage = "游戏语言",
        browse = "浏览…",
        recheck = "重新检查",
        complete = "完整",
        custom = "自定义",
        completeHelp = "模组核心和所有可用组件。",
        customHelp = "选择要安装的组件。",
        coreHint = "包含核心。场景会添加对应的高清地图。",
        install = "安装 BG2 HD",
        finishInstall = "完成安装",
        journal = "安装日志",
        waiting = "正在等待",
        gameFolder = "游戏文件夹",
        installType = "安装类型",
        progress = "进度",
        busyWindow = "BG2 HD 安装程序已打开。",
        searchGame = "正在查找 Baldur’s Gate II: Enhanced Edition…",
        chooseFolder = "请选择包含 Baldur.exe 和 chitin.key 的文件夹。",
        gameMissing = "找不到游戏。请选择游戏文件夹。",
        extract = "请将 BG2 HD 解压到游戏文件夹，然后重新检查。",
        checking = "正在检查游戏和 EEex…",
        modInstalled = "BG2 HD 已安装",
        countInstalled = "BG2 HD · 已安装 {0}/{1} 个组件",
        steamRepaired = "Steam 游戏已修复",
        steamCompatible = "兼容的 Steam 版本",
        vcRequired = "需要 Visual C++ x64",
        compatible = "兼容",
        eeexAbsent = "未安装 · 可安装",
        eeexInactive = "已卸载 · 可重新安装",
        eeexPartial = "安装不完整。请修复 EEex 并重新检查。",
        eeexMismatch = "已安装的版本不兼容。",
        checkFailed = "检查失败。请查看日志。",
        eeexPrompt = "下载 EEex {0} 官方安装程序？选择“否”可使用本地副本。",
        eeexHow = "在 EEex 中选择上方的游戏文件夹，然后选择 1（Minimal）。",
        eeexInstaller = "EEex 官方安装程序",
        prepare = "正在准备安装…",
        done = "安装完成",
        failed = "安装已中断",
        refresh = "正在更新地图打开功能…",
        verify = "正在验证安装…",
        weiduProgress = "WeiDU · 组件 {0}/{1}",
        repairInProgress = "正在修复…",
        uninstall = "卸载 BG2 HD",
        uninstallJournal = "卸载日志",
        busyUninstaller = "BG2 HD 窗口已打开。",
        keepEeexTitle = "保留 EEex",
        restoreVanillaTitle = "恢复原版游戏",
        continue = "继续",
        uninstallUnavailable = "未找到可卸载的 BG2 HD 安装。",
        removingBg2hd = "正在移除 BG2 HD…",
        restoringVanilla = "正在移除 EEex 并恢复原版游戏…",
        eeexRetained = "已移除 BG2 HD，保留了 EEex 和 InfinityLoader。",
        vanillaRestored = "已恢复原版游戏。",
        vanillaSetupMissing = "游戏文件夹中缺少 setup-EEex.exe。",
        closeBeforeUninstall = "卸载前请关闭游戏和 InfinityLoader。",
        keepEeex = "移除 BG2 HD，保留 EEex 和 InfinityLoader。",
        removeEeex = "恢复原版游戏。这也会移除 EEex，可能影响其他模组。",
        confirmRemove = "请确认移除 BG2 HD 和 EEex。",
        eeexOrigin = "EEex 可能是单独安装的。是否继续？",
        cancel = "取消",
        choice = "请选择",
        yesNo = "1 = 是，0 = 否",
        uninstallDone = "BG2 HD 已移除。",
        uninstallFailed = "卸载已中断。请查看诊断输出。",
        title = "BG2 HD 选项",
        visuals = "画面",
        interface = "界面",
        installation = "安装",
        sprites = "高清生物精灵",
        paperdolls = "高清物品栏人像",
        decor = "高清区域动画",
        effects = "高清法术特效",
        ground = "高清地面物品图标",
        itemDescriptions = "高清物品说明图标",
        mainMenu = "高清主菜单",
        selector = "高清战役选择",
        hud = "高清游戏界面和 HUD",
        atlases = "附加界面图集",
        atlasHelp = "遵循界面设置。",
        decorHelp = "请在安装程序中选择区域。",
        maps = "高清地图",
        movies = "高清过场动画",
        mapOpening = "快速打开区域地图",
        animations = "自定义动画",
        animationHelp = "切换已安装的场景，然后重启游戏。",
        animationOn = "已启用",
        animationOff = "已禁用",
        back = "返回",
        previous = "上一页",
        next = "下一页",
        mapsHelp = "无法在此禁用高清地图。",
        mapsRemove = "请卸载 BG2 HD 以移除高清地图。",
        installed = "已安装",
        absent = "未安装",
        unknown = "无法获取 WeiDU 状态",
        zones = "已安装区域：%d",
        apply = "应用",
        close = "关闭",
        applyAfterExit = "退出后应用",
        contentReady = "关闭游戏后生效。",
        contentPending = "等待应用。请关闭游戏。",
        contentError = "修改失败。请查看内容日志。",
        ready = "重新启动游戏以应用更改。",
        saved = "设置已保存。请重启游戏。",
        readError = "无法读取 BG2 HD 配置。",
        writeError = "无法保存设置。",
        openOptions = "打开 BG2 HD 选项",
        dayNight = "白天与夜晚",
        overlay = "技术覆盖层",
        AR0606 = "卡拉的幻象",
        AR0700 = "步道坍塌",
        AR1607 = "赛蒙的海难",
        AR2804 = "苏丹尼斯里拉水池",
        AR0204 = "湖边吊桥",
        AR1300 = "德阿尼斯吊桥",
        AR1504 = "法术堡墙壁陷阱",
        AR1512 = "法术堡石块陷阱",
        AR1514 = "法术堡移动墙壁",
        AR2100 = "幽暗地域竖井陷阱",
        AR2102 = "阿达隆变身",
        AR2800 = "宫殿大门",
        AR2806 = "四根藤蔓和三个寄生虫",
        AR2900 = "五只眼睛",
        AR3017 = "卡斯顿的玻璃穹顶",
        AR3021 = "两个夺心魔舱",
        core = "BG2 HD Visual Project 核心",
        sharedArchive = "共享区域动画档案",
        download = "下载",
        closeGame = "关闭游戏和 InfinityLoader 后重试。",
        unsupportedGame = "不支持此游戏版本。请在 Steam 中验证游戏文件。",
        invalidLanguage = "请选择游戏文件夹中已安装的语言。",
        spriteInterpolation = "30 帧生物动画",
        spritesInfo = "放大的生物、角色和怪物。关闭后 30 帧动画也会关闭。",
        spriteInterpolationInfo = "用插值中间帧让高清生物动画更流畅。需要高清生物精灵。",
        paperdollsInfo = "物品栏中的高清角色人偶。",
        decorInfo = "放大的动态场景：水、火、烟等。区域在安装程序中选择。",
        effectsInfo = "放大的法术、投射物和命中特效。",
        groundInfo = "地面物品的放大图标。",
        itemDescriptionsInfo = "物品说明中的大幅物品图片。",
        mainMenuInfo = "放大的主菜单背景和标志。",
        selectorInfo = "放大的战役选择界面。",
        hudInfo = "放大的游戏内菜单、按钮和界面。",
        atlasesInfo = "随高清界面安装的额外界面图片，遵循界面设置。",
        mapsInfo = "高清区域地图。无法在此关闭：卸载 BG2 HD 才能移除。",
        moviesInfo = "高清过场动画。更改在游戏关闭后生效。",
        mapOpeningInfo = "更快打开区域地图。由安装程序管理。",
        visualsInfo = "选择一个选项即可查看说明。更改在重新启动游戏后生效。",
        interfaceInfo = "选择一个选项即可查看说明。更改在重新启动游戏后生效。",
        installationInfo = "由安装程序放置的内容。过场动画可在游戏关闭后添加或移除。",
        requiresSprites = "需要高清生物精灵",
        toApply = "尚未应用",
        switchOn = "已开启",
        switchOff = "已关闭",
    },
    cs_CZ = {
        native = "Čeština",
        automatic = "Automaticky",
        uiLanguage = "Jazyk rozhraní",
        gameLanguage = "Jazyk hry",
        browse = "Procházet…",
        recheck = "Ověřit znovu",
        complete = "Úplná",
        custom = "Vlastní",
        completeHelp = "Jádro modu a všechny dostupné součásti.",
        customHelp = "Vyberte součásti k instalaci.",
        coreHint = "Jádro je součástí. Scény přidají své mapy HD.",
        install = "Nainstalovat BG2 HD",
        finishInstall = "Dokončit instalaci",
        journal = "Protokol instalace",
        waiting = "Čekání",
        gameFolder = "Složka hry",
        installType = "Typ instalace",
        progress = "Průběh",
        busyWindow = "Instalátor BG2 HD je již otevřený.",
        searchGame = "Hledá se Baldur’s Gate II: Enhanced Edition…",
        chooseFolder = "Vyberte složku s Baldur.exe a chitin.key.",
        gameMissing = "Hra nenalezena. Vyberte její složku.",
        extract = "Rozbalte BG2 HD do složky hry a ověřte znovu.",
        checking = "Kontrola hry a EEex…",
        modInstalled = "BG2 HD nainstalován",
        countInstalled = "BG2 HD · nainstalováno {0}/{1} součástí",
        steamRepaired = "Hra Steam opravena",
        steamCompatible = "Kompatibilní verze Steam",
        vcRequired = "Vyžaduje se Visual C++ x64",
        compatible = "kompatibilní",
        eeexAbsent = "chybí · lze nainstalovat",
        eeexInactive = "odebrán · lze přeinstalovat",
        eeexPartial = "Částečná instalace. Opravte EEex a ověřte znovu.",
        eeexMismatch = "Nainstalovaná verze není kompatibilní.",
        checkFailed = "Kontrola selhala. Viz protokol.",
        eeexPrompt = "Stáhnout oficiální instalátor EEex {0}? Volbou Ne použijete místní kopii.",
        eeexHow = "V EEex vyberte výše uvedenou složku hry a možnost 1 (Minimal).",
        eeexInstaller = "Oficiální instalátor EEex",
        prepare = "Příprava instalace…",
        done = "Instalace dokončena",
        failed = "Instalace přerušena",
        refresh = "Aktualizace otevírání map…",
        verify = "Kontrola instalace…",
        weiduProgress = "WeiDU · Součást {0} z {1}",
        repairInProgress = "Probíhá oprava…",
        uninstall = "Odinstalovat BG2 HD",
        uninstallJournal = "Protokol odinstalace",
        busyUninstaller = "Okno BG2 HD je již otevřené.",
        keepEeexTitle = "Ponechat EEex",
        restoreVanillaTitle = "Obnovit původní hru",
        continue = "Pokračovat",
        uninstallUnavailable = "Nebyla nalezena instalace BG2 HD k odebrání.",
        removingBg2hd = "Odebírání BG2 HD…",
        restoringVanilla = "Odebírání EEex a obnovování původní hry…",
        eeexRetained = "BG2 HD odebrán. EEex a InfinityLoader zůstaly zachovány.",
        vanillaRestored = "Původní hra byla obnovena.",
        vanillaSetupMissing = "Ve složce hry chybí setup-EEex.exe.",
        closeBeforeUninstall = "Před odinstalací ukončete hru i InfinityLoader.",
        keepEeex = "Odebrat BG2 HD a ponechat EEex a InfinityLoader.",
        removeEeex = "Obnovit původní hru. Odebere i EEex a může ovlivnit jiné mody.",
        confirmRemove = "Potvrďte odebrání BG2 HD a EEex.",
        eeexOrigin = "EEex mohl být nainstalován samostatně. Pokračovat?",
        cancel = "Zrušit",
        choice = "Vaše volba",
        yesNo = "1 = Ano, 0 = Ne",
        uninstallDone = "BG2 HD odebrán.",
        uninstallFailed = "Odinstalace přerušena. Viz diagnostický výstup.",
        title = "Nastavení BG2 HD",
        visuals = "Grafika",
        interface = "Rozhraní",
        installation = "Instalace",
        sprites = "HD sprity tvorů",
        paperdolls = "HD postavy v inventáři",
        decor = "HD animace oblastí",
        effects = "HD efekty kouzel",
        ground = "HD ikony předmětů na zemi",
        itemDescriptions = "HD ikony v popisech předmětů",
        mainMenu = "Hlavní nabídka HD",
        selector = "Výběr kampaně HD",
        hud = "Herní rozhraní a HUD HD",
        atlases = "Další atlasy rozhraní",
        atlasHelp = "Řídí se nastavením rozhraní.",
        decorHelp = "Oblasti vyberte v instalátoru.",
        maps = "Mapy HD",
        movies = "Filmy HD",
        mapOpening = "Rychlé otevření místní mapy",
        animations = "Vlastní animace",
        animationHelp = "Přepněte nainstalované scény a hru spusťte znovu.",
        animationOn = "Zapnuto",
        animationOff = "Vypnuto",
        back = "Zpět",
        previous = "Předchozí",
        next = "Další",
        mapsHelp = "Mapy HD zde nelze vypnout.",
        mapsRemove = "K odebrání odinstalujte BG2 HD.",
        installed = "Nainstalováno",
        absent = "Nenainstalováno",
        unknown = "Stav WeiDU není dostupný",
        zones = "Nainstalované oblasti: %d",
        apply = "Použít",
        close = "Zavřít",
        applyAfterExit = "Použít po ukončení",
        contentReady = "Projeví se po ukončení hry.",
        contentPending = "Čeká na použití. Ukončete hru.",
        contentError = "Změna selhala. Viz protokol obsahu.",
        ready = "Změny se projeví po restartu hry.",
        saved = "Nastavení uloženo. Restartujte hru.",
        readError = "Konfiguraci BG2 HD nelze načíst.",
        writeError = "Nastavení nelze uložit.",
        openOptions = "Otevřít nastavení BG2 HD",
        dayNight = "den a noc",
        overlay = "technická vrstva",
        AR0606 = "Kalahova iluze",
        AR0700 = "Zřícení na promenádě",
        AR1607 = "Saemonovo ztroskotání",
        AR2804 = "Nádrž v Suldanessellaru",
        AR0204 = "Padací most u jezera",
        AR1300 = "Padací most de’Arnise",
        AR1504 = "Nástěnná past v Spellholdu",
        AR1512 = "Blokové pasti v Spellholdu",
        AR1514 = "Pohyblivá zeď v Spellholdu",
        AR2100 = "Past v šachtě Podtemna",
        AR2102 = "Adalonina proměna",
        AR2800 = "Palácová brána",
        AR2806 = "Čtyři liány a tři paraziti",
        AR2900 = "Pět očí",
        AR3017 = "Carstonova skleněná kopule",
        AR3021 = "Dvě illithidí kapsle",
        core = "Jádro BG2 HD Visual Project",
        sharedArchive = "Sdílený archiv animací oblastí",
        download = "Stáhnout",
        closeGame = "Ukončete hru i InfinityLoader a zkuste to znovu.",
        unsupportedGame = "Tato verze hry není podporována. Ověřte soubory ve Steamu.",
        invalidLanguage = "Vyberte jazyk nainstalovaný ve složce hry.",
        spriteInterpolation = "Animace tvorů 30 snímků/s",
        spritesInfo = "Zvětšení tvorové, postavy a příšery. Jejich vypnutím se vypne i animace 30 snímků/s.",
        spriteInterpolationInfo = "Vyhlazuje animace HD tvorů interpolovanými mezisnímky. Vyžaduje HD sprity tvorů.",
        paperdollsInfo = "HD figurky postav v inventáři.",
        decorInfo = "Zvětšené animované prostředí: voda, oheň, kouř a další. Oblasti se vybírají v instalátoru.",
        effectsInfo = "Zvětšené efekty kouzel, střel a zásahů.",
        groundInfo = "Zvětšené ikony předmětů ležících na zemi.",
        itemDescriptionsInfo = "Velké obrázky předmětů v popisech.",
        mainMenuInfo = "Zvětšené pozadí a logo hlavní nabídky.",
        selectorInfo = "Zvětšená obrazovka výběru kampaně.",
        hudInfo = "Zvětšené herní nabídky, tlačítka a HUD.",
        atlasesInfo = "Další obrázky rozhraní instalované s HD rozhraním. Řídí se nastavením rozhraní.",
        mapsInfo = "HD mapy oblastí. Zde je nelze vypnout: pro odstranění odinstalujte BG2 HD.",
        moviesInfo = "HD filmy. Změna se použije po zavření hry.",
        mapOpeningInfo = "Rychleji otevírá mapu oblasti. Spravuje instalátor.",
        visualsInfo = "Vyberte možnost a přečtěte si její popis. Změny se projeví po restartu hry.",
        interfaceInfo = "Vyberte možnost a přečtěte si její popis. Změny se projeví po restartu hry.",
        installationInfo = "Obsah umístěný instalátorem. Filmy lze přidat nebo odebrat po zavření hry.",
        requiresSprites = "Vyžaduje HD sprity tvorů",
        toApply = "Zatím nepoužito",
        switchOn = "Zapnuto",
        switchOff = "Vypnuto",
    },
    pt_BR = {
        native = "Português (Brasil)",
        automatic = "Automático",
        uiLanguage = "Idioma da interface",
        gameLanguage = "Idioma do jogo",
        browse = "Procurar…",
        recheck = "Verificar novamente",
        complete = "Completa",
        custom = "Personalizada",
        completeHelp = "Núcleo do mod e todos os componentes disponíveis.",
        customHelp = "Escolha os componentes a instalar.",
        coreHint = "Núcleo incluído. As cenas adicionam seus mapas HD.",
        install = "Instalar BG2 HD",
        finishInstall = "Concluir a instalação",
        journal = "Registro de instalação",
        waiting = "Aguardando",
        gameFolder = "Pasta do jogo",
        installType = "Tipo de instalação",
        progress = "Progresso",
        busyWindow = "O instalador do BG2 HD já está aberto.",
        searchGame = "Procurando Baldur’s Gate II: Enhanced Edition…",
        chooseFolder = "Selecione a pasta que contém Baldur.exe e chitin.key.",
        gameMissing = "Jogo não encontrado. Selecione a pasta.",
        extract = "Extraia BG2 HD na pasta do jogo e verifique novamente.",
        checking = "Verificando o jogo e o EEex…",
        modInstalled = "BG2 HD instalado",
        countInstalled = "BG2 HD · {0}/{1} componentes instalados",
        steamRepaired = "Jogo Steam reparado",
        steamCompatible = "Versão Steam compatível",
        vcRequired = "Visual C++ x64 necessário",
        compatible = "compatível",
        eeexAbsent = "ausente · instalação disponível",
        eeexInactive = "removido · reinstalação disponível",
        eeexPartial = "Instalação parcial. Repare o EEex e verifique novamente.",
        eeexMismatch = "Versão instalada incompatível.",
        checkFailed = "Falha na verificação. Consulte o registro.",
        eeexPrompt = "Baixar o instalador oficial do EEex {0}? Escolha Não para usar uma cópia local.",
        eeexHow = "No EEex, selecione a pasta do jogo acima e escolha 1 (Minimal).",
        eeexInstaller = "Instalador oficial do EEex",
        prepare = "Preparando a instalação…",
        done = "Instalação concluída",
        failed = "Instalação interrompida",
        refresh = "Atualizando a abertura de mapas…",
        verify = "Verificando a instalação…",
        weiduProgress = "WeiDU · Componente {0} de {1}",
        repairInProgress = "Reparação em curso…",
        uninstall = "Desinstalar BG2 HD",
        uninstallJournal = "Registro de desinstalação",
        busyUninstaller = "Já existe uma janela do BG2 HD aberta.",
        keepEeexTitle = "Manter EEex",
        restoreVanillaTitle = "Restaurar o jogo original",
        continue = "Continuar",
        uninstallUnavailable = "Nenhuma instalação do BG2 HD encontrada para remoção.",
        removingBg2hd = "Removendo BG2 HD…",
        restoringVanilla = "Removendo EEex e restaurando o jogo original…",
        eeexRetained = "BG2 HD removido. EEex e InfinityLoader foram mantidos.",
        vanillaRestored = "Jogo original restaurado.",
        vanillaSetupMissing = "setup-EEex.exe não está na pasta do jogo.",
        closeBeforeUninstall = "Feche o jogo e o InfinityLoader antes de desinstalar.",
        keepEeex = "Remover BG2 HD e manter EEex e InfinityLoader.",
        removeEeex = "Restaurar o jogo original. Também remove o EEex e pode afetar outros mods.",
        confirmRemove = "Confirme a remoção de BG2 HD e EEex.",
        eeexOrigin = "O EEex pode ter sido instalado separadamente. Continuar?",
        cancel = "Cancelar",
        choice = "Sua escolha",
        yesNo = "1 = Sim, 0 = Não",
        uninstallDone = "BG2 HD removido.",
        uninstallFailed = "Desinstalação interrompida. Consulte o diagnóstico.",
        title = "Opções do BG2 HD",
        visuals = "Gráficos",
        interface = "Interface",
        installation = "Instalação",
        sprites = "Sprites HD de criaturas",
        paperdolls = "Figuras HD do inventário",
        decor = "Animações HD de área",
        effects = "Efeitos HD de magias",
        ground = "Ícones HD de itens no chão",
        itemDescriptions = "Ícones HD de descrições de itens",
        mainMenu = "Menu principal HD",
        selector = "Seletor de campanha HD",
        hud = "Interface e HUD HD",
        atlases = "Atlas adicionais da interface",
        atlasHelp = "Seguem as opções da interface.",
        decorHelp = "Escolha as áreas no instalador.",
        maps = "Mapas HD",
        movies = "Cinemáticas HD",
        mapOpening = "Abertura rápida do mapa local",
        animations = "Animações personalizadas",
        animationHelp = "Alterne as cenas instaladas e reinicie o jogo.",
        animationOn = "Ativada",
        animationOff = "Desativada",
        back = "Voltar",
        previous = "Anterior",
        next = "Próxima",
        mapsHelp = "Os mapas HD não podem ser desativados aqui.",
        mapsRemove = "Desinstale BG2 HD para removê-los.",
        installed = "Instalado",
        absent = "Não instalado",
        unknown = "Status do WeiDU indisponível",
        zones = "Áreas instaladas: %d",
        apply = "Aplicar",
        close = "Fechar",
        applyAfterExit = "Aplicar ao sair",
        contentReady = "Aplica ao fechar o jogo.",
        contentPending = "Pendente. Feche o jogo para aplicar.",
        contentError = "Falha na alteração. Consulte o registro de conteúdo.",
        ready = "Reinicie o jogo para aplicar as alterações.",
        saved = "Opções salvas. Reinicie o jogo.",
        readError = "Não foi possível ler a configuração do BG2 HD.",
        writeError = "Não foi possível salvar as opções.",
        openOptions = "Abrir opções do BG2 HD",
        dayNight = "dia e noite",
        overlay = "camada técnica",
        AR0606 = "Ilusão de Kalah",
        AR0700 = "Desabamento na Promenade",
        AR1607 = "Naufrágio de Saemon",
        AR2804 = "Lago de Suldanessellar",
        AR0204 = "Ponte levadiça do lago",
        AR1300 = "Ponte levadiça dos de’Arnise",
        AR1504 = "Armadilha de parede de Spellhold",
        AR1512 = "Armadilhas de blocos de Spellhold",
        AR1514 = "Parede móvel de Spellhold",
        AR2100 = "Armadilha do poço do Subterrâneo",
        AR2102 = "Transformação de Adalon",
        AR2800 = "Portão do palácio",
        AR2806 = "Quatro cipós e três parasitas",
        AR2900 = "Cinco olhos",
        AR3017 = "Cúpula de vidro de Carston",
        AR3021 = "Duas cápsulas ilitides",
        core = "Núcleo do BG2 HD Visual Project",
        sharedArchive = "Arquivo compartilhado de animações de área",
        download = "Baixar",
        closeGame = "Feche o jogo e o InfinityLoader e tente novamente.",
        unsupportedGame = "Versão do jogo incompatível. Verifique os arquivos no Steam.",
        invalidLanguage = "Selecione um idioma instalado na pasta do jogo.",
        spriteInterpolation = "Animação de criaturas a 30 qps",
        spritesInfo = "Criaturas, personagens e monstros ampliados. Desativá-los também desativa a animação a 30 qps.",
        spriteInterpolationInfo = "Suaviza as animações de criaturas HD com quadros intermediários interpolados. Requer os sprites HD de criaturas.",
        paperdollsInfo = "Figuras HD dos personagens no inventário.",
        decorInfo = "Cenários animados ampliados: água, fogo, fumaça e mais. As áreas são escolhidas no instalador.",
        effectsInfo = "Efeitos de magias, projéteis e impactos ampliados.",
        groundInfo = "Ícones ampliados dos itens no chão.",
        itemDescriptionsInfo = "Imagens grandes dos itens nas descrições.",
        mainMenuInfo = "Fundo e logotipo do menu principal ampliados.",
        selectorInfo = "Tela de seleção de campanha ampliada.",
        hudInfo = "Menus, botões e HUD do jogo ampliados.",
        atlasesInfo = "Imagens extras de interface instaladas com a interface HD. Seguem as opções da interface.",
        mapsInfo = "Mapas HD das áreas. Não podem ser desativados aqui: desinstale o BG2 HD para removê-los.",
        moviesInfo = "Cinemáticas HD. A alteração é aplicada após fechar o jogo.",
        mapOpeningInfo = "Abre o mapa da área mais rápido. Gerenciado pelo instalador.",
        visualsInfo = "Selecione uma opção para ler a descrição. As alterações valem após reiniciar o jogo.",
        interfaceInfo = "Selecione uma opção para ler a descrição. As alterações valem após reiniciar o jogo.",
        installationInfo = "Conteúdo colocado pelo instalador. As cinemáticas podem ser adicionadas ou removidas após fechar o jogo.",
        requiresSprites = "Requer os sprites HD de criaturas",
        toApply = "Ainda não aplicado",
        switchOn = "Ativado",
        switchOff = "Desativado",
    },
    uk_UA = {
        native = "Українська",
        automatic = "Автоматично",
        uiLanguage = "Мова інтерфейсу",
        gameLanguage = "Мова гри",
        browse = "Огляд…",
        recheck = "Перевірити ще раз",
        complete = "Повна",
        custom = "Вибіркова",
        completeHelp = "Ядро мода й усі доступні компоненти.",
        customHelp = "Виберіть компоненти для встановлення.",
        coreHint = "Ядро включено. Сцени додають свої карти HD.",
        install = "Установити BG2 HD",
        finishInstall = "Завершити встановлення",
        journal = "Журнал встановлення",
        waiting = "Очікування",
        gameFolder = "Тека гри",
        installType = "Тип встановлення",
        progress = "Перебіг",
        busyWindow = "Інсталятор BG2 HD уже відкрито.",
        searchGame = "Пошук Baldur’s Gate II: Enhanced Edition…",
        chooseFolder = "Виберіть теку з Baldur.exe і chitin.key.",
        gameMissing = "Гру не знайдено. Виберіть її теку.",
        extract = "Розпакуйте BG2 HD в теку гри й перевірте ще раз.",
        checking = "Перевірка гри та EEex…",
        modInstalled = "BG2 HD встановлено",
        countInstalled = "BG2 HD · встановлено компонентів: {0}/{1}",
        steamRepaired = "Гру Steam відновлено",
        steamCompatible = "Сумісна версія Steam",
        vcRequired = "Потрібен Visual C++ x64",
        compatible = "сумісний",
        eeexAbsent = "відсутній · можна встановити",
        eeexInactive = "видалено · можна перевстановити",
        eeexPartial = "Часткове встановлення. Відновіть EEex і перевірте ще раз.",
        eeexMismatch = "Установлена версія несумісна.",
        checkFailed = "Перевірка не вдалася. Див. журнал.",
        eeexPrompt = "Завантажити офіційний інсталятор EEex {0}? Виберіть «Ні», щоб використати локальну копію.",
        eeexHow = "В EEex виберіть зазначену вище теку гри та натисніть 1 (Minimal).",
        eeexInstaller = "Офіційний інсталятор EEex",
        prepare = "Підготовка встановлення…",
        done = "Встановлення завершено",
        failed = "Встановлення перервано",
        refresh = "Оновлення відкриття карт…",
        verify = "Перевірка встановлення…",
        weiduProgress = "WeiDU · Компонент {0} з {1}",
        repairInProgress = "Триває відновлення…",
        uninstall = "Видалити BG2 HD",
        uninstallJournal = "Журнал видалення",
        busyUninstaller = "Вікно BG2 HD уже відкрито.",
        keepEeexTitle = "Зберегти EEex",
        restoreVanillaTitle = "Відновити оригінальну гру",
        continue = "Продовжити",
        uninstallUnavailable = "Не знайдено встановленої версії BG2 HD для видалення.",
        removingBg2hd = "Видалення BG2 HD…",
        restoringVanilla = "Видалення EEex і відновлення оригінальної гри…",
        eeexRetained = "BG2 HD видалено. EEex та InfinityLoader збережено.",
        vanillaRestored = "Оригінальну гру відновлено.",
        vanillaSetupMissing = "У теці гри відсутній setup-EEex.exe.",
        closeBeforeUninstall = "Перед видаленням закрийте гру та InfinityLoader.",
        keepEeex = "Видалити BG2 HD, зберігши EEex та InfinityLoader.",
        removeEeex = "Відновити оригінальну гру. Також видаляє EEex і може вплинути на інші моди.",
        confirmRemove = "Підтвердьте видалення BG2 HD і EEex.",
        eeexOrigin = "EEex міг бути встановлений окремо. Продовжити?",
        cancel = "Скасувати",
        choice = "Ваш вибір",
        yesNo = "1 = Так, 0 = Ні",
        uninstallDone = "BG2 HD видалено.",
        uninstallFailed = "Видалення перервано. Див. діагностику.",
        title = "Параметри BG2 HD",
        visuals = "Графіка",
        interface = "Інтерфейс",
        installation = "Встановлення",
        sprites = "HD-спрайти істот",
        paperdolls = "HD-фігури в інвентарі",
        decor = "HD-анімації областей",
        effects = "HD-ефекти заклинань",
        ground = "HD-значки предметів на землі",
        itemDescriptions = "HD-значки описів предметів",
        mainMenu = "Головне меню HD",
        selector = "Вибір кампанії HD",
        hud = "Інтерфейс гри та HUD HD",
        atlases = "Додаткові атласи інтерфейсу",
        atlasHelp = "Використовують параметри інтерфейсу.",
        decorHelp = "Виберіть області в інсталяторі.",
        maps = "Карти HD",
        movies = "Ролики HD",
        mapOpening = "Швидке відкриття карти області",
        animations = "Власні анімації",
        animationHelp = "Перемкніть встановлені сцени й перезапустіть гру.",
        animationOn = "Увімкнено",
        animationOff = "Вимкнено",
        back = "Назад",
        previous = "Попередня",
        next = "Наступна",
        mapsHelp = "Тут не можна вимкнути карти HD.",
        mapsRemove = "Видаліть BG2 HD, щоб прибрати їх.",
        installed = "Встановлено",
        absent = "Не встановлено",
        unknown = "Стан WeiDU недоступний",
        zones = "Встановлено областей: %d",
        apply = "Застосувати",
        close = "Закрити",
        applyAfterExit = "Застосувати після виходу",
        contentReady = "Застосується після закриття гри.",
        contentPending = "Очікує. Закрийте гру, щоб застосувати.",
        contentError = "Помилка зміни. Див. журнал вмісту.",
        ready = "Перезапустіть гру, щоб застосувати зміни.",
        saved = "Налаштування збережено. Перезапустіть гру.",
        readError = "Не вдалося прочитати конфігурацію BG2 HD.",
        writeError = "Не вдалося зберегти налаштування.",
        openOptions = "Відкрити параметри BG2 HD",
        dayNight = "день і ніч",
        overlay = "технічний шар",
        AR0606 = "Ілюзія Калаха",
        AR0700 = "Обвал на Променаді",
        AR1607 = "Корабельна аварія Сеймона",
        AR2804 = "Басейн Сулданесселлара",
        AR0204 = "Підйомний міст біля озера",
        AR1300 = "Підйомний міст де’Арніз",
        AR1504 = "Стінна пастка в Спеллголді",
        AR1512 = "Блокові пастки в Спеллголді",
        AR1514 = "Рухома стіна в Спеллголді",
        AR2100 = "Пастка в шахті Підмороку",
        AR2102 = "Перетворення Адалон",
        AR2800 = "Палацова брама",
        AR2806 = "Чотири ліани й три паразити",
        AR2900 = "П’ять очей",
        AR3017 = "Скляний купол Карстона",
        AR3021 = "Дві капсули ілітидів",
        core = "Ядро BG2 HD Visual Project",
        sharedArchive = "Спільний архів анімацій областей",
        download = "Завантажити",
        closeGame = "Закрийте гру та InfinityLoader й повторіть спробу.",
        unsupportedGame = "Ця версія гри не підтримується. Перевірте файли у Steam.",
        invalidLanguage = "Виберіть мову, встановлену в теці гри.",
        spriteInterpolation = "Анімація істот 30 кадр/с",
        spritesInfo = "Збільшені істоти, персонажі та монстри. Їх вимкнення вимикає й анімацію 30 кадр/с.",
        spriteInterpolationInfo = "Згладжує анімацію HD-істот інтерпольованими проміжними кадрами. Потребує HD-спрайтів істот.",
        paperdollsInfo = "HD-фігурки персонажів в інвентарі.",
        decorInfo = "Збільшені анімації оточення: вода, вогонь, дим тощо. Області вибираються в інсталяторі.",
        effectsInfo = "Збільшені ефекти заклинань, снарядів і влучань.",
        groundInfo = "Збільшені значки предметів на землі.",
        itemDescriptionsInfo = "Великі зображення предметів в описах.",
        mainMenuInfo = "Збільшені фон і логотип головного меню.",
        selectorInfo = "Збільшений екран вибору кампанії.",
        hudInfo = "Збільшені ігрові меню, кнопки та HUD.",
        atlasesInfo = "Додаткові зображення інтерфейсу, що встановлюються з HD-інтерфейсом. Використовують параметри інтерфейсу.",
        mapsInfo = "HD-карти областей. Тут їх не можна вимкнути: видаліть BG2 HD, щоб прибрати їх.",
        moviesInfo = "HD-ролики. Зміна застосовується після закриття гри.",
        mapOpeningInfo = "Швидше відкриває карту області. Керується інсталятором.",
        visualsInfo = "Виберіть параметр, щоб прочитати його опис. Зміни набудуть чинності після перезапуску гри.",
        interfaceInfo = "Виберіть параметр, щоб прочитати його опис. Зміни набудуть чинності після перезапуску гри.",
        installationInfo = "Вміст, розміщений інсталятором. Ролики можна додати або прибрати після закриття гри.",
        requiresSprites = "Потребує HD-спрайтів істот",
        toApply = "Ще не застосовано",
        switchOn = "Увімкнено",
        switchOff = "Вимкнено",
    },
}

local function iniValue(reader, section, key, fallback)
    if not reader then return fallback end
    local ok, value = pcall(reader, section, key, fallback)
    if ok and value ~= nil then return value end
    return fallback
end

local languageChoice = tonumber(iniValue(Infinity_GetINIValue, "BG2HD", "Options Language", 0)) or 0
if not localeOrder[languageChoice] then languageChoice = 0 end

local function currentLocale()
    local chosen = localeOrder[languageChoice]
    if chosen then return chosen end
    local gameLocale = iniValue(Infinity_GetINIString, "Language", "Text", "en_US")
    return localized[gameLocale] and gameLocale or "en_US"
end

local localeFonts = {
    zh_CN = "NOTOSANS", ko_KR = "NANUM",
    ru_RU = "PTSERIF", uk_UA = "PTSERIF",
}
local localizedFontFields = {}

local function rememberFont(item)
    if not item.text.text then return end
    local field = item.text.font
    local original = field:get()
    if original and original ~= "" then
        localizedFontFields[#localizedFontFields + 1] = {
            field = field, original = EEex_WriteStringCache(original),
        }
    end
end

local function refreshFonts()
    local font = localeFonts[currentLocale()]
    local address = font and EEex_WriteStringCache(font)
    for _, entry in ipairs(localizedFontFields) do
        entry.field:pointTo(address or entry.original)
    end
end

local boolean = {
    ["1"] = true, ["true"] = true, yes = true, on = true,
    ["0"] = false, ["false"] = false, no = false, off = false,
}

-- Preserve untouched bytes, including comments, line endings and other sections.
local function visitSettings(data, visit)
    local section
    return (data:gsub("([^\r\n]*)(\r?\n?)", function(line, ending)
        local header = line:match("^%s*%[%s*(.-)%s*%]%s*$")
        if header then section = header:lower() end
        if section == "shaders" then
            local prefix, name, value, suffix = line:match("^(%s*([%w_]+)%s*=%s*)(.-)(%s*)$")
            local key = name and keyNames[name:lower()]
            if key then
                local replacement = visit(key, value:lower())
                if replacement ~= nil then return prefix .. replacement .. suffix .. ending end
            end
        end
        return line .. ending
    end))
end

local function readSettings(data)
    local values = {}
    visitSettings(data, function(key, value)
        if boolean[value] ~= nil then values[key] = boolean[value] end
    end)
    local settings = {}
    for name, setting in pairs(switches) do
        local active = false
        for _, flag in ipairs(setting.flags) do active = active or values[flag] == true end
        settings[name] = active
    end
    settings.sprites = settings.sprites or values[legacySprites] == true
    for name, parent in pairs(requires) do settings[name] = settings[name] and settings[parent] end
    for _, choice in ipairs(customAnimations) do
        settings[choice.area] = values[choice.flag] ~= false
    end
    return settings
end

local function updatedSettings(data, changes)
    local found = {}
    local updated = visitSettings(data, function(key)
        found[key] = true
        if changes[key] ~= nil then return tostring(changes[key]) end
    end)
    local missing = {}
    for _, key in ipairs(keys) do
        if changes[key] ~= nil and not found[key] then
            missing[#missing + 1] = key .. " = " .. tostring(changes[key])
        end
    end
    if #missing == 0 then return updated end
    local newline = data:find("\r\n", 1, true) and "\r\n" or "\n"
    return updated .. newline .. "[Shaders]" .. newline .. table.concat(missing, newline) .. newline
end

local function readInstallation(data)
    if not data then return nil end
    local state = { maps = 0, decor = 0 }
    for line in data:gmatch("[^\r\n]+") do
        local tp2, id = line:match("^~([^~]+)~%s+#%d+%s+#(%d+)")
        if tp2 and tp2:lower():gsub("\\", "/") == "bg2hd/bg2hd.tp2" then state[tonumber(id)] = true end
    end
    -- Component ranges from the alpha.19 manifest. 3000 is a decor component
    -- within the range of map IDs spaced at intervals of ten.
    for id in pairs(state) do
        if type(id) == "number" then
            if id == 3000 or (id > 3000 and id <= 3258 and id % 10 ~= 0) then
                state.decor = state.decor + 1
            elseif id % 10 == 0 and ((id >= 1000 and id <= 4080) or (id >= 5000 and id <= 5710)) then
                state.maps = state.maps + 1
            end
        end
    end
    return state
end

local function copySettings(settings)
    local copy = {}
    for name, active in pairs(settings) do copy[name] = active end
    return copy
end

local pending, initial, installed, status
local remembered = {}
local cinematicsChoice, contentRequest
local activeTab = 1
local animationPage = 1
BG2HDOptionsRows = pages[1]
BG2HDOptionsSelection = 0

function options.text(key)
    return localized[currentLocale()][key] or labels[key]
end

local function refreshLocalizedLabels()
    refreshFonts()
    if not uiStrings then return end
    uiStrings.BG2HD_Options_Title = options.text("title")
    uiStrings.BG2HD_Options_Description = options.text("openOptions")
end

function options.languageText()
    return options.text("uiLanguage") .. ": " ..
        (languageChoice == 0 and options.text("automatic") or options.text("native"))
end

function options.changeLanguage(step)
    local choice = (languageChoice + step) % (#localeOrder + 1)
    if Infinity_SetINIValue and pcall(Infinity_SetINIValue, "BG2HD", "Options Language", choice) then
        languageChoice = choice
        refreshLocalizedLabels()
    end
end

function options.status()
    if options.isTab(3) then
        if contentRequest == "on" or contentRequest == "off" then return options.text("contentPending") end
        return options.text(contentRequest == "error" and "contentError" or "contentReady")
    end
    return options.text(status or "ready")
end

function options.open()
    refreshLocalizedLabels()
    local data = readConfig and readConfig()
    installed = readInstallation(readInstallLog and readInstallLog())
    contentRequest = readContentRequest and readContentRequest()
    cinematicsChoice = installed and installed[4300] == true
    if contentRequest == "on" then cinematicsChoice = true end
    if contentRequest == "off" then cinematicsChoice = false end
    initial = data and readSettings(data)
    pending = initial and copySettings(initial)
    remembered = {}
    -- Restore the remembered interpolation choice when sprites are enabled again.
    for child, parent in pairs(requires) do
        remembered[child] = initial and (initial[child] or not initial[parent]) or false
    end
    status = initial and "ready" or "readError"
    options.selectTab(1)
    Infinity_PushMenu(menuName)
end

function options.close()
    Infinity_PopMenu(menuName)
end

function options.selectTab(tab)
    activeTab = tab
    if tab == 4 then
        animationPage = 1
        options.turnAnimationPage(0)
    else
        BG2HDOptionsRows = pages[tab]
        BG2HDOptionsSelection = 0
    end
end

function options.showAnimationCatalog()
    return activeTab == 3 and #customAnimations > 0
end

function options.canTurnAnimationPage(step)
    local nextPage = animationPage + step
    return nextPage >= 1 and nextPage <= animationPageCount
end

function options.turnAnimationPage(step)
    if not options.canTurnAnimationPage(step) then return end
    animationPage = animationPage + step
    BG2HDOptionsRows = {}
    local offset = (animationPage - 1) * animationPageSize
    for i = offset + 1, math.min(offset + animationPageSize, #customAnimations) do
        BG2HDOptionsRows[#BG2HDOptionsRows + 1] = customAnimations[i].area
    end
    BG2HDOptionsSelection = 0
end

function options.animationPageText()
    return ("%d / %d"):format(animationPage, animationPageCount)
end

function options.isTab(tab)
    return activeTab == tab
end

function options.tabFrame(tab)
    return (options.isTab(tab) or (tab == 3 and options.isTab(4))) and 2 or 0
end

local function isInstalled(name)
    if not installed then return false end
    if name == "decor" then return installed.decor > 0 end
    local animation = animationByArea[name]
    if animation then return installed[animation.component] == true end
    local setting = switches[name]
    return installed[setting and setting.component or installOnly[name]] == true
end

function options.installStatus(name)
    if not installed then return options.text("unknown") end
    if name == "movies" and (contentRequest == "on" or contentRequest == "off") then
        return options.text("contentPending")
    end
    if name == "maps" or name == "decor" then
        local count = installed[name]
        return options.text("zones"):format(count)
    end
    return options.text(isInstalled(name) and "installed" or "absent")
end

function options.rowText(index)
    local name = BG2HDOptionsRows[index]
    if not name then return "" end
    local animation = animationByArea[name]
    if animation then return animation.area .. " - " .. (options.text(animation.area) or animation.name) end
    local label = options.text(name)
    if switches[name] and installed and not isInstalled(name) then
        return label .. " (" .. options.text("absent") .. ")"
    end
    return label
end

function options.animationStatus(index)
    local area = BG2HDOptionsRows[index]
    if not area then return "" end
    if not pending or not isInstalled(area) then return options.installStatus(area) end
    return options.text(pending[area] and "animationOn" or "animationOff")
end

local function blocked(name)
    local parent = requires[name]
    return parent ~= nil and pending ~= nil and not pending[parent]
end

function options.isReadOnlyRow(index)
    local name = BG2HDOptionsRows[index]
    return name == "maps" or name == "mapOpening" or name == "atlases" or blocked(name)
end

function options.showCheck(index)
    local name = BG2HDOptionsRows[index]
    if name == "movies" then return installed ~= nil and queueCinematics ~= nil end
    return pending ~= nil and name ~= nil and (switches[name] or animationByArea[name]) ~= nil and isInstalled(name)
        and not blocked(name)
end

local function selectedName()
    return BG2HDOptionsRows[BG2HDOptionsSelection]
end

function options.infoTitle()
    return options.text(selectedName() or tabNames[activeTab])
end

function options.infoText()
    -- The game font has no middle dot or dash: keep separators to plain ASCII.
    if options.isTab(4) then return options.text("animationHelp") end
    local name = selectedName() or tabNames[activeTab]
    return options.text(name .. "Info") or ""
end

-- One line under the title: installation, then the pending state of the switch.
function options.infoState()
    local name = selectedName()
    if not name then return "" end
    if animationByArea[name] then return options.animationStatus(BG2HDOptionsSelection) end
    if not installed and name ~= "decor" then return options.text("unknown") end
    if name == "maps" or name == "mapOpening" or name == "atlases" then return options.installStatus(name) end
    if name == "movies" then
        if contentRequest == "on" or contentRequest == "off" then return options.text("contentPending") end
        local text = options.text(cinematicsChoice and "switchOn" or "switchOff")
        if cinematicsChoice ~= (installed[4300] == true) then text = text .. " - " .. options.text("toApply") end
        return text
    end
    if not switches[name] or not pending then return "" end
    if not isInstalled(name) then return options.text("absent") end
    if blocked(name) then return options.text("requiresSprites") end
    local text = options.text(pending[name] and "switchOn" or "switchOff")
    if name == "decor" then text = options.installStatus("decor") .. " - " .. text end
    if pending[name] ~= initial[name] then text = text .. " - " .. options.text("toApply") end
    return text
end

function options.frame(index)
    local name = BG2HDOptionsRows[index]
    if name == "movies" then return cinematicsChoice and 2 or 0 end
    return pending and pending[name] and 2 or 0
end

function options.toggleSelected()
    local index = BG2HDOptionsSelection
    if not options.showCheck(index) then return end
    local name = BG2HDOptionsRows[index]
    if name == "movies" then
        if contentRequest == "on" or contentRequest == "off" then return end
        cinematicsChoice = not cinematicsChoice
        Infinity_PlaySound("GAM_09")
        return
    end
    pending[name] = not pending[name]
    for child, parent in pairs(requires) do
        if parent == name then
            -- Remember the dependent choice so re-enabling the parent restores it.
            if pending[name] then pending[child] = remembered[child] == true
            else remembered[child], pending[child] = pending[child], false end
        end
    end
    status = "ready"
    Infinity_PlaySound("GAM_09")
end

function options.changed()
    if options.isTab(3) then
        return installed ~= nil and queueCinematics ~= nil and contentRequest ~= "on" and contentRequest ~= "off"
            and cinematicsChoice ~= (installed[4300] == true)
    end
    if not pending then return false end
    for name, active in pairs(pending) do
        if (animationByArea[name] ~= nil) == options.isTab(4) and active ~= initial[name] then return true end
    end
    return false
end

function options.applyLabel()
    return options.text(options.isTab(3) and "applyAfterExit" or "apply")
end

function options.apply()
    if not options.changed() then return end
    if options.isTab(3) then
        contentRequest = queueCinematics(cinematicsChoice) and (cinematicsChoice and "on" or "off") or "error"
        return
    end
    local changes = {}
    local animationsTab = options.isTab(4)
    for name, active in pairs(pending) do
        local animation = animationByArea[name]
        if (animation ~= nil) == animationsTab and active ~= initial[name] then
            if animation then changes[animation.flag] = active
            else
                for _, flag in ipairs(switches[name].flags) do changes[flag] = active end
            end
        end
    end
    if not animationsTab and initial.sprites and not pending.sprites then changes[legacySprites] = false end

    local data = readConfig and readConfig()
    if not data then
        status = "readError"
        return
    end
    local updated = updatedSettings(data, changes)
    if not saveConfig or not saveConfig(data, updated) then
        status = "writeError"
        return
    end
    local saved = readSettings(updated)
    for name in pairs(pending) do
        if (animationByArea[name] ~= nil) == animationsTab or pending[name] == initial[name] then
            pending[name] = saved[name]
        end
    end
    initial = saved
    status = "saved"
end

local function addEEexTab()
    local layout = EEex_Options_Private_LayoutText
    if not (EEex_Options_AddTab and EEex_Options_Register and EEex_Options_Option
        and EEex_Options_DisplayEntry and EEex_Options_Widget and layout) then return end

    -- EEex 1.2 has a tab API but no action widget. Use its clickable text layout.
    local widget = setmetatable({}, { __index = EEex_Options_Widget })
    function widget:_buildLayout(_, tabMenu)
        local style = styles.EEex_Options_Button
        return layout.new({
            menuName = tabMenu, font = localeFonts[currentLocale()] or style.font, point = style.point, color = 0xFFFFFF,
            text = options.text("openOptions"), action = options.open,
        })
    end

    local id = "BG2HD.Options.Open"
    EEex_Options_Register(id, EEex_Options_Option.new({ default = 0 }))
    EEex_Options_AddTab("BG2HD_Options_Tab", function()
        return {{EEex_Options_DisplayEntry.new({
            optionID = id, label = "BG2HD_Options_Title", widget = widget,
            description = "BG2HD_Options_Description",
        })}}
    end)
end

local function itemText(item)
    local value = EEex_Menu_GetItemVariant(item.text.text)
    return type(value) == "function" and value() or value
end

local function menuLayout(menu, ignored, buttonPtr)
    local controls = {}
    local width, height = 0, 0
    local item = menu.items
    while item do
        local ptr = EEex_UDToLightUD(item)
        if ptr ~= buttonPtr then
            local area = item.area
            width = math.max(width, area.x + area.w)
            height = math.max(height, area.y + area.h)
            if not ignored[ptr] and (item.type == uiItemType.ITEM_BUTTON or item.type == uiItemType.ITEM_LIST) then
                controls[#controls + 1] = item
            end
        end
        item = item.next
    end

    -- onOpen can run before the engine measures the menu.
    local screenW, screenH = Infinity_GetScreenSize()
    local x, y = menu.offset.x, menu.offset.y
    if menu.ha == 1 then x = x + screenW - width end
    if menu.ha == 2 then x = x + (screenW - width) / 2 end
    if menu.va == 1 then y = y + screenH - height end
    if menu.va == 2 then y = y + (screenH - height) / 2 end
    return { x = -x, y = -y, w = screenW, h = screenH }, controls
end

local function hasRoom(rect, screen, controls)
    if rect.w <= 0 or rect.h <= 0 or rect.x < screen.x or rect.y < screen.y
        or rect.x + rect.w > screen.x + screen.w or rect.y + rect.h > screen.y + screen.h then return false end

    for _, item in ipairs(controls) do
        local other = item.area
        if other.w > 0 and other.h > 0 and rect.x < other.x + other.w and other.x < rect.x + rect.w
            and rect.y < other.y + other.h and other.y < rect.y + rect.h then
            -- The stock menu includes an Android-only button in this area.
            local enabled = EEex_Menu_GetItemFunction(item.reference_enabled)
            if not enabled then return false end
            local ok, isEnabled = pcall(enabled)
            if not ok or isEnabled then return false end
        end
    end
    return true
end

local function addButton(menuName, topOffset, moveReturn)
    local menu = EEex_Menu_Find(menuName)
    if not menu then return end
    local eeexButton, returnButton
    local returnText = getUiString("RETURN_GAME_BUTTON")
    local item = menu.items
    while item do
        local template = item.templateName:get()
        if template == buttonTemplate then return end
        if template == "EEex_Options_TEMPLATE_OpenButton" then eeexButton = item end
        if moveReturn and item.type == uiItemType.ITEM_BUTTON and itemText(item) == returnText then returnButton = item end
        item = item.next
    end
    if not eeexButton or (moveReturn and not returnButton) then return end

    local button = EEex_Menu_InjectTemplateInstance(menuName, buttonTemplate, 0, 0, 0)
    rememberFont(button)
    local buttonPtr = EEex_UDToLightUD(button)
    local ignored = { [EEex_UDToLightUD(eeexButton)] = true }
    if returnButton then ignored[EEex_UDToLightUD(returnButton)] = true end
    local area, anchor = button.area, eeexButton.area
    local returnArea = returnButton and returnButton.area
    local anchorY, returnY
    local visible = false
    local onOpen = EEex_Menu_GetItemFunction(menu.reference_onOpen)
    button.bam.resref = eeexButton.bam.resref
    button.bam.sequence = eeexButton.bam.sequence
    local pad, sourcePad = button.pad, eeexButton.pad
    pad.x, pad.y, pad.w, pad.h = sourcePad.x, sourcePad.y, sourcePad.w, sourcePad.h
    -- Template instances can share registry references. Give each menu its own enabled callback.
    button.reference_enabled.value = EEex_AddToLuaRegistry(function() return visible end)

    EEex_Menu_SetItemFunction(menu.reference_onOpen, function()
        visible = false
        if anchorY then anchor.y, anchorY = anchorY, nil end
        if returnY then returnArea.y, returnY = returnY, nil end
        if onOpen then onOpen() end
        -- Loading more menus can move the menu object after this hook is installed.
        local currentMenu = EEex_Menu_Find(menuName)
        if not currentMenu then return end

        local anchorRect = { x = anchor.x, y = anchor.y + topOffset, w = anchor.w, h = anchor.h }
        local direct = { x = anchor.x, y = anchorRect.y + anchor.h + 5, w = anchor.w, h = anchor.h }
        local back = returnArea and {
            x = returnArea.x, y = direct.y + direct.h + 5, w = returnArea.w, h = returnArea.h,
        }
        local screen, controls = menuLayout(currentMenu, ignored, buttonPtr)
        visible = hasRoom(direct, screen, controls)
            and (topOffset == 0 or hasRoom(anchorRect, screen, controls))
            and (not back or hasRoom(back, screen, controls))
        if not visible then return end
        anchorY, anchor.y = anchor.y, anchorRect.y
        area.x, area.y, area.w, area.h = direct.x, direct.y, direct.w, direct.h
        if back then returnY, returnArea.y = returnArea.y, back.y end
    end)
end

addEEexTab()

local function alignSelectorFooter()
    local menu = EEex_Menu_Find("START")
    if not menu then return end
    local positions = {
        GUIOSTUL = { from = {178, 714, 234, 46}, to = {175, 711, 237, 46} },
        GUIOSTUM = { from = {416, 714, 206, 44}, to = {417, 711, 203, 46} },
        GUIOSTUR = { from = {628, 714, 234, 42}, to = {625, 711, 236, 46} },
    }
    local buttons = {}
    local item = menu.items
    while item do
        if item.type == uiItemType.ITEM_BUTTON then
            local resource = EEex_Menu_GetItemVariant(item.bam.resref)
            local position = type(resource) == "string" and positions[resource:upper()]
            local area = item.area
            if position and area.x == position.from[1] and area.y == position.from[2]
                and area.w == position.from[3] and area.h == position.from[4] then
                resource = resource:upper()
                if buttons[resource] then return end
                buttons[resource] = item
            end
        end
        item = item.next
    end
    -- Apply the three offsets together when START still has its stock layout.
    for resource in pairs(positions) do
        if not buttons[resource] then return end
    end
    for resource, button in pairs(buttons) do
        local area = button.area
        local target = positions[resource].to
        area.x, area.y, area.w, area.h = target[1], target[2], target[3], target[4]
        button.bam.scaletoclip = 1
    end
end

EEex_Menu_AddAfterMainFileLoadedListener(function()
    uiStrings.BG2HD_Options_Tab = "BG2 HD"
    EEex_Menu_LoadFile("BG2HDOPT")
    localizedFontFields = {}
    local menu = EEex_Menu_Find(menuName)
    local item = menu and menu.items
    while item do
        if item.type == uiItemType.ITEM_LIST then
            -- In both option lists, only the first column contains text.
            local label = item.list.columns.items
            while label do
                rememberFont(label)
                label = label.next
            end
        else
            rememberFont(item)
        end
        item = item.next
    end
    addButton("START_OPTIONS", -24, false)
    addButton("ESC_MENU", 0, true)
    refreshLocalizedLabels()
    alignSelectorFooter()
end)
