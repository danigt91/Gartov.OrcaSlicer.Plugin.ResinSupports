# Changelog

## [1.4.5] - 2026-12-10

### Changed

- Support tips are even pointier so the contact with the model is as small as possible. The default tip diameter is now 0.2 mm (down from 0.3 mm), and each nozzle profile preset uses a narrower tip: 0.15 mm for 0.2 mm nozzles, 0.2 mm for 0.4 mm, 0.25 mm for 0.6 mm, and 0.3 mm for 0.8 mm.

## [1.4.4] - 2026-12-10

### Changed

- Further increased pillar diameters for 0.4, 0.6, and 0.8 mm nozzle profiles to ensure two wall loops print reliably: 1.3 mm for 0.4 mm nozzles, 1.8 mm for 0.6 mm, and 2.3 mm for 0.8 mm. The 0.2 mm profile remains at 0.96 mm. The default pillar diameter is now 1.3 mm.

## [1.4.3] - 2026-12-10

### Changed

- Fixed single wall loop issue on 0.4, 0.6, and 0.8 mm nozzle profiles by raising the extrusion width estimates to match OrcaSlicer's actual defaults (~1.12× nozzle diameter). The pillar diameters are now: 0.96 mm for 0.2 mm nozzles, 1.06 mm for 0.4 mm, 1.48 mm for 0.6 mm, and 1.98 mm for 0.8 mm. The default pillar diameter is now 1.06 mm.

## [1.4.2] - 2026-12-10

### Changed

- Support trunks are thinner so the two wall loops sit adjacent with no hole in the middle. Each nozzle profile's pillar diameter is now set to the two-wall minimum (two extrusion widths plus one extrusion gap): 0.88 mm for 0.2 mm nozzles, 0.95 mm for 0.4 mm, 1.32 mm for 0.6 mm, and 1.76 mm for 0.8 mm. The default pillar diameter is now 0.95 mm.

## [1.4.1] - 2026-12-10

### Changed

- Support tips are pointier by default so the contact with the model is as small as possible and leaves less mark. The default tip diameter is now 0.3 mm (down from 0.5 mm), and each nozzle profile preset uses a narrower tip: 0.2 mm for 0.2 mm nozzles, 0.3 mm for 0.4 mm, 0.4 mm for 0.6 mm, and 0.5 mm for 0.8 mm.

## [1.4.0] - 2026-12-10

### Added

- Nozzle profile presets (0.2, 0.4, 0.6, 0.8 mm) in the settings panel. Selecting a size fills pillar diameter, tip diameter, foot diameter, minimum contact spacing, maximum branch length, and side clearance with a tuned preset. 0.4 is the default profile.
- Each nozzle profile's pillar diameter is sized so the trunk prints with exactly two wall loops for its nozzle size (two extrusion widths plus one extrusion gap), making the supports more resistant and stable without extra loops for bigger nozzles. With a profile selected, the pillar diameter cannot be saved below that two-wall minimum. The default pillar diameter is now 1.8 mm (up from 1.4 mm) to guarantee two wall loops with a 0.4 mm nozzle.

### Changed

- Pin contours are now emitted as perimeter walls (`stPerimeter`) instead of sparse infill (`stInternal`). This ensures the slicer treats the trunk as an area covered by walls, so the pillars print with the configured number of wall loops instead of a single infill loop.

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