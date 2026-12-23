# Changelog

## 0.2.0-alpha
- One Setup.cmd wizard detects compatible game installations and exact dependency executables, with explicit opt-in pinned official downloads and SHA256 checks.
- Preview supported pages and skipped mods before installation; Setup also manages apply/status/uninstall.
- Discover bounded boolean/numeric JSON settings from companion schemas for already registered mod IDs; preserve unrelated values and exact original bytes on reset.
- Community PAK adapter format: exact mod/version, asset fingerprints, tagged numeric property type/count, default and bounds. Unknown or overlapping sources are skipped; no arbitrary code.
- Stable dynamic native IDs, restore-safe transactions, original native pages and 41 audited controls retained.
- Added 18 synthetic tests passing on cloud and Windows, plus actual isolated Windows native asset generation, preview and settings/rollback verification. Game-rendered UI remains untested.

## 0.1.0-alpha
- Native Classic ModConfig sliders, generated from the player's own installed example and vanilla slider definitions.
- Preserve existing mod registry entries and other authors' native configuration pages; avoid replacing the integrated PAK or modifying item/printer lists.
- Per-adapter input fingerprint checks, conflict detection, configurable supported mods, and backup/restore for supported locally installed Lua options.
- Apply updated settings only after the game exits; remove generated gameplay overlay when defaults are restored.
- Source-only delivery, no game files, other mod payloads or executable dependencies bundled.
- Experimental: offline package generation and regression checks only. In-game verification and multiplayer compatibility remain open.
