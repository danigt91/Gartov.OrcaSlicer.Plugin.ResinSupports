# Changelog

## [1.3.0] - 2026-12-02

### Added

- Opt-in [custom overhang threshold](README.md#overhang-threshold). Set a plugin-specific angle globally or per process preset while keeping native supports off. Existing configurations continue to use OrcaSlicer's **Threshold angle** by default.

## [1.2.0] - 2026-12-02

### Changed

- Contact density adapts to nozzle diameter and actual layer height while respecting the configured minimum contact spacing.

### Fixed

- Keep contact candidates on narrow overhang extensions that were dropped when sampling a wider connected overhang, including at 0.06 mm layer heights.

## [1.1.1] - 2026-12-02

### Changed

- Renamed the plugin and its slicing pipeline entry to **Resin Supports**. The settings panel, exported 3MF labels, documentation, and catalog thumbnail now use the new name.
- After upgrading, check that existing process presets select **Resin Supports** under **Slicing Pipeline Plugin**.

## [1.1.0] - 2026-12-01

### Added

- Opt-in [separate-part 3MF export](README.md#export-pins-as-a-separate-part). Enable **Export pins as a separate part** to keep the model and generated pins aligned in one object as independently selectable parts. Inline generation remains the default, even with a saved export path.
- OrcaSlicer CLI regression test that imports and re-slices the exported 3MF and checks that both parts survive.

### Fixed

- **Save settings** now validates and saves through OrcaSlicer's plugin API instead of relying on form submission, which is blocked in the embedded settings panel.
- The settings panel distinguishes a saved global configuration from a process override that still needs **Save preset**. It also warns when OrcaSlicer does not confirm the save.

### Documentation

- Updated the embedded plugin description and [OrcaCloud draft](ORCACLOUD_DESCRIPTION.md) with the separate-part export settings, the optional file-write permission prompt, and the process preset save step.

## [1.0.0] - 2026-12-01

First public version of Resin Supports for stock OrcaSlicer 2.5.3.

### Added

- Resin-style supports for FDM overhangs, with tapered point contacts, shared pillars, flared feet, and optional diagonal bracing.
- Configurable pin geometry and spacing, with warnings for missed contacts and an option to require complete coverage.
- Artwork in the settings panel and a [catalog build command](build.py) that generates the Windows x64 upload script, thumbnail, and license.
- [AGPLv3 license](LICENSE) and [upstream attribution](README.md#license-and-attribution) for the BambuStudio ResinSupports port.

### Known limitations

- Pins appear as model walls in Preview, not as the native **Support** line type. They use model extrusion settings and cannot use a separate support filament.