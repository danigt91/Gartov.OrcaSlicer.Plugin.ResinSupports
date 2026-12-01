# Resin Pin Supports for OrcaSlicer

[resin_supports_port.py](resin_supports_port.py) is a standalone **Slicing Pipeline Plugin** for stock OrcaSlicer **2.5.3**. It supports filament-print overhangs with tapered point contacts, shared pillars, flared feet, and optional diagonal bracing. Pins appear as ordinary model walls in Preview, not as native support paths.

<img src="resin-pin-supports.png" alt="Two tapered pins and a diagonal brace supporting a layered overhang" width="480">

## Install and upgrade

1. In **Plugins > Browse plugins > Install local plugin**, choose [resin_supports_port.py](resin_supports_port.py). Activate the package and enable **Resin Pin Supports**. On first load Orca installs its declared NumPy and Shapely dependencies; allow network access for the package installer if needed.
2. In your process settings, search for **Slicing Pipeline Plugin** and add **Resin Pin Supports**. Leave native **Enable support** off and remove any other support-generating pipeline plugin from this process. Do not select the G-code post-processing picker.
3. Use **Plugins > Config > Resin Pin Supports** for global values, or **Process > Plugin Configuration > Configure** for a preset override. In the HTML form, **Save settings** applies your edits. **Load plugin defaults** fills the form without saving; **Restore inherited settings** asks Orca to clear the override. The plugin also reads the object's Orca **Threshold angle** and **On build plate only** settings. A zero angle uses the fork's 30-degree fallback.
4. Slice a small overhang without a raft. In **Preview**, inspect ordinary **Outer wall** paths at the first layer, the pillar junctions and immediately below the overhang. To compare against stock slicing, remove the capability from the process picker and re-slice.

**Upgrading to 1.0.0:** Use **Install local plugin** again, choose the updated file, and confirm replacement. Check that the installed version is **1.0.0** and reopen the configuration panel. Saved settings from 0.1.1 and 0.1.2 use the same keys and do not need a reset. When upgrading from 0.1.0, slice again: 1.0.0 keeps reachable pins by default and warns about missed contacts. Inspect those layers before printing; a completed slice does not mean every overhang is supported.

The settings panel includes the artwork in the Python file itself. OrcaSlicer 2.5.3 does not read a catalog thumbnail from a local `.py` install; [resin-pin-supports.png](resin-pin-supports.png) is available for a catalog submission and is not required for installation.

**Catalog build (Windows x64):** Run `py -3.12 build.py` from the repository root. No extra Python packages are needed. Upload `dist/resin_supports_port_win_x86_64.py` as the plugin and `dist/resin-pin-supports.png` as the catalog image. Include the [AGPLv3 license](LICENSE), also copied to `dist`, when distributing the plugin. Run the command again after a source change to refresh the upload files; `dist` is not tracked by Git.

## Configuration

Configuration values are numbers in millimetres unless otherwise noted. Setting density to zero disables the generator without removing it from the process.

| Config key | Default | Effect |
| --- | ---: | --- |
| `pin_support_density` | 100% | Relative contact density; 100 uses the fork's FDM factor of 3. |
| `pin_support_minimal_distance` | 1.5 | Minimum 3D distance between sampled contacts. |
| `pin_support_pillar_diameter` | 1.4 | Shaft and brace diameter. |
| `pin_support_head_front_diameter` | 0.5 | Nominal tip diameter; must not exceed the shaft diameter. |
| `pin_support_head_width` | 1.0 | Length of the taper below the contact. |
| `pin_support_head_penetration` | 0.3 | Moves the virtual tip into the underside, widening the last printed section. Material inside the model is never extruded twice. |
| `pin_support_base_diameter` | 8.0 | Plate foot diameter; values below shaft diameter disable the flare. Nearby feet may merge. |
| `pin_support_base_height` | 1.0 | Height of the foot taper. Model-anchored pillars do not get a flared foot. |
| `pin_support_max_bridge_length` | 10.0 | Maximum inclined tip-to-pillar span. Zero gives independent vertical pillars. |
| `pin_support_max_tips_per_pillar` | 8 | Maximum contacts per shared pillar, including its original contact. |
| `pin_support_pillar_connection_mode` | `cross` | Neighbor bracing: `cross`, `zigzag`, `dynamic` (cross for tall spans), or `none`. |
| `contact_z_gap_mm` | 0.0 | Air gap under the underside; rounds up to whole available layers. Zero requests touching tips. |
| `side_clearance_mm` | 0.2 | Lateral clearance from the original part on each pin layer. |
| `require_all_contacts` | `false` | Set to `true` to stop the slice before applying any pins to an incompletely supported object. If no requested contacts can be routed, slicing stops in either mode. |

**Port limits:** The fork calls BambuStudio's native SLA solver and writes true support layers. The [Orca 2.5.3 bindings](https://github.com/OrcaSlicer/OrcaSlicer/blob/v2.5.3/src/slic3r/plugin/host/PluginHostSlicing.cpp) instead let this plugin append **object contours** before perimeters are generated. Pins use the first populated model region's material/settings, not a separate support filament or interface. The router is slice-based, not the native SLA mesh solver. Painted supports, enforcer/blocker volumes, rafts, and model lift are not supported. Placement is checked against the current object, not neighboring objects or the printer bed. Thin tips may disappear with a coarse line width; verify Preview before printing.

**Verification:** With Python 3.12+, NumPy and Shapely 2.1+ installed, run `python -m unittest -v test_resin_supports_port`. Set `ORCA_SLICER_CLI` to your OrcaSlicer executable to include the extrusion test. It sends contours produced by the callback test fixture through the real slicer and checks outer-wall extrusion at the foot, shaft and tip. It does not drive the GUI plugin loader or start a print.

## License and attribution

This project is distributed under the [GNU Affero General Public License, version 3](LICENSE) (`AGPL-3.0-only`), without warranty.

The port is based on the [pin support generator from BambuStudio-ResinSupports](https://github.com/stavroskasidis/BambuStudio-ResinSupports/blob/b1f8822b9aeabdca6b5fb2de682e0d9da64ca5af/src/libslic3r/Support/PinSupport.cpp) by Stavros Kasidis and BambuStudio contributors, under the [upstream AGPLv3 license](https://github.com/stavroskasidis/BambuStudio-ResinSupports/blob/b1f8822b9aeabdca6b5fb2de682e0d9da64ca5af/LICENSE). BambuStudio is based on PrusaSlicer by Prusa Research, which is based on Slic3r by Alessandro Ranellucci and other contributors.

Gartov adapted the upstream implementation to Python for OrcaSlicer 2.5.3 (2026-12-01), replacing the native SLA solver and support layers with slice-based routing and object contours. The installable Python file is the plugin's source. When sharing it, include [LICENSE](LICENSE) and preserve the attribution and modification notices. For releases in non-source form, provide the matching Corresponding Source as required by section 6 of the license.