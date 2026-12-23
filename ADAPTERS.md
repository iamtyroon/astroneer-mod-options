# Adding support for more mods
Native Mod Options 0.2 is **not a universal binary reverse-engineer**. It discovers explicit, bounded, typed settings. It never guesses what an unfamiliar constant means, invents a safe range, or replaces another author's existing native ModConfig.

## Option A: automatic schema discovery (no adapter code)
If a mod already reads/writes JSON configuration, ship the matching JSON Schema alongside it. NMO looks only in the registered mod's own folders: `Astro/Binaries/Win64/ue4ss/Mods/<mod_id>/` or `Astro/Content/Paks/LogicMods/UE4SS/<mod_id>/`. The Classic mod ID must match that directory. It scans `options.json` + `options.schema.json` and `config.json` + `config.schema.json`.

Example `options.json` (the mod must actually consume this file at startup):

```json
{"ride_speed": 12, "show_hint": true, "unrelated_text": "unchanged"}
```

Example `options.schema.json`:

```json
{
  "type": "object",
  "properties": {
    "ride_speed": {"type": "integer", "title": "Ride speed", "minimum": 4, "maximum": 20},
    "show_hint": {"type": "boolean", "title": "Show hints"},
    "unrelated_text": {"type": "string"}
  }
}
```

Integers must have explicit minimum/maximum; optionally supply integer multipleOf, default 1. Numbers require explicit minimum, maximum and multipleOf (step at least .01, no more than two decimal places). Current value and bounds must align with the step. Booleans appear as 0/1. Nested objects with declared properties are supported. Unknown types, arrays, strings, enums, unbounded numbers, expressions and references are not surfaced. Composed or conditional object schemas fail closed rather than ignoring cross-field constraints.

The current value, not a schema's suggested default, is the initial value. NMO backs up the original JSON byte-for-byte, changes only the declared scalar keys when saved in the native menu, leaves unrelated semantic values intact, and restores exact original bytes if all settings reset or NMO is uninstalled. It does not edit world saves or create config files a mod doesn't already use. Game-side rewrites or manual changes cause a safe refusal, not an overwrite.

## Option B: fingerprinted community PAK adapter
For an existing binary mod, an author or reviewer can supply a declarative adapter containing **only** existing tagged numeric properties in the mod's own PAK. NMO includes no binary mod files. The adapter can be a root member `native_mod_options.json` in that mod's PAK (authored by its developer), or `adapters/<mod_id>.json` in this installation folder. Do not provide both. The user must review Setup's preview before installation.

Example schema (illustrative fingerprints, replace with actual 64-character SHA256 hex values):
```json
{
  "schema_version": 1, "mod_id": "ExampleMod", "mod_version": "1.0.0",
  "settings": [{
    "key": "speed", "label": "Ride speed", "type": "number",
    "min": 1, "max": 5, "step": 0.25, "default": 3,
    "asset": "Astro/Content/Mods/Example/Character.uasset",
    "uasset_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
    "uexp_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
    "property": "MaxSpeedScalar", "count": 1
  }]
}
```
The mod ID/version must exactly equal its PAK metadata and be present in Classic's ListOfMods. Use local repak to inspect the two files and hash their exact uncompressed bytes. Verify that the existing four-byte tagged FloatProperty/IntProperty is the intended setting (not just a matching name). `count` is the exact number of same-type tagged fields with that property name and current default in that asset, typically 1. A manifest represents an audited version, not permission to modify any game asset. Numeric range and default must align. Per page up to 64 controls, globally up to 200 newly discovered controls; existing 41 audited controls remain separate.

No raw offsets, scripts, URL fetches, arbitrary paths, binary patch blobs, copied third-party assets, protected item lists, integrator assets, map assets, or assets with bulk companions. A mismatched fingerprint, incorrect tagged-property count/default, overlapping PAK target, duplicate mod ID or uncertain input is rejected. If the player updates the mod, regenerate/retest the adapter fingerprints before reinstalling. Contributions should provide only your reviewed declarative adapter and test evidence, never proprietary game/mod files.

## What discovery cannot do
- An unfamiliar UE4SS Lua script may have arbitrary executable expressions, closures or multiple presets. Those cannot safely be guessed. Existing audited Lua adapters still work; general mods may expose their settings through a real JSON config and schema.
- A hardcoded PAK without a reviewed adapter or native config cannot be configured automatically.
- A mod absent from the already-generated Classic native list is not registered by NMO; integrate the mod normally first.
- A mod with its own native ModConfig page stays untouched.
- Everything is restart-only and Windows runtime support is experimental. Never use your important save for an exploratory compatibility test.
