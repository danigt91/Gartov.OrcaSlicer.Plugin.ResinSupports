# Changelog

## [1.0.0] - 2026-12-01

First public version of Resin Pin Supports for stock OrcaSlicer 2.5.3.

### Added

- Resin-style supports for FDM overhangs, with tapered point contacts, shared pillars, flared feet, and optional diagonal bracing.
- Configurable pin geometry and spacing, with warnings for missed contacts and an option to require complete coverage.
- Artwork in the settings panel and a [catalog build command](build.py) that generates the Windows x64 upload script, thumbnail, and license.
- [AGPLv3 license](LICENSE) and [upstream attribution](README.md#license-and-attribution) for the BambuStudio ResinSupports port.

### Known limitations

- Pins appear as model walls in Preview, not as the native **Support** line type. They use model extrusion settings and cannot use a separate support filament.