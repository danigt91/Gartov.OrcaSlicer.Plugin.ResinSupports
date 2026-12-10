# Resin Supports for OrcaSlicer

[resin_supports_port.py](resin_supports_port.py) is a standalone **Slicing Pipeline Plugin** for stock OrcaSlicer **2.5.3**. It supports filament-print overhangs with tapered point contacts, shared pillars, flared feet, and optional diagonal bracing. Pins appear as ordinary model walls in Preview, not as native support paths.

<img src="resin-supports.png" alt="Two tapered pins and a diagonal brace supporting a layered overhang" width="480">

## Install and upgrade

1. In **Plugins > Browse plugins > Install local plugin**, choose [resin_supports_port.py](resin_supports_port.py). Activate the package and enable **Resin Supports**. On first load Orca installs NumPy, Shapely, and Manifold3D; allow network access for the package installer if needed.
2. In your process settings, search for **Slicing Pipeline Plugin** and add **Resin Supports**. Leave native **Enable support** off and remove any other support-generating pipeline plugin from this process. Do not select the G-code post-processing picker.
3. Use **Plugins > Config > Resin Supports** for global values, or **Process > Plugin Configuration > Configure** for a preset override. In the HTML form, **Save settings** applies your edits. **Load plugin defaults** fills the form without saving; **Restore inherited settings** asks Orca to clear the override. See [Overhang threshold](#overhang-threshold) to set a custom angle without enabling native supports. The plugin also reads Orca's **On build plate only** setting.
4. Slice a small overhang without a raft. In **Preview**, inspect ordinary **Outer wall** paths at the first layer, the pillar junctions and immediately below the overhang. To compare against stock slicing, remove the capability from the process picker and re-slice.

**Upgrading to 1.1.0:** Use **Install local plugin** again, choose the updated file, and confirm replacement. Existing pin settings carry over. **Export pins as a separate part** is off by default, so pins are still generated directly in the slice even if an export path is saved.

**Upgrading to 1.4.0:** Use **Install local plugin** again, choose the updated file, and confirm replacement. Existing pin settings carry over. The new **Nozzle profile** selector defaults to **0.4**, which matches the previous behavior; choose another size only if you want its tuned geometry preset.

The settings panel includes the artwork in the Python file itself. OrcaSlicer 2.5.3 does not read a catalog thumbnail from a local `.py` install; [resin-supports.png](resin-supports.png) is available for a catalog submission and is not required for installation.

**Catalog build (Windows x64):** Run `py -3.12 build.py` from the repository root. No extra Python packages are needed. Upload `dist/resin_supports_port_win_x86_64.py` as the plugin and `dist/resin-supports.png` as the catalog image. Include the [AGPLv3 license](LICENSE), also copied to `dist`, when distributing the plugin. Run the command again after a source change to refresh the upload files; `dist` is not tracked by Git.

**OrcaCloud listing:** The [submitted description](ORCACLOUD_DESCRIPTION.md) is kept here for tracking and reuse in future catalog updates.

**Short catalog description:** If the submission form does not accept the full description from the plugin manifest, use this summary:

> Resin-style pin supports for OrcaSlicer 2.5.3. Install and activate the plugin, then add Resin Supports under Process > Slicing Pipeline Plugin. Turn off native Enable support. Tune pins under Plugins > Config, save, and re-slice. Inspect the pins as model walls in Preview. Install steps and settings: https://github.com/danigt91/Gartov.OrcaSlicer.Plugin.ResinSupports

## Export Pins As A Separate Part

Use this workflow when you want pins you can select, hide, delete, or assign a different filament to in **Prepare**. The exporter writes one 3MF with two normal parts under the same object, so moving the object keeps the model and pins aligned.

1. Start with one object, one model part, and one instance on a non-belt printer. Keep native supports off and do not use a raft, support painting, or modifier volumes. Save the original project separately.
2. In **Process > Plugin Configuration > Configure**, turn on **Export pins as a separate part** and set **3MF export path** to an absolute path for a new file in an existing folder, such as `C:\Users\you\Documents\model-with-pins.3mf`. Grant the plugin write access to that file or folder in OrcaSlicer if needed. The plugin never overwrites an existing file.
3. Save settings and slice. With export enabled, the plugin writes the 3MF if it finds printable pins; it does not add pins to that slice's Preview.
4. Open the exported 3MF in OrcaSlicer. Expand the object in the **Objects** list and select its second part to identify the pins; Orca may rename imported parts. Use your original printer, filament, and process presets as appropriate, but remove **Resin Supports** from the process pipeline so it does not generate another set. Slice again and verify the feet, braces, and tips in **Preview**.

The export preserves the relative geometry and sliced orientation, not the original plate position, project presets, paint, or filament assignments. The exported pins are a fixed mesh: changing the model orientation or layer setup can require regenerating them. They still appear as model walls, not native **Support** paths. Turn off **Export pins as a separate part** and save to switch back to inline pins. The configured path is retained but ignored while export is off.

## Configuration

**Keeping settings after a restart:** In **Plugins > Config**, **Save settings** saves the global values directly. In **Process > Plugin Configuration > Configure**, **Save settings** applies an override to the current process only. Close the configuration dialog, then use OrcaSlicer's **Save preset** control next to the process preset name (or save as a new user preset) to keep that override. A process override takes precedence over global values; to use global values again, select **Restore inherited settings** and save the process preset again.

Hover over a setting's label or control for its range, default, and effect. Start with the defaults on a small overhang, then change one setting at a time: use density and spacing to tune the number of contact points, and use tip diameter and vertical gap to tune the contact with the part. **Save settings** and slice again after each change. Check the first layer for the feet and the layers just below the overhang for the tips. If Orca reports missed contacts, inspect those areas before printing; try reorienting the model or adjusting routing and clearance.

### Nozzle profiles

The **Nozzle profile** selector at the top of the settings panel fills the geometry fields with a preset tuned for a nozzle size:

| Profile | Pillar diameter | Tip diameter | Foot diameter | Min. contact spacing | Max. branch length | Side clearance |
| --- | --- | --- | --- | --- | --- | --- |
| 0.2 mm | 0.96 mm | 0.15 mm | 4.0 mm | 1.0 mm | 6.0 mm | 0.1 mm |
| 0.4 mm | 1.3 mm | 0.2 mm | 8.0 mm | 1.5 mm | 10.0 mm | 0.2 mm |
| 0.6 mm | 1.8 mm | 0.25 mm | 11.0 mm | 2.0 mm | 14.0 mm | 0.3 mm |
| 0.8 mm | 2.3 mm | 0.3 mm | 14.0 mm | 2.5 mm | 18.0 mm | 0.4 mm |

Each profile's pillar diameter is sized so the trunk prints with exactly two wall loops for its nozzle size (two extrusion widths plus one extrusion gap), which keeps the supports more resistant and stable without adding extra loops for bigger nozzles. The diameter is kept at that minimum so the two loops sit adjacent and the trunk has no hole in the middle. When a profile is selected, the pillar diameter cannot be set below that two-wall minimum.

**0.4** is the default profile. Choosing a size only fills the form; the fields stay editable, so you can fine-tune afterwards. **Save settings** and re-slice to apply.

![Resin Supports configuration panel in OrcaSlicer with the default settings shown](images/config.png)

| Setting | Default | Allowed values | What it changes |
| --- | --- | --- | --- |
| Nozzle profile | 0.4 | 0.2, 0.4, 0.6, 0.8 | Fills the geometry fields with a preset tuned for a nozzle size: pillar diameter, tip diameter, foot diameter, minimum contact spacing, maximum branch length, and side clearance. Changing the profile only fills the form; edit the fields afterwards if needed, then save. |
| Contact density | 100% | 0 to 500% | Higher density, smaller nozzles, and thinner layers sample more candidate contacts, subject to minimum spacing. The reference is a 0.4 mm nozzle and 0.20 mm layer. Sampling uses the actual height of each overhang layer and the smallest configured nozzle on multi-nozzle printers. Set to 0 to disable the generator without removing it from the process. |
| Minimum contact spacing | 1.5 mm | 0 to 20 mm | Minimum 3D distance between sampled contacts. Increase it to reduce crowding. A value of 0 disables the minimum-distance check, but density still sets the sampling pitch. |
| Tip diameter | 0.2 mm | 0.1 to 5 mm | Nominal width at the tip. Keep it small so the contact with the model is a point and leaves as little mark as possible. It must not exceed pillar diameter. A tip narrower than the extrusion width can disappear in Preview. |
| Taper length | 1.0 mm | 0 to 20 mm | Height over which the pillar narrows toward the tip. A longer taper is more gradual and leaves less room for angled branches. Set to 0 for no tip taper. |
| Tip penetration | 0.3 mm | 0 to 5 mm | Extends the virtual tip upward, which can widen the final printed section. It does not erase the contact gap or add overlapping extrusion inside the model. |
| Pillar diameter | 1.3 mm | 0.2 to 10 mm | Sets shaft and brace thickness. Wider pillars use more material and need more room around the model. Keep this at least as large as tip diameter and at least two extrusion widths plus one extrusion gap wide so the trunk prints with at least two wall loops. |
| Foot diameter | 8.0 mm | 0 to 30 mm | Sets the widest part of a bed-anchored pillar's base. At or below pillar diameter there is no flare. Nearby feet can merge. |
| Foot height | 1.0 mm | 0 to 10 mm | Sets how far up a flared foot tapers to pillar diameter. Set to 0 to disable the flare. Pillars anchored to the model have no flared foot. |
| Maximum branch length | 10.0 mm | 0 to 100 mm | Limits angled routes from contacts to pillars and the distance between braced pillars. Set to 0 to disable angled routing and bracing. |
| Maximum tips per pillar | 8 | Whole numbers from 1 to 50 | Limits how many contacts can share a pillar, including its own tip if it has one. Lower values can create more independent pillars. |
| Vertical contact gap | 0.0 mm | 0 to 5 mm | Requested separation below the overhang. It rounds up to available layer boundaries. Zero requests touching tips; a larger gap may ease removal but can leave no room for a pin under low overhangs. |
| Side clearance | 0.2 mm | 0 to 5 mm | Lateral space between pins and the model. Increasing it can narrow pins or block routes. Zero removes the extra clearance, but overlapping model material is still excluded. |
| Override Orca threshold angle | Off | Off, On | Off uses OrcaSlicer's **Threshold angle**. On uses the custom angle below instead. |
| Custom threshold angle | 30° | 1 to 89° | Overhang threshold used when the override is on. The default value is ignored while the override is off. |
| Pillar bracing | Cross | Cross, Zigzag, Dynamic, None | Cross adds both diagonals; Zigzag alternates a single diagonal; Dynamic switches to Cross when at least three spans fit; None adds no braces. Braces that hit the model are skipped. |
| Require all contacts to be supported | Off | Off, On | Off keeps reachable pins and warns about missed contacts. On stops the slice before applying pins if any requested contact cannot be routed. If all requested contacts are missed, the slice stops in either mode. |
| Export pins as a separate part | Off | Off, On | Off adds pins directly to the sliced model part. On writes the model and pins as two selectable parts in one 3MF instead. |
| 3MF export path | Blank | Absolute path to a new `.3mf` file when export is on | Required only when export is on. A saved path does not turn on export. |

### Overhang threshold

In the plugin configuration, open **Overhangs**, turn on **Override Orca threshold angle**, and enter a **Custom threshold angle** from 1° to 89°. Lower angles generally identify more areas for support. Click **Save settings** and re-slice with native **Enable support** still off. For a process override, also save the process preset to keep the change.

With the override off (the default), the plugin uses OrcaSlicer's **Threshold angle** for the object. If Orca's angle is zero or unset, the plugin falls back to 30°.

**Port limits:** The fork calls BambuStudio's native SLA solver and writes true support layers. The [Orca 2.5.3 bindings](https://github.com/OrcaSlicer/OrcaSlicer/blob/v2.5.3/src/slic3r/plugin/host/PluginHostSlicing.cpp) instead let this plugin append **object contours** before perimeters are generated. Pins use the first populated model region's material/settings, not a separate support filament or interface. The router is slice-based, not the native SLA mesh solver. Painted supports, enforcer/blocker volumes, rafts, and model lift are not supported. Placement is checked against the current object, not neighboring objects or the printer bed. Thin tips may disappear with a coarse line width; verify Preview before printing.

**Verification:** With Python 3.12+, NumPy, Shapely 2.1+, and Manifold3D installed, run `python -m unittest -v test_resin_supports_port`. Set `ORCA_SLICER_CLI` to your OrcaSlicer executable to include the inline extrusion and 3MF import round-trip tests. The tests do not drive the GUI plugin loader or start a print.

## Preview examples

Three views of a sliced model in OrcaSlicer Preview. Look for the flared feet at the build plate, diagonal braces between pillars, and tapered tips beneath overhangs. The pins are shown as model walls, not native **Support** paths.

<a href="images/example_1.png"><img src="images/example_1.png" alt="Oblique view showing tall pin pillars, diagonal braces, and flared feet" width="270"></a>
<a href="images/example_2.png"><img src="images/example_2.png" alt="Side view showing diagonal braces between adjacent pin pillars" width="270"></a>
<a href="images/example_3.png"><img src="images/example_3.png" alt="Opposite view showing pin supports beneath model overhangs at several heights" width="270"></a>

## License and attribution

This project is distributed under the [GNU Affero General Public License, version 3](LICENSE) (`AGPL-3.0-only`), without warranty.

The port is based on the [pin support generator from BambuStudio-ResinSupports](https://github.com/stavroskasidis/BambuStudio-ResinSupports/blob/b1f8822b9aeabdca6b5fb2de682e0d9da64ca5af/src/libslic3r/Support/PinSupport.cpp) by Stavros Kasidis and BambuStudio contributors, under the [upstream AGPLv3 license](https://github.com/stavroskasidis/BambuStudio-ResinSupports/blob/b1f8822b9aeabdca6b5fb2de682e0d9da64ca5af/LICENSE). BambuStudio is based on PrusaSlicer by Prusa Research, which is based on Slic3r by Alessandro Ranellucci and other contributors.

Gartov adapted the upstream implementation to Python for OrcaSlicer 2.5.3 (2026-12-01), replacing the native SLA solver and support layers with slice-based routing and object contours. The installable Python file is the plugin's source. When sharing it, include [LICENSE](LICENSE) and preserve the attribution and modification notices. For releases in non-source form, provide the matching Corresponding Source as required by section 6 of the license.