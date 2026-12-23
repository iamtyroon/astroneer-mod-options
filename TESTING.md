# Verification for 0.2.0-alpha

## 0.2 additions (18 synthetic tests passed on cloud and Windows)

- Discovery of bounded integer/float and boolean JSON controls, stable slots, native page preservation and unknown mod skip.
- Refusal of conditional schemas, duplicates, invalid values, linked/escaped files, asset hash/default/version conflicts and executable adapter fields.
- Steam external library app manifest detection, wrong-game rejection, wrong dependency and download hash handling, tested verified download with synthetic bytes.
- Preview without game/state writes; synthetic fresh install, changed settings, malformed saved value refusal, exact original JSON restoration/reset and uninstall preserving all original PAKs and unrelated saves.

The synthetic integration test mocks only native Unreal asset generation and Windows process/tool interfaces.

**Actual isolated Windows fixture:** using real locally installed Classic 1.8.2.0, repak 0.2.3, UAssetGUI 1.1.0 and legitimate local game/mod assets, generated native registry + widgets for 16 pages / 40 controls, including previously unsupported example declaration and PAK manifest pages; preserved the existing native probe page, verified 62 numeric asset field changes plus declared JSON changes, refused corrupt saved settings without altering outputs, restored defaults and uninstalled with identical original PAK and config hashes. Fixed a Windows long-temp-path issue and verified preview independently reports all 16 pages without writing game files. No actual game launch or important save was used. The proprietary fixture is not distributed.

## 0.1 prior Windows offline evidence

## Passed locally (offline)

- Seven synthetic source tests (run with `py -3 -m unittest discover -s tests -v`): saved-setting boundaries, malformed input, defaults, native registry preserving existing mappings, unique native save-slot identifiers, Lua adapter generation, safe PAK-member paths.
- Isolated Windows integration fixture generated using legitimate local Astroneer 1.40.3.0 data, Classic 1.8.2.0 and independently supplied known mods: **15 pages, 40 controls**, 68 tagged numeric asset edits, all four compatible local Lua adapters. The native registry serialization roundtrip retained existing native pages. All preexisting PAK hashes remained identical throughout.
- HoverboardBoost was correctly skipped in the fixture because BetterVehiclesMod supplied the same target asset. A second fixture without the conflicting PAK recognized HoverboardBoost and patched its expected single numeric field.
- Every active control exercised using synthetic native saved values. Corrupted slider data refused without overwriting the generated PAK; resetting controls to exact installed defaults removed generated gameplay PAK. Uninstall restored all four adapter script copies, removed only owned files, and left original PAK hashes intact.

The integration fixture is intentionally not shipped: it contains local game/mod inputs. The test suite that ships is synthetic and has no copied game assets, world saves, or third-party executables.

## Required live acceptance test

The first real player test remains open. No claim of actual game-rendered UI, automatic worker execution, live game behavior, or multiplayer compatibility.

1. Use an already working Classic 1.8.2.0 and UE4SS installation with MoveSpeedPlus 1.0.0 on Astroneer 1.40.3.0.
2. Close Astroneer. Install through Install.cmd or the documented CLI.
3. Launch normally into a disposable single-player world; open Esc > Mods > Move Speed Plus. Confirm the slider title and original default 1275 are visible.
4. Set 1500, release slider, quit normally to desktop. Check local-state/last-session.txt or manually run Apply.cmd with game closed. Relaunch.
5. Verify slider persistence and changed movement in the disposable world, then reset to 1275 and repeat.
6. Verify another mod's preexisting native page remains visible. For any settings that lower capacity, empty affected containers first. If testing a separate mod set, uninstall first and integrate it normally.
7. Close game, uninstall, confirm original values and original mod list. Do not use original worlds for exploratory checks.

Record any failures without uploading protected game data or personal saves. If a setting is not visible in the native menu, do not count that adapter as live verified.
