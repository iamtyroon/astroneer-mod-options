# Native Mod Options for Astroneer

[Nexus Mods listing and downloads](https://www.nexusmods.com/astroneer/mods/263)

**Experimental alpha 0.1.0.** Configure supported community mods through Astroneer's existing AstroModLoader Classic pause-menu Mods page, rather than opening mod files. Change a slider in-game, quit normally, wait a few seconds, and get the new value on the next launch.

This is a **local generator**, not another mod manager and not a bundled mod collection. It reads the player's own assets and makes locally generated PAKs and reversible script adapters. No vanilla game files, modified community-mod assets, third-party executables or personal save data are distributed. Original PAK archives are never overwritten.

## Before installing

- Windows Astroneer **1.40.3.0** (tested asset format, UE 4.27), single-player only in this alpha. Other versions and platforms are unverified.
- AstroModLoader **Classic 1.8.2.0**, with normal integration completed and existing Mods menu working, plus a compatible [UE4SS](https://github.com/atenfyr/RE-UE4SS/releases) setup. Obtain Classic from [its official releases](https://github.com/atenfyr/AstroModLoader-Classic/releases). The public build consumes the existing integration registry; it will not recreate item lists or correct a broken integration. It skips existing native mod settings (they are not replaced).
- [Python for Windows](https://www.python.org/downloads/windows/) 3.10 or newer with the Python launcher and `pythonw.exe`. Tested with 3.14.6.
- [repak CLI](https://github.com/bananaturtlesandwich/repak/releases) 0.2.3 and [UAssetGUI](https://github.com/atenfyr/UAssetGUI/releases) 1.1.0, downloaded separately from the official release pages. The tested UAssetGUI binary SHA256 is `b7d75c0893f1a60e565853ae638bc21f2416cd12c2d9d854e297abb87ceb3263`; the tested repak SHA256 is `fcd538e5994b9bb833622d425ae346f4e0692f02d4b0025114a559f9b6286022`. No dependency is fetched automatically.
- Install the gameplay mods separately from their authors. The installer checks known asset fingerprints and option-file templates, skips incompatible versions/overlapping assets, and requires at least one supported non-configurable mod registered by Classic.
- Back up your saves using the game or normal local backup tools. **Do not use an important save for the first test. Empty affected containers and batteries before lowering capacities.** For newly crafted items, some settings affect only newly created objects.

## Install and use

1. Extract this ZIP into a permanent, writable folder. Do **not** extract over your Astroneer folder; do not move or delete the extracted folder while installed.
2. Close Astroneer. Complete the usual Classic integration before running the installer. If your setup automatically rebuilds the integrated PAK on every launch, use a manual integration workflow while testing this alpha. Rebuilding or changing mods invalidates the generated registry.
3. Double-click `Install.cmd`. Pick the Astroneer installation folder containing `Astro` and `build.version`, and locate your separately downloaded `repak.exe` and `UAssetGUI.exe`. Review the selected paths and type y to install. A terminal alternative is:
   ```powershell
   py -3 native_mod_options.py install --game "C:\Path\To\Astroneer" --repak "C:\Tools\repak.exe" --uassetgui "C:\Tools\UAssetGUI.exe"
   ```
   Unsupported or conflicting mods appear as "Skipping". The generator can take a minute or more, depending on how many supported pages are present. Close the game before running it.
4. Launch Astroneer normally. Use a disposable solo world. Open **Esc > Mods / Mod Options**, then choose a supported mod. For example, Move Speed Plus has a walking speed slider with the original tested default of 1275.
5. Select 1500, release the slider, quit normally to desktop and wait several seconds. Relaunch. Check the slider and player speed. Return the slider to 1275 and repeat to reset. If the helper did not run after exit, double-click `Apply.cmd` with the game closed, then relaunch.
6. Every change is **restart-only**, not live in your current session. A small UE4SS Lua helper starts Python with the game and waits for its process to exit. It does not connect to the internet, install services, or read worlds.

## Supported adapters

Each entry is optional. These are verified **input versions**, not a promise every variant will be recognized. The fingerprint guard recognizes the audited payloads, including identical repacked assets. A mod already exposing its own settings is skipped, not overridden.

| Mod ID / tested version | Options |
|---|---|
| AstralCompass 1.0.6 | Label size |
| BetterLighting75% 1.0.0 | Light radius |
| BetterVehiclesMod 1.0.4 | Rover, rail and VTOL speed |
| HoverboardBoost 1.0.0 | Speed multiplier (skipped when another installed PAK overrides the board) |
| LongerJetpackFlightTimex5 1.0.0 | Fuel usage |
| MegaLevelingBlock 1.0.0 | Stamp size and number of uses |
| MoreResourcex20 1.0.0 | Resource yield |
| MoreSoilx100 1.0.0 | Soil yield |
| MoveSpeedPlus 1.0.0 | Walking speed |
| PowerOverhaulx10 1.0.0 | Output, battery capacity |
| SoilCentrifugeRecipesx8 1.0.0 | Output ratio |
| TetherBundleCapacityx50InstantFull 1.0.0 | Tethers per new bundle |
| JumpsTweaksMod 0.1.2 | Jump impulse, air control and max fall velocity (first preset; original keybinding retained) |
| TerrainToolMod (audited script template) | Help font size and position |
| ConsoleEnablerMod (audited script template) | Refresh console after respawn (F10 retained) |
| Native Unified Canisters public option template | 10 capacities, 8 transfer rates, only for the compatible independent Unified Canisters release |

The maximum catalog is 41 controls across 16 mods. The exact count depends on what you have registered and on compatible fingerprints. The Lua adapters require matching local option/script templates and mod IDs already listed by Classic. Fixed-function or unrecognized entries remain as originally provided; the installer does not invent configuration controls.

## Uninstall, troubleshooting and updating

- With Astroneer closed, double-click `Status.cmd` to check the installation, or `Apply.cmd` to retry the pending settings. On normal game exit the helper writes `local-state/last-session.txt`.
- The integration registry, original PAK hashes and source scripts are checked before applying changes. If a mod changes or integration regenerates, the helper refuses to replace gameplay assets. Uninstall before changing the mod set or rebuilding Classic; then integrate normally and reinstall.
- To remove the mod, close Astroneer and double-click `Uninstall.cmd`. It removes only recognized locally generated PAKs/worker files and restores backed-up option files exactly. It refuses if any managed file has been modified by hand. It does not remove world saves or native config slots.
- Files under `local-state/` contain your private local install manifest, backups and runtime data. **Do not publish or upload that directory.** Keep the original extracted software folder so the uninstaller and helpers remain available. If the worker is blocked and you use a manual apply, close the game first.
- No automatic restart, global background service or admin/antivirus bypass is needed. For protected install folders, use a user-writable installation and never disable security software as a workaround.
- Local settings use the game's `%LOCALAPPDATA%\Astro\Saved\SaveGames\NMO_CFG_V1_*.savecfg` or `.sav` slots. Uninstall preserves these preference slots. Reinstall on the same Windows account can therefore pick up earlier choices.

## Testing and source

Run `py -3 -m unittest discover -s tests -v`. The synthetic tests cover bounded saved-value parsing, default/limit values, corrupt file rejection, unique slots, native mapping preservation, local script adaptation and safe archive paths. An additional isolated Windows fixture was built using personally installed game assets, local original mod PAKs and local dependency binaries (not shipped). No original gameplay PAKs or world saves are edited by this portable installer.

**Important:** in-game menu rendering, player effect, actual engine persistence and multiplayer have not been certified for this public alpha. Use the test above and report only what you actually observe. File defects via [GitHub issues](https://github.com/iamtyroon/astroneer-mod-options/issues), with the version, skipped adapter message, and sanitized error excerpt if available (never game PAKs or world saves).

Source: [iamtyroon/astroneer-mod-options](https://github.com/iamtyroon/astroneer-mod-options). See NOTICE.md and CHANGELOG.md.
