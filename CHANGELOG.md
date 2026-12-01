# Changelog

## [1.1.0] - 2026-12-01

### Added

- Opt-in [separate-part 3MF export](README.md#export-pins-as-a-separate-part). Enable **Export pins as a separate part** to keep the model and generated pins aligned in one object as independently selectable parts. Inline generation remains the default, even with a saved export path.
- OrcaSlicer CLI regression test that imports and re-slices the exported 3MF and checks that both parts survive.

## [1.0.0] - 2026-12-01

First public version of Resin Pin Supports for stock OrcaSlicer 2.5.3.

### Added

- Resin-style supports for FDM overhangs, with tapered point contacts, shared pillars, flared feet, and optional diagonal bracing.
- Configurable pin geometry and spacing, with warnings for missed contacts and an option to require complete coverage.
- Artwork in the settings panel and a [catalog build command](build.py) that generates the Windows x64 upload script, thumbnail, and license.
- [AGPLv3 license](LICENSE) and [upstream attribution](README.md#license-and-attribution) for the BambuStudio ResinSupports port.

### Known limitations

- Pins appear as model walls in Preview, not as the native **Support** line type. They use model extrusion settings and cannot use a separate support filament.