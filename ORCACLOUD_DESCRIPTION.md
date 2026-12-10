# RESIN SUPPORTS
Resin-style point supports for FDM overhangs in OrcaSlicer 2.5.3.
Source and full guide: https://github.com/danigt91/Gartov.OrcaSlicer.Plugin.ResinSupports

## INSTALL
Open Plugins > Browse plugins > Install local plugin, select the downloaded Python script, activate the package, and enable Resin Supports. Allow Orca to install NumPy, Shapely, and Manifold3D if prompted.


## USE
In Process settings, add Resin Supports under Slicing Pipeline Plugin (not G-code post-processing). Turn native Enable support off. Start with one overhanging model on the bed without a raft. Slice the plate and inspect the feet, pillar joins, and tips in Preview under model wall line types, not Support. Pins use the model's filament and extrusion settings.


## CONFIGURE
Open Plugins > Config > Resin Supports for global settings, or Process > Plugin Configuration > Configure for a process override.
Hover over each setting for its allowed values and default.
Click **Save settings** to apply changes, then re-slice. For a process override, also click **Save preset** in OrcaSlicer to keep it. A process override takes precedence over global settings.
**Load plugin defaults** fills the form without saving; **Restore inherited settings** clears the process override. Save the process preset again to keep that reset.

Under **Overhangs**, turn on **Override Orca threshold angle** to set a custom angle while native **Enable support** stays off. With the override off, the plugin uses OrcaSlicer's **Threshold angle**, or 30° if Orca's angle is zero or unset.

| Setting | Default | Allowed values | What it changes |
| --- | --- | --- | --- |
| Nozzle profile | 0.4 | 0.2, 0.4, 0.6, 0.8 | Fills the geometry fields with a preset tuned for a nozzle size. |
| Contact density | 100% | 0 to 500% | Higher density, smaller nozzles, and thinner layers sample more candidate contacts, subject to minimum spacing. Set to 0 to disable the generator. |
| Minimum contact spacing | 1.5 mm | 0 to 20 mm | Minimum 3D distance between sampled contacts. Increase it to reduce crowding. |
| Tip diameter | 0.5 mm | 0.1 to 5 mm | Nominal width at the tip. It must not exceed pillar diameter. |
| Taper length | 1.0 mm | 0 to 20 mm | Height over which the pillar narrows toward the tip. Set to 0 for no tip taper. |
| Tip penetration | 0.3 mm | 0 to 5 mm | Extends the virtual tip upward, which can widen the final printed section without adding material inside the model. |
| Pillar diameter | 1.3 mm | 0.2 to 10 mm | Sets shaft and brace thickness. Keep this at least as large as tip diameter and at least two extrusion widths plus one extrusion gap wide so the trunk prints with at least two wall loops. |
| Foot diameter | 8.0 mm | 0 to 30 mm | Sets the widest part of a bed-anchored pillar's base. |
| Foot height | 1.0 mm | 0 to 10 mm | Sets how far up a flared foot tapers to pillar diameter. Set to 0 to disable the flare. |
| Maximum branch length | 10.0 mm | 0 to 100 mm | Limits angled routes and brace reach. Set to 0 to disable angled routing and bracing. |
| Maximum tips per pillar | 8 | Whole numbers from 1 to 50 | Limits how many contacts can share a pillar. |
| Vertical contact gap | 0.0 mm | 0 to 5 mm | Requested separation below the overhang. It rounds up to available layer boundaries. |
| Side clearance | 0.2 mm | 0 to 5 mm | Lateral space between pins and the model. |
| Override Orca threshold angle | Off | Off, On | On uses the plugin's custom angle; off uses OrcaSlicer's threshold. |
| Custom threshold angle | 30° | 1 to 89° | Overhang threshold when the override is on. Lower angles generally identify more areas for support. |
| Pillar bracing | Cross | Cross, Zigzag, Dynamic, None | Cross adds both diagonals; Zigzag alternates one diagonal; Dynamic switches to Cross with enough spans; None adds no braces. |
| Require all contacts to be supported | Off | Off, On | Off keeps reachable pins and reports missed contacts. On stops the slice if any requested contact cannot be routed. Check Preview before printing. |

### SEPARATE PART EXPORT

| Setting | Default | Allowed values | What it changes |
| --- | --- | --- | --- |
| Export pins as a separate part | Off | Off, On | Off adds pins directly to the sliced model. On writes the model and pins as two selectable parts in one 3MF. |
| 3MF export path | Blank | Absolute path to a new `.3mf` file when export is on | Required only when export is on. A saved path does not turn on export. |

Save settings and slice. Allow write access to the export file or folder if OrcaSlicer prompts. Existing files are never overwritten.

Import the exported 3MF to work with the model and pins as two selectable parts. Export requires one object with one model part and one instance, on a non-belt printer, without a raft or support modifiers. Turn the option off to return to inline pins; the saved path is ignored while export is off.