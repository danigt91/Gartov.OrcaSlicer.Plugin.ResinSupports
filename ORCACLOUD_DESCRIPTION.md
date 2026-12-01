# RESIN SUPPORTS
Resin-style point supports for FDM overhangs in OrcaSlicer 2.5.3.
Source and full guide: https://github.com/danigt91/Gartov.OrcaSlicer.Plugin.ResinSupports

## INSTALL
Open Plugins > Browse plugins > Install local plugin, select the downloaded Python script, activate the package, and enable Resin Pin Supports. Allow Orca to install NumPy, Shapely, and Manifold3D if prompted.


## USE
In Process settings, add Resin Pin Supports under Slicing Pipeline Plugin (not G-code post-processing). Turn native Enable support off. Start with one overhanging model on the bed without a raft. Slice the plate and inspect the feet, pillar joins, and tips in Preview under model wall line types, not Support. Pins use the model's filament and extrusion settings.


## CONFIGURE
Open Plugins > Config > Resin Pin Supports for global settings, or Process > Plugin Configuration > Configure for a process override.
Hover over each setting for its allowed values and default.
Click **Save settings** to apply changes, then re-slice. For a process override, also click **Save preset** in OrcaSlicer to keep it. A process override takes precedence over global settings.
**Load plugin defaults** fills the form without saving; **Restore inherited settings** clears the process override. Save the process preset again to keep that reset.

## SEPARATE PART EXPORT
**Export pins as a separate part** is off by default, so pins are added directly to the sliced model. To export instead, enable it and enter an absolute **3MF export path** to a new `.3mf` file in an existing folder. Save settings, then slice. Allow write access to the export file or folder if OrcaSlicer prompts. Existing files are never overwritten.

Import the exported 3MF to work with the model and pins as two selectable parts. Export requires one object with one model part and one instance, on a non-belt printer, without a raft or support modifiers. Turn the option off to return to inline pins; the saved path is ignored while export is off.

#### CONTACTS
Contact density controls how many points are sampled (0 disables pins);
**Minimum contact spacing** prevents crowding;
**Tip diameter** controls the contact size and must not exceed the pillar diameter;
**Taper length** controls how gradually the tip narrows;
**Tip penetration** can widen the final printed section without adding material inside the model.

#### PILLARS AND FEET
**Pillar diameter** sets shaft and brace thickness;
**Foot diameter and Foot height** set the width and taper height of the flare on bed-anchored pillars.

#### ROUTING
**Maximum branch length** limits angled routes and brace reach (0 disables both);
**Maximum tips per pillar** limits how many contacts share a pillar;
**Vertical contact gap** leaves space below the overhang in whole printable layers;
**Side clearance** leaves lateral space around the model.
#### BRACING AND COVERAGE
Choose Cross, Zigzag, Dynamic, or None.
Require all contacts to be supported stops slicing if any requested contact cannot be routed.
With it off, reachable pins are kept and missed contacts are reported; if every requested contact is missed, slicing stops either way. Check Preview before printing.