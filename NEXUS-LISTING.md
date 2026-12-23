# Nexus listing copy (for the release author)

**Name:** Native Mod Options

**Summary:** Add native AstroModLoader Classic settings to compatible Astroneer mods, without editing their files manually. Auto-detect declarative settings and use community adapters. Restart-only; local generator, not a modpack.

**About this mod**
Native Mod Options adds sliders to compatible mods in the existing Esc > Mods menu. Adjust supported walking/vehicle speeds, resource yield, lighting, other gameplay values, or the supported public Unified Canisters settings. Your chosen value takes effect the next time you launch Astroneer after a normal quit. The installer examines your own existing Classic integration, preserves other mods' native settings, and refuses unrecognized data or conflicting overrides.

This is a Windows **experimental alpha**, requiring Astroneer 1.40.3.0, AstroModLoader Classic 1.8.2.0, UE4SS, Python, repak CLI 0.2.3 and UAssetGUI 1.1.0. No game/mod assets, other mods or executables are included. Double-click Setup.cmd: detects Steam/common game installations, reuses verified tools and offers opt-in official pinned downloads if needed. Preview eligible pages before installing. The original 41 built-in controls remain; bounded JSON schemas and reviewed PAK adapter manifests can add new mods. Unrecognized hardcoded mods and existing native settings stay untouched. The ZIP contains installer scripts, source and instructions. Install the separately available gameplay mods from their own pages. More details and exact compatibility list in README.

**Testing:** 0.1 passed an isolated Windows asset-generation fixture. 0.2 passed 18 synthetic tests on both cloud and Windows, plus real isolated Windows asset generation (16 pages/40 controls, 62 numeric edits, exact reset/rollback). Actual game-rendered UI, persistence and multiplayer remain unverified. First test with a disposable single-player save. Empty canisters/batteries before reducing capacity. Rebuild after changing installed mods, and uninstall with the included Uninstall.cmd.

**File:** Native Mod Options 0.2.0 Alpha (manual download)
**Source:** https://github.com/iamtyroon/astroneer-mod-options
**Credits:** AstroModLoader Classic and UAssetGUI (atenfyr and contributors), repak (bananaturtlesandwich and contributors), UE4SS contributors and the original mod authors. Astroneer belongs to System Era Softworks. Unofficial and unaffiliated.
