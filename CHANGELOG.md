# Changelog

## 0.1.0-alpha
- Native Classic ModConfig sliders, generated from the player's own installed example and vanilla slider definitions.
- Preserve existing mod registry entries and other authors' native configuration pages; avoid replacing the integrated PAK or modifying item/printer lists.
- Per-adapter input fingerprint checks, conflict detection, configurable supported mods, and backup/restore for supported locally installed Lua options.
- Apply updated settings only after the game exits; remove generated gameplay overlay when defaults are restored.
- Source-only delivery, no game files, other mod payloads or executable dependencies bundled.
- Experimental: offline package generation and regression checks only. In-game verification and multiplayer compatibility remain open.
