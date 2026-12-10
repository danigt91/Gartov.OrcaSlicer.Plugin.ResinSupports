# /// script
# requires-python = ">=3.12"
# dependencies = ["shapely~=2.1", "numpy>=1.26", "manifold3d>=3.3,<4"]
#
# [tool.orcaslicer.plugin]
# name = "Resin Supports"
# description = "Resin-style point supports for FDM overhangs in OrcaSlicer 2.5.3. INSTALL: Open Plugins > Browse plugins > Install local plugin, select the downloaded Python script, activate the package, and enable Resin Supports. Allow Orca to install NumPy, Shapely, and Manifold3D if prompted. USE: In Process settings, add Resin Supports under Slicing Pipeline Plugin (not G-code post-processing). Turn native Enable support off. Start with one overhanging model on the bed without a raft. Slice the plate and check Preview under model wall line types, not Support. Pins use the model's filament and extrusion settings. CONFIGURE: Open Plugins > Config > Resin Supports for global settings, or Process > Plugin Configuration > Configure for a process override. Hover over each setting for its allowed values and default. Under Overhangs, enable Override Orca threshold angle to set a custom angle from 1 to 89 degrees; otherwise the plugin uses OrcaSlicer's Threshold angle. Click Save settings, then re-slice. For a process override, also click Save preset in OrcaSlicer to keep it. Load plugin defaults fills the form without saving; Restore inherited settings clears the override. SEPARATE PART EXPORT: Export pins as a separate part is off by default. To export the model and pins as two selectable parts in one 3MF, enable it and set 3MF export path to an absolute path for a new .3mf file in an existing folder. Save settings, then slice. Allow write access if OrcaSlicer prompts. Existing files are never overwritten. When export is off, the path is ignored and pins are added directly to the slice. Export requires one object, one model part, one instance, and a non-belt printer without raft or support modifiers. Source and full guide: https://github.com/danigt91/Gartov.OrcaSlicer.Plugin.ResinSupports"
# author = "Gartov"
# version = "1.4.5"
# type = "slicing-pipeline"
# ///
"""Resin Supports for OrcaSlicer 2.5.3.

Copyright (C) 2026 Gartov (OrcaSlicer adaptation).
Upstream pin support generator: Stavros Kasidis and BambuStudio contributors.
https://github.com/stavroskasidis/BambuStudio-ResinSupports/blob/b1f8822b9aeabdca6b5fb2de682e0d9da64ca5af/src/libslic3r/Support/PinSupport.cpp
Modified by Gartov as a Python port for OrcaSlicer (2026-12-01).
SPDX-License-Identifier: AGPL-3.0-only

You may redistribute and/or modify this program under the GNU Affero General
Public License, version 3. It is provided without any warranty. See the
accompanying LICENSE or https://www.gnu.org/licenses/agpl-3.0.html.
"""

import json
import math
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from html import escape
from io import BytesIO
from itertools import product
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import shapely
import numpy as np
import orca
from shapely.geometry import LineString, Point, Polygon, box


_NUMBERS = {
    "pin_support_pillar_diameter": (1.8, 0.2, 10),
    "pin_support_head_front_diameter": (0.2, 0.1, 5),
    "pin_support_head_penetration": (0.3, 0, 5),
    "pin_support_head_width": (1.0, 0, 20),
    "pin_support_base_diameter": (8.0, 0, 30),
    "pin_support_base_height": (1.0, 0, 10),
    "pin_support_density": (100, 0, 500),
    "pin_support_minimal_distance": (1.5, 0, 20),
    "pin_support_max_bridge_length": (10.0, 0, 100),
    "pin_support_max_tips_per_pillar": (8, 1, 50),
    "custom_threshold_angle": (30, 1, 89),
    "contact_z_gap_mm": (0.0, 0, 5),
    "side_clearance_mm": (0.2, 0, 5),
}
_DEFAULTS = {key: limits[0] for key, limits in _NUMBERS.items()}
_DEFAULTS["pin_support_pillar_connection_mode"] = "cross"
_DEFAULTS["use_custom_threshold_angle"] = False
_DEFAULTS["require_all_contacts"] = False
_DEFAULTS["export_separate_parts"] = False
_DEFAULTS["separate_part_3mf_path"] = ""
_DEFAULTS["nozzle_profile"] = "0.4"

_REFERENCE_NOZZLE = 0.4
_REFERENCE_LAYER_HEIGHT = 0.2

_NOZZLE_PROFILES = {
    "0.2": {"pin_support_pillar_diameter": 0.96, "pin_support_head_front_diameter": 0.15,
            "pin_support_base_diameter": 4.0, "pin_support_minimal_distance": 1.0,
            "pin_support_max_bridge_length": 6.0, "side_clearance_mm": 0.1},
    "0.4": {"pin_support_pillar_diameter": 1.3, "pin_support_head_front_diameter": 0.2,
            "pin_support_base_diameter": 8.0, "pin_support_minimal_distance": 1.5,
            "pin_support_max_bridge_length": 10.0, "side_clearance_mm": 0.2},
    "0.6": {"pin_support_pillar_diameter": 1.8, "pin_support_head_front_diameter": 0.25,
            "pin_support_base_diameter": 11.0, "pin_support_minimal_distance": 2.0,
            "pin_support_max_bridge_length": 14.0, "side_clearance_mm": 0.3},
    "0.8": {"pin_support_pillar_diameter": 2.3, "pin_support_head_front_diameter": 0.3,
            "pin_support_base_diameter": 14.0, "pin_support_minimal_distance": 2.5,
            "pin_support_max_bridge_length": 18.0, "side_clearance_mm": 0.4},
}
# Each profile's pillar diameter is sized so the trunk prints exactly two wall
# loops for its nozzle size (2 x extrusion width + 1 x extrusion gap). The
# diameter is kept at that minimum so the two loops sit adjacent and the trunk
# has no hole in the middle. Bigger nozzles keep the same loop count; only the
# loop width grows.
_MIN_WALLS = 2
# Extrusion width per nozzle size, used to size the pillar diameters.
# OrcaSlicer's default extrusion width is ~1.12x the nozzle diameter.
_NOZZLE_EXTRUSION_WIDTH = {"0.2": 0.24, "0.4": 0.46, "0.6": 0.68, "0.8": 0.9}
# Extrusion gap per nozzle size (~10% of the width). Two adjacent wall loops are
# spaced one extrusion width plus one gap apart, so a trunk needs an extra gap
# beyond two widths to actually print two separate loops.
_NOZZLE_EXTRUSION_GAP = {"0.2": 0.04, "0.4": 0.05, "0.6": 0.06, "0.8": 0.08}


def _min_pillar_diameter(nozzle: str) -> float:
    """Smallest pillar diameter that still prints at least _MIN_WALLS walls."""
    width = _NOZZLE_EXTRUSION_WIDTH.get(nozzle, float(nozzle))
    gap = _NOZZLE_EXTRUSION_GAP.get(nozzle, width * 0.1)
    return round(_MIN_WALLS * width + (_MIN_WALLS - 1) * gap, 2)
_NOZZLE_KEYS = ("pin_support_pillar_diameter", "pin_support_head_front_diameter",
                "pin_support_base_diameter", "pin_support_minimal_distance",
                "pin_support_max_bridge_length", "side_clearance_mm")
_NOZZLE_HELP = {
    "0.2": "Fine pins for a 0.2 mm nozzle: 0.96 mm pillars, 0.15 mm tips, 4 mm feet, 1.0 mm spacing, 6 mm branches, 0.1 mm clearance.",
    "0.4": "Default: standard pins for a 0.4 mm nozzle: 1.3 mm pillars, 0.2 mm tips, 8 mm feet, 1.5 mm spacing, 10 mm branches, 0.2 mm clearance.",
    "0.6": "Sturdy pins for a 0.6 mm nozzle: 1.8 mm pillars, 0.25 mm tips, 11 mm feet, 2.0 mm spacing, 14 mm branches, 0.3 mm clearance.",
    "0.8": "Heavy pins for a 0.8 mm nozzle: 2.3 mm pillars, 0.3 mm tips, 14 mm feet, 2.5 mm spacing, 18 mm branches, 0.4 mm clearance.",
}


def _nozzle_profile_values(name):
    """Pin geometry defaults for a nozzle profile; unknown names resolve to the reference 0.4 mm set."""
    profile = _NOZZLE_PROFILES.get(name, _NOZZLE_PROFILES["0.4"])
    return {key: profile[key] for key in _NOZZLE_KEYS}


def _resolve_nozzle(name, configured):
    """Map a nozzle profile name to the diameter used for density scaling."""
    if name in _NOZZLE_PROFILES:
        return float(name)
    return _nozzle_diameter(configured)

_NUMBER_HELP = {
    'pin_support_density': 'Controls how closely candidate contacts are sampled. Smaller nozzles and thinner layers sample more densely, relative to a 0.4 mm nozzle and 0.20 mm layer. Minimum contact spacing still applies. Zero disables pin generation.',
    'nozzle_profile': 'Selects a preset of pin geometry defaults for a nozzle size. Default: 0.4. Changing the profile fills the geometry fields with that preset; you can still edit them afterwards.',
    'pin_support_minimal_distance': 'Minimum 3D distance between sampled contacts. Raise it to prevent crowding; lowering it allows closer contacts but does not override the density limit.',
    'pin_support_head_front_diameter': 'Nominal diameter at the narrow end of a support tip. Keep it small so the contact with the model is a point and leaves as little mark as possible. It must not exceed the pillar diameter. A tip narrower than the extrusion width may disappear in Preview.',
    'pin_support_head_width': 'Vertical length of the taper below the contact. Longer tapers narrow more gradually and leave less vertical room for angled branches. Zero disables the tip taper.',
    'pin_support_head_penetration': 'Extends the virtual tip upward, which can widen the last printed section of the taper. It does not close the vertical contact gap or add overlapping extrusion inside the model.',
    'pin_support_pillar_diameter': 'Diameter of support shafts and diagonal braces. Wider pillars use more material and leave less room around the model. Keep this at least as large as the tip diameter and at least two extrusion widths plus one extrusion gap wide so the trunk prints with at least two wall loops. The nozzle profile presets size it for exactly two loops.',
    'pin_support_base_diameter': 'Diameter of the flared foot on bed-anchored pillars. At or below the pillar diameter there is no flare. Nearby feet may merge; check the first layer in Preview.',
    'pin_support_base_height': 'Vertical distance over which a bed-anchored foot tapers down to the pillar diameter. Zero disables the foot flare. Pillars anchored to the model have no flared foot.',
    'pin_support_max_bridge_length': 'Limits angled contact-to-pillar routes and the distance between pillars that can be braced. Zero disables angled routing and bracing, leaving vertical pillars only.',
    'pin_support_max_tips_per_pillar': 'Maximum number of contacts assigned to a pillar, counting its original contact if it has one. Use whole numbers. Lowering it can lead to more independent pillars.',
    'custom_threshold_angle': 'Overhang angle used when the custom override is enabled. Otherwise the angle comes from OrcaSlicer.',
    'contact_z_gap_mm': 'Requested vertical separation between the support tip and the underside. The actual gap is rounded up to available layer boundaries. Zero requests touching tips; increasing the gap can make removal easier, but can leave low overhangs without room for a pin.',
    'side_clearance_mm': 'Horizontal clearance from the original model on each pin layer. Increasing it can narrow the pin or block a route near the part. Zero removes the extra clearance, but overlapping model material is still excluded.',
}

_ARTWORK = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360" width="640" height="360"
role="img" aria-label="Two tapered pins supporting a layered overhang">
<rect width="640" height="360" rx="24" fill="#182827"/>
<path d="M94 300H546M130 314H510" fill="none" stroke="#52716b" stroke-width="3" stroke-linecap="round"/>
<path d="M236 277 253 260V173L263 150 273 173V260L290 277Z
M379 277 396 260V173L406 150 416 173V260L433 277Z" fill="#60dbc0"/>
<path d="M270 236 399 197" stroke="#60dbc0" stroke-width="13"/>
<path d="M270 237 399 198" stroke="#182827" stroke-width="2" opacity=".35"/>
<path d="M138 62H504V145H197V277H138Z" fill="#f2bd77"/>
<path d="M138 83H504M138 104H504M138 125H504M138 146H197M138 167H197
M138 188H197M138 209H197M138 230H197M138 251H197" stroke="#a96536" stroke-width="3"/>
<path d="M124 277H516" stroke="#9fbbb1" stroke-width="5" stroke-linecap="round"/>
</svg>'''


def _config_html():
        groups = (
                ('Nozzle', (('nozzle_profile', 'Nozzle profile', ''),)),
                ('Contacts', (('pin_support_density', 'Contact density', '%'),
                                            ('pin_support_minimal_distance', 'Minimum contact spacing', 'mm'),
                                            ('pin_support_head_front_diameter', 'Tip diameter', 'mm'),
                                            ('pin_support_head_width', 'Taper length', 'mm'),
                                            ('pin_support_head_penetration', 'Tip penetration', 'mm'))),
                ('Pillars and feet', (('pin_support_pillar_diameter', 'Pillar diameter', 'mm'),
                                                            ('pin_support_base_diameter', 'Foot diameter', 'mm'),
                                                            ('pin_support_base_height', 'Foot height', 'mm'))),
                ('Routing', (('pin_support_max_bridge_length', 'Maximum branch length', 'mm'),
                                         ('pin_support_max_tips_per_pillar', 'Maximum tips per pillar', ''),
                                         ('contact_z_gap_mm', 'Vertical contact gap', 'mm'),
                                         ('side_clearance_mm', 'Side clearance', 'mm'))),
                ('Overhangs', (('custom_threshold_angle', 'Custom threshold angle', 'deg'),)),
        )
        sections = []
        for title, fields in groups:
                rows = []
                if title == 'Overhangs':
                        help_text = "Off (default): use OrcaSlicer's Threshold angle. On: use the custom threshold angle below."
                        rows.append(f'<label title="{help_text}">Override Orca threshold angle'
                                                f'<input type="checkbox" name="use_custom_threshold_angle" title="{help_text}"></label>')
                for field in fields:
                        key, label, unit = field
                        if key == 'nozzle_profile':
                                options = ''.join(f'<option value="{name}">{name}</option>'
                                                                  for name in _NOZZLE_PROFILES)
                                help_text = escape(_NOZZLE_HELP['0.4'])
                                rows.append(f'<label title="{help_text}"><span>{label}</span>'
                                                                f'<select name="{key}" title="{help_text}">{options}</select></label>')
                                continue
                        default, minimum, maximum = _NUMBERS[key]
                        step = '1' if key == 'pin_support_max_tips_per_pillar' else 'any'
                        suffix = unit if unit == '%' else f' {unit}' if unit else ''
                        help_text = escape(f'{_NUMBER_HELP[key]} Range: {minimum} to {maximum}{suffix}. Default: {default}{suffix}.')
                        rows.append(f'<label title="{help_text}"><span>{label} <small>{unit}</small></span>'
                                                f'<input title="{help_text}" type="number" name="{key}" value="{default}" min="{minimum}" '
                                                f'max="{maximum}" step="{step}" required></label>')
                sections.append(f'<fieldset><legend>{title}</legend>{"".join(rows)}</fieldset>')
        return '''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Resin Supports</title>
<style>:root{color-scheme:light dark;accent-color:#008776}*{box-sizing:border-box}
body{margin:12px;font:14px 'Segoe UI',sans-serif}form{max-width:35rem}fieldset{border:0;padding:0;margin:0 0 1rem;min-width:0}
legend{font-weight:600;padding:0 0 5px;border-bottom:1px solid GrayText;width:100%}
label{display:grid;grid-template-columns:minmax(0,1fr) minmax(5rem,28%);gap:.6rem;align-items:center;margin:.45rem 0}
small{color:GrayText}input,select,button{font:inherit;padding:.25rem .4rem}input,select{width:100%;min-width:0}
input[type=checkbox]{width:auto;justify-self:end}.actions{display:flex;gap:.45rem;flex-wrap:wrap}
header{display:flex;align-items:center;gap:.75rem;margin-bottom:1rem}
header svg{width:96px;height:54px;flex:none}h1{font-size:1.15rem;line-height:1.25;margin:0}header small{display:block;margin-top:.2rem}
output{display:block;margin:.5rem 0}output:empty{display:none}</style></head><body>
<header>''' + _ARTWORK + '''<div><h1>Resin Supports</h1><small>by Gartov</small></div></header>
<form id="settings">''' + ''.join(sections) + '''
<fieldset><legend>Bracing and coverage</legend><label title="Choose how nearby pillars are connected: Cross adds both diagonals; Zigzag alternates a single diagonal; Dynamic uses Cross when at least three spans fit and Zigzag otherwise; None adds no braces. Default: Cross. Braces that hit the model are skipped.">Pillar bracing<select name="pin_support_pillar_connection_mode" title="Choose how nearby pillars are connected: Cross adds both diagonals; Zigzag alternates a single diagonal; Dynamic uses Cross when at least three spans fit and Zigzag otherwise; None adds no braces. Default: Cross. Braces that hit the model are skipped.">
<option value="cross">Cross</option><option value="zigzag">Zigzag</option><option value="dynamic">Dynamic</option>
<option value="none">None</option></select></label>
<label title="Off (default): keep reachable pins and warn about missed contacts. On: stop the slice before applying pins to the object if any requested contact cannot be routed. If no requested contacts can be routed, slicing stops in either mode.">Require all contacts to be supported<input type="checkbox" name="require_all_contacts" title="Off (default): keep reachable pins and warn about missed contacts. On: stop the slice before applying pins to the object if any requested contact cannot be routed. If no requested contacts can be routed, slicing stops in either mode."></label></fieldset>
<fieldset><legend>Separate part export</legend>
<label><span>Export pins as a separate part</span><input type="checkbox" name="export_separate_parts" title="Off (default): generate pins in the same model part. On: export the model and pins as two selectable parts in one 3MF instead of adding pins to the slice."></label>
<label><span>3MF export path</span><input type="text" name="separate_part_3mf_path" title="Default: blank. When separate part export is on, enter an absolute path to a new .3mf file in an existing folder. Existing files are never overwritten."></label></fieldset>
<div class="actions"><button type="button" id="save">Save settings</button><button type="button" id="defaults">Load plugin defaults</button>
<button type="button" id="restore">Restore inherited settings</button></div><output role="status" id="status"></output></form>
<p>Copyright &copy; 2026 Gartov (OrcaSlicer adaptation). Based on the work of Stavros Kasidis and BambuStudio contributors.
You may redistribute this plugin under the <a href="https://www.gnu.org/licenses/agpl-3.0.html">GNU AGPL v3</a>.
It comes with no warranty.</p>
<script>const defaults=''' + json.dumps(_DEFAULTS) + ''';
const profiles=''' + json.dumps(_NOZZLE_PROFILES) + ''';
const form=document.querySelector('form'), statusText=document.querySelector('output'), api=window.orca;
const exportParts=form.elements.namedItem('export_separate_parts'), exportPath=form.elements.namedItem('separate_part_3mf_path');
const customThreshold=form.elements.namedItem('use_custom_threshold_angle'), customAngle=form.elements.namedItem('custom_threshold_angle');
const nozzleProfile=form.elements.namedItem('nozzle_profile');
let pending=null, saveTimeout=null, readOnly=true;
function show(values){for(const [key,fallback] of Object.entries(defaults)){
    const field=form.elements.namedItem(key), value=values[key] ?? fallback;
    if(field.type==='checkbox')field.checked=value;else field.value=value;
}}
function syncConditionalFields(){exportPath.disabled=readOnly || !exportParts.checked;exportPath.required=exportParts.checked;
    customAngle.disabled=readOnly || !customThreshold.checked;}
function applyNozzleProfile(){const profile=profiles[nozzleProfile.value];if(!profile)return;
    for(const [key,value] of Object.entries(profile)){const field=form.elements.namedItem(key);if(field)field.value=value;}}
nozzleProfile.onchange=()=>{applyNozzleProfile();statusText.textContent='Nozzle profile applied. Save settings to keep it.';};
function lock(locked){for(const field of form.querySelectorAll('input,select,button'))field.disabled=locked;syncConditionalFields();}
lock(true);
api.onConfig(config=>{const values={...defaults,...config}, context=api.getContext();
    readOnly=!!context.readOnly;lock(readOnly);
    if(pending){
        const confirmed=Object.keys(defaults).every(key=>values[key]===pending[key]);
        clearTimeout(saveTimeout);pending=null;
        if(!confirmed && !readOnly){statusText.textContent='OrcaSlicer did not return the submitted settings. Check the dialog for an error and try again.';return;}
        statusText.textContent=context.scope==='preset'?'Applied to the current process. Save the process preset in OrcaSlicer to keep these changes.':'Global settings saved.';
    }
    show(values);syncConditionalFields();
    if(readOnly)statusText.textContent='Read-only configuration.';
});
form.oninput=()=>{syncConditionalFields();statusText.textContent='';};
document.querySelector('#save').onclick=()=>{
    if(readOnly)return;
    if(!form.reportValidity()){statusText.textContent='Check the highlighted field before saving.';return;}
    if(customAngle.disabled && !(customAngle.valueAsNumber>=Number(customAngle.min) && customAngle.valueAsNumber<=Number(customAngle.max)))
        customAngle.value=defaults.custom_threshold_angle;
    const values={};for(const key of Object.keys(defaults)){const field=form.elements.namedItem(key);
        values[key]=field.type==='checkbox'?field.checked:field.type==='number'?field.valueAsNumber:field.value;}
    if(values.pin_support_head_front_diameter>values.pin_support_pillar_diameter){statusText.textContent='Tip diameter must not exceed pillar diameter.';
        form.elements.namedItem('pin_support_head_front_diameter').focus();return;}
    const minPillar=profiles[nozzleProfile.value]?.pin_support_pillar_diameter;
    if(minPillar && values.pin_support_pillar_diameter<minPillar){statusText.textContent='Pillar diameter must be at least '+minPillar+' mm for the '+nozzleProfile.value+' mm nozzle profile so the trunk prints with at least two wall loops.';
        form.elements.namedItem('pin_support_pillar_diameter').focus();return;}
    clearTimeout(saveTimeout);pending=values;statusText.textContent='Saving...';
    saveTimeout=setTimeout(()=>{if(pending)statusText.textContent='Save not confirmed. Check the OrcaSlicer dialog for an error before closing.';},5000);
    api.saveConfig(values);
};
document.querySelector('#defaults').onclick=()=>{show(defaults);applyNozzleProfile();syncConditionalFields();statusText.textContent='Defaults loaded. Save settings to apply.';};
document.querySelector('#restore').onclick=()=>{clearTimeout(saveTimeout);pending=null;statusText.textContent='';api.restoreDefaults();};</script></body></html>'''


def _settings(raw):
    values = json.loads(raw or "{}")
    if not isinstance(values, dict):
        raise ValueError("Pin configuration must be a JSON object")
    settings = _DEFAULTS.copy()
    key = "nozzle_profile"
    profile = values.get(key, settings[key])
    if profile not in _NOZZLE_PROFILES:
        raise ValueError(f"{key} must be 0.2, 0.4, 0.6 or 0.8")
    settings[key] = profile
    for key, (default, low, high) in _NUMBERS.items():
        value = values.get(key, _nozzle_profile_values(profile).get(key, default))
        if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f"{key} must be a number from {low} to {high}")
        settings[key] = value
    key = "pin_support_max_tips_per_pillar"
    if int(settings[key]) != settings[key]:
        raise ValueError(f"{key} must be a whole number")
    key = "pin_support_pillar_connection_mode"
    mode = values.get(key, settings[key])
    if mode not in ("cross", "zigzag", "dynamic", "none"):
        raise ValueError(f"{key} must be cross, zigzag, dynamic or none")
    settings[key] = mode
    custom_threshold = values.get('use_custom_threshold_angle', settings['use_custom_threshold_angle'])
    if not isinstance(custom_threshold, bool):
        raise ValueError('use_custom_threshold_angle must be true or false')
    settings['use_custom_threshold_angle'] = custom_threshold
    if settings["pin_support_head_front_diameter"] > settings["pin_support_pillar_diameter"]:
        raise ValueError("Contact tip must not be wider than the pillar")
    if profile in _NOZZLE_PROFILES:
        minimum = _min_pillar_diameter(profile)
        if settings["pin_support_pillar_diameter"] < minimum:
            raise ValueError(f"Pillar diameter must be at least {minimum} mm for the {profile} mm nozzle profile "
                             f"so the trunk prints with at least {_MIN_WALLS} wall loops")
    strict = values.get("require_all_contacts", settings["require_all_contacts"])
    if not isinstance(strict, bool):
        raise ValueError("require_all_contacts must be true or false")
    settings["require_all_contacts"] = strict
    export_parts = values.get('export_separate_parts', settings['export_separate_parts'])
    if not isinstance(export_parts, bool):
        raise ValueError('Export pins as a separate part must be true or false')
    destination = values.get('separate_part_3mf_path', '')
    if not isinstance(destination, str):
        raise ValueError('3MF export path must be text')
    destination = destination.strip()
    if export_parts and (not Path(destination).is_absolute() or Path(destination).suffix.lower() != '.3mf'):
        raise ValueError('Enter an absolute path to a new .3mf file')
    settings['export_separate_parts'] = export_parts
    settings['separate_part_3mf_path'] = destination
    return settings


@dataclass(frozen=True)
class _Slice:
    bottom: float
    top: float
    solid: object

    @property
    def middle(self):
        return (self.bottom + self.top) * 0.5


class _Cancelled(Exception):
    pass


def _check(cancelled):
    if cancelled():
        raise _Cancelled


def _parts(shape, kind):
    if shape.is_empty:
        return
    if shape.geom_type == kind:
        yield shape
    elif hasattr(shape, "geoms"):
        for part in shape.geoms:
            yield from _parts(part, kind)


def _samples(patch, pitch, tip_radius):
    inset = patch.buffer(-tip_radius)
    regions = (patch,) if inset.is_empty else (inset, patch.difference(inset.buffer(pitch)))
    for island in (island for region in regions for island in _parts(region, "Polygon")):
        left, low, right, high = island.bounds
        rows = max(1, math.ceil((high - low) / pitch))
        first_row = (low + high - (rows - 1) * pitch) / 2
        for row in range(rows):
            ordinate = first_row + row * pitch
            cut = island.intersection(LineString([(left, ordinate), (right, ordinate)]))
            for span in _parts(cut, "LineString"):
                start, _, end, _ = span.bounds
                count = max(1, math.ceil((end - start) / pitch))
                first_column = (start + end - (count - 1) * pitch) / 2
                for column in range(count):
                    yield first_column + column * pitch, ordinate


def _nozzle_diameter(raw):
    try:
        diameters = [float(value) for value in (raw or '').split(',')]
    except ValueError:
        return _REFERENCE_NOZZLE
    return min((value for value in diameters if math.isfinite(value) and value > 0), default=_REFERENCE_NOZZLE)


def _contacts(layers, settings, threshold, cancelled, nozzle=_REFERENCE_NOZZLE):
    density = settings["pin_support_density"]
    if density == 0:
        return
    distance = settings["pin_support_minimal_distance"]
    pitch_squared = 11.1 / (3.0 * density / 100) * (nozzle / _REFERENCE_NOZZLE)
    tangent = math.tan(math.radians(min(89, threshold + 1) if threshold > 0 else 30))
    tip_radius = settings["pin_support_head_front_diameter"] / 2
    occupied = defaultdict(list)
    for index in range(1, len(layers)):
        _check(cancelled)
        lower, upper = layers[index - 1:index + 1]
        if upper.solid.is_empty or upper.solid.equals(lower.solid):
            continue
        height = upper.top - upper.bottom
        pitch = max(distance * (1 + 1e-12), math.sqrt(pitch_squared * (height / _REFERENCE_LAYER_HEIGHT)))
        reach = (upper.middle - lower.middle) / tangent
        patches = []
        for island in _parts(upper.solid, "Polygon"):
            overlap = island.intersection(lower.solid)
            unsupported = island if overlap.area == 0 else island.difference(overlap.buffer(reach))
            patches.extend(_parts(unsupported, "Polygon"))
        for patch in patches:
            for sample, (horizontal, vertical) in enumerate(_samples(patch, pitch, tip_radius)):
                if sample % 128 == 0:
                    _check(cancelled)
                point = (horizontal, vertical, upper.bottom)
                if distance:
                    cell = tuple(math.floor(value / distance) for value in point)
                    col, row, level = cell
                    nearby = (other for dx, dy, dz in product((-1, 0, 1), repeat=3)
                              for other in occupied.get((col + dx, row + dy, level + dz), ()))
                    if any(math.dist(point, other) < distance for other in nearby):
                        continue
                    occupied[cell].append(point)
                yield index, (horizontal, vertical)


def _pin_radius(z, bottom, top, pillar, foot, foot_height, tip, head_length):
    """Radius at a slice plane in mm; inputs are radii, not UI diameters."""
    if not bottom <= z <= top:
        return 0.0
    radius = pillar
    if foot_height > 0 and z < bottom + foot_height:
        radius += (foot - pillar) * (1.0 - (z - bottom) / foot_height)
    if head_length > 0 and z > top - head_length:
        radius = min(radius, tip + (pillar - tip) * (top - z) / head_length)
    return radius


@dataclass
class _Member:
    start: tuple
    end: tuple
    bottom: float
    top: float
    neck: float = 0.0
    contact: bool = True
    foot: bool = False

    def center(self, z):
        run = self.top - self.neck - self.bottom
        fraction = min(1.0, max(0.0, (z - self.bottom) / run)) if run > 0 else 1.0
        return tuple(start + (end - start) * fraction for start, end in zip(self.start, self.end))


@dataclass
class _Pillar:
    member: _Member
    tips: int = 1


class _Routes:
    def __init__(self, layers, settings, cancelled):
        self.layers = layers
        self.settings = settings
        self.cancelled = cancelled
        self.zs = [layer.middle for layer in layers]
        self.tops = [layer.top for layer in layers]
        self.ground = layers[0].bottom
        bounds = [layer.solid.bounds for layer in layers if not layer.solid.is_empty]
        self.envelope = None
        if bounds:
            left, low, right, high = zip(*bounds)
            self.envelope = box(min(left), min(low), max(right), max(high))
        self.keepouts = {}
        self.pillars = []
        self.cells = defaultdict(list)
        self.members = []
        self.accepted = 0
        self.rejected = 0
        self.lowest_missed_z = None

    def indices(self, member):
        ceilings = self.tops if member.contact else self.zs
        return range(bisect_left(self.zs, member.bottom), bisect_right(ceilings, member.top + 1e-8))

    def keepout(self, index):
        if index not in self.keepouts:
            solid = self.layers[index].solid
            gap = self.settings['side_clearance_mm']
            shape = solid.buffer(gap) if gap and not solid.is_empty else solid
            shapely.prepare(shape)
            self.keepouts[index] = shape
        return self.keepouts[index]

    def clear(self, member):
        indices = self.indices(member)
        if not indices:
            return False
        for index in indices:
            if index % 64 == 0:
                _check(self.cancelled)
            if shapely.intersects_xy(self.keepout(index), *member.center(self.zs[index])):
                return False
        return True

    def cell(self, xy):
        size = self.settings['pin_support_max_bridge_length'] or 1
        return tuple(math.floor(value / size) for value in xy)

    def neighbours(self, xy):
        span = self.settings['pin_support_max_bridge_length']
        if span <= 0:
            return []
        col, row = self.cell(xy)
        candidates = ((math.dist(xy, self.pillars[index].member.start), index)
                      for dx, dy in product((-1, 0, 1), repeat=2)
                      for index in self.cells.get((col + dx, row + dy), ()))
        return sorted(item for item in candidates if item[0] <= span)

    def attach(self, layer_index, xy, plate_only):
        cfg = self.settings
        top = self.layers[layer_index].bottom - cfg['contact_z_gap_mm']
        neck = cfg['pin_support_head_width']
        for distance, index in self.neighbours(xy):
            trunk = self.pillars[index]
            if trunk.tips >= cfg['pin_support_max_tips_per_pillar']:
                continue
            join = min(top - neck - distance, trunk.member.top - trunk.member.neck)
            if join <= trunk.member.bottom or math.hypot(distance, top - neck - join) > cfg['pin_support_max_bridge_length']:
                continue
            branch = _Member(trunk.member.start, xy, join, top, neck)
            if self.clear(branch):
                trunk.tips += 1
                self.members.append(branch)
                return True

        bottom = self.ground
        for index in range(layer_index - 1, -1, -1):
            if index % 64 == 0:
                _check(self.cancelled)
            if shapely.intersects_xy(self.layers[index].solid, *xy):
                bottom = self.layers[index].top
                break
        shaft = _Member(xy, xy, bottom, top, neck, foot=bottom == self.ground)
        if (shaft.foot or not plate_only) and self.clear(shaft):
            self.add_pillar(shaft)
            return True

        reach = min(cfg['pin_support_max_bridge_length'] / math.sqrt(2), top - neck - self.zs[0])
        if reach <= 0 or self.envelope is None:
            return False
        rings = min(8, max(1, math.ceil(reach / cfg['pin_support_pillar_diameter'])))
        for ring in range(1, rings + 1):
            distance = reach * ring / rings
            join = top - neck - distance
            for direction in range(12):
                _check(self.cancelled)
                angle = math.tau * direction / 12
                root = (xy[0] + distance * math.cos(angle), xy[1] + distance * math.sin(angle))
                if not shapely.intersects_xy(self.envelope, *root):
                    continue
                base = _Member(root, root, self.ground, join, contact=False, foot=True)
                branch = _Member(root, xy, join, top, neck)
                if self.clear(branch) and self.clear(base):
                    self.add_pillar(base)
                    self.members.append(branch)
                    return True
        return False

    def add_pillar(self, shaft):
        self.cells[self.cell(shaft.start)].append(len(self.pillars))
        self.pillars.append(_Pillar(shaft))
        self.members.append(shaft)

    def brace(self):
        cfg = self.settings
        mode = cfg['pin_support_pillar_connection_mode']
        if mode == 'none':
            return
        for index, pillar in enumerate(self.pillars):
            _check(self.cancelled)
            first = pillar.member
            for distance, other in self.neighbours(first.start):
                if other >= index or distance < cfg['pin_support_pillar_diameter']:
                    continue
                second = self.pillars[other].member
                low = max(first.bottom, second.bottom) + cfg['pin_support_base_height']
                high = min(first.top, second.top) - cfg['pin_support_head_width']
                count = math.floor((high - low) / distance)
                if count < 1:
                    continue
                crossed = mode == 'cross' or (mode == 'dynamic' and count >= 3)
                start, end = first.start, second.start
                for step in range(count):
                    bottom = low + step * distance
                    for source, target in ((start, end), (end, start)) if crossed else ((start, end),):
                        member = _Member(source, target, bottom, bottom + distance, contact=False)
                        if self.clear(member):
                            self.members.append(member)
                    start, end = end, start
                break

    def sections(self):
        cfg = self.settings
        shaft = cfg['pin_support_pillar_diameter'] / 2
        tip = cfg['pin_support_head_front_diameter'] / 2
        base = max(shaft, cfg['pin_support_base_diameter'] / 2)
        if self.envelope is None or not self.members:
            return {}
        starts = defaultdict(list)
        ends = defaultdict(list)
        for number, member in enumerate(self.members):
            indices = self.indices(member)
            starts[indices.start].append(number)
            ends[indices.stop].append(number)
        active = {}
        result = {}
        for index, z in enumerate(self.zs):
            _check(self.cancelled)
            for number in ends[index]:
                active.pop(number, None)
            for number in starts[index]:
                active[number] = self.members[number]
            if not active:
                continue
            discs = []
            for number, member in enumerate(active.values()):
                if number % 128 == 0:
                    _check(self.cancelled)
                radius = shaft
                if member.contact or member.foot:
                    radius = _pin_radius(z, member.bottom, member.top + cfg['pin_support_head_penetration'],
                                         shaft, base if member.foot else shaft, cfg['pin_support_base_height'],
                                         tip, member.neck)
                discs.append(Point(member.center(z)).buffer(radius, quad_segs=8))
            added = shapely.union_all(discs).intersection(self.envelope).difference(self.keepout(index))
            if not added.is_empty:
                result[index] = added
        return result


def _plan(layers, settings, threshold, plate_only, cancelled, nozzle=_REFERENCE_NOZZLE):
    routes = _Routes(layers, settings, cancelled)
    contacts = sorted(_contacts(layers, settings, threshold, cancelled, nozzle), key=lambda item: -item[0])
    for index, xy in contacts:
        _check(cancelled)
        if routes.attach(index, xy, plate_only):
            routes.accepted += 1
        else:
            routes.rejected += 1
            height = layers[index].bottom
            if routes.lowest_missed_z is None or height < routes.lowest_missed_z:
                routes.lowest_missed_z = height
    routes.brace()
    return routes


def _read_solid(layer, unit):
    shapes = []
    for island in layer.lslices():
        shell = island.contour.as_array() * unit
        holes = [hole.as_array() * unit for hole in island.holes]
        shape = Polygon(shell, holes)
        shapes.extend(_parts(shape if shape.is_valid else shapely.make_valid(shape), 'Polygon'))
    return shapely.union_all(shapes)


def _host_islands(shape, unit):
    def ring(coords):
        return np.rint(np.asarray(coords)[:-1] / unit).astype(np.int64)

    return [orca.host.ExPolygon(ring(part.exterior.coords), [ring(hole.coords) for hole in part.interiors])
            for part in _parts(shapely.set_precision(shape, unit), 'Polygon')]


def _pin_mesh(layers, sections, unit, cancelled):
    from manifold3d import CrossSection, Error, FillRule, Manifold, OpType

    slabs = []
    for index, shape in sections.items():
        _check(cancelled)
        rings = [np.asarray(ring.coords)[:-1] for polygon in _parts(
            shapely.orient_polygons(shapely.set_precision(shape, unit)), 'Polygon')
                 for ring in (polygon.exterior, *polygon.interiors)]
        if rings:
            layer = layers[index]
            slab = CrossSection(rings, FillRule.Positive).extrude(layer.top - layer.bottom)
            if not slab.is_empty():
                slabs.append(slab.translate((0, 0, layer.bottom)))
    mesh = Manifold.batch_boolean(slabs, OpType.Add)
    _check(cancelled)
    if mesh.status() != Error.NoError or mesh.is_empty():
        raise ValueError('Could not build a solid support mesh from the pin contours')
    result = mesh.to_mesh64()
    return result.vert_properties[:, :3], result.tri_verts


def _model_mesh(obj, model, unit):
    instances = model.instances()
    volumes = [volume for volume in model.volumes() if volume.is_model_part()]
    if len(instances) != 1 or len(volumes) != 1 or len(model.volumes()) != 1:
        raise ValueError('Separate part export requires one model part and one instance')
    volume = volumes[0]
    mesh = volume.mesh()
    vertices = mesh.vertices()
    faces = mesh.triangles()
    volume_matrix = volume.matrix()
    positions = vertices @ volume_matrix[:3, :3].T + volume_matrix[:3, 3]
    unshifted = positions @ instances[0].matrix()[:3, :3].T
    center = (unshifted.min(axis=0) + unshifted.max(axis=0)) / 2
    transform = obj.trafo()
    positions = positions @ transform[:3, :3].T + transform[:3, 3]
    positions[:, :2] -= np.rint(center[:2] / unit) * unit
    if np.linalg.det((transform @ volume_matrix)[:3, :3]) < 0:
        faces = faces[:, ::-1]
    return positions, faces


def _write_parts(destination, model, pins, cancelled):
    model_xml = ET.Element('model', xmlns='http://schemas.microsoft.com/3dmanufacturing/core/2015/02', unit='millimeter')
    resources = ET.SubElement(model_xml, 'resources')
    for object_id, name, (positions, faces) in (('1', 'Original model', model), ('2', 'Resin Supports', pins)):
        mesh = ET.SubElement(ET.SubElement(resources, 'object', id=object_id, name=name, type='model'), 'mesh')
        vertices = ET.SubElement(mesh, 'vertices')
        for index, (x_coord, y_coord, z_coord) in enumerate(positions):
            if index % 4096 == 0:
                _check(cancelled)
            ET.SubElement(vertices, 'vertex', x=str(x_coord), y=str(y_coord), z=str(z_coord))
        triangles = ET.SubElement(mesh, 'triangles')
        for index, (first, second, third) in enumerate(faces):
            if index % 4096 == 0:
                _check(cancelled)
            ET.SubElement(triangles, 'triangle', v1=str(first), v2=str(second), v3=str(third))
    assembly = ET.SubElement(resources, 'object', id='3', name='Model with resin supports', type='model')
    components = ET.SubElement(assembly, 'components')
    for object_id in ('1', '2'):
        ET.SubElement(components, 'component', objectid=object_id)
    ET.SubElement(ET.SubElement(model_xml, 'build'), 'item', objectid='3')
    output = BytesIO()
    with ZipFile(output, 'w', compression=ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml',
                         '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                         '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
                         '</Types>')
        archive.writestr('_rels/.rels',
                         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                         '<Relationship Id="rel0" Target="/3D/3dmodel.model" '
                         'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        archive.writestr('3D/3dmodel.model', ET.tostring(model_xml, encoding='utf-8', xml_declaration=True))
    _check(cancelled)
    try:
        with Path(destination).open('xb') as stream:
            stream.write(output.getbuffer())
    except OSError as error:
        raise ValueError(f'Cannot write the 3MF export: {error}. Use a new filename in an existing writable folder.') from error


def _flag(value):
    return str(value).strip().lower() in ('true', '1')


class ResinPinSupports(orca.slicing.SlicingPipelineCapabilityBase):
    def __init__(self):
        super().__init__()
        self._warnings = []

    def get_name(self):
        return 'Resin Supports'

    def get_default_config(self):
        return _DEFAULTS.copy()

    def has_config_ui(self):
        return True

    def get_config_ui(self):
        return _config_html()

    def on_lifecycle_event(self, event, ctx):
        if event == orca.LifecycleEvent.SliceStarted:
            self._warnings.clear()
        elif event == orca.LifecycleEvent.SlicingJobComplete:
            warnings, self._warnings = self._warnings, []
            if warnings and ctx.code == orca.LifecycleEvtCode.Ok:
                ui = orca.host.ui
                ui.push_notification(ui.NotificationLevel.WarningNotificationLevel, '\n'.join(warnings))

    def execute(self, ctx):
        if ctx.step != orca.slicing.Step.posSlice or ctx.object is None:
            return orca.ExecutionResult.success()
        try:
            return self._slice(ctx, _settings(self.get_config()))
        except _Cancelled:
            return orca.ExecutionResult.skipped('Pin generation cancelled')
        except ValueError as error:
            return orca.ExecutionResult.failure(orca.PluginResult.FatalError, f'Resin Supports: {error}')

    def _slice(self, ctx, settings):
        obj = ctx.object
        if settings['pin_support_density'] == 0:
            return orca.ExecutionResult.skipped('Pin density is zero')
        _check(ctx.cancelled)
        destination = settings['separate_part_3mf_path'] if settings['export_separate_parts'] else ''
        if destination and (len(ctx.print.objects()) != 1 or _flag(ctx.config_value('belt_printer'))):
            raise ValueError('Separate part export requires one object on a non-belt printer')
        if _flag(obj.config_value('enable_support')):
            raise ValueError('Turn off native Enable support to avoid generating two sets of supports.')
        model = obj.model_object()
        if model.is_fdm_support_painted() or any(volume.is_support_modifier() for volume in model.volumes()):
            raise ValueError('This port cannot apply painted support masks or enforcer/blocker volumes. '
                             'Remove them or use native supports for this object.')
        host_layers = obj.layers()
        if len(host_layers) < 2:
            return orca.ExecutionResult.success()
        if abs(host_layers[0].print_z - host_layers[0].height) > 1e-5:
            raise ValueError('This port needs an object layer on the bed; rafts and elevated objects are unsupported.')
        unit = orca.slicing.unscale(1)
        layers = []
        for layer in host_layers:
            _check(ctx.cancelled)
            layers.append(_Slice(layer.print_z - layer.height, layer.print_z, _read_solid(layer, unit)))
        if settings['use_custom_threshold_angle']:
            threshold = settings['custom_threshold_angle']
        else:
            threshold = float(obj.config_value('support_threshold_angle') or 0)
        nozzle = _resolve_nozzle(settings['nozzle_profile'], ctx.config_value('nozzle_diameter'))
        routes = _plan(layers, settings, threshold, _flag(obj.config_value('support_on_build_plate_only')),
                   ctx.cancelled, nozzle)
        warning = ''
        if routes.rejected:
            missing = (f'{routes.rejected} of {routes.accepted + routes.rejected} contacts could not be routed. '
                       f'Lowest missed underside: Z {routes.lowest_missed_z:.2f} mm.')
            if not routes.accepted or settings['require_all_contacts']:
                raise ValueError(f'{missing} No pins applied. Reorient or adjust the support settings.')
            warning = (f'Resin Supports: incomplete coverage. {missing} Remaining pins were generated; '
                       'inspect the unsupported areas in Preview before printing.')
        sections = routes.sections()
        if not sections:
            if routes.accepted:
                raise ValueError('Contacts were routed, but no printable pin contours remain.')
            return orca.ExecutionResult.success('No pin supports required')
        if destination:
            original = _model_mesh(obj, model, unit)
            pins = _pin_mesh(layers, sections, unit, ctx.cancelled)
            _write_parts(destination, original, pins, ctx.cancelled)
            if warning:
                self._warnings.append(warning)
            return orca.ExecutionResult.success(f'Exported two separate parts to {destination}. {warning}'.rstrip())
        region_index = next((index for layer in host_layers for index, region in enumerate(layer.regions())
                             if not region.slices.empty()), None)
        pending = []
        for index, shape in sections.items():
            _check(ctx.cancelled)
            layer = host_layers[index]
            regions = layer.regions()
            if region_index is None or region_index >= len(regions):
                raise ValueError('No consistent print region for the pin material.')
            islands = _host_islands(shape, unit)
            if islands:
                pending.append((layer, regions[region_index], islands))
        _check(ctx.cancelled)
        if not pending:
            raise ValueError('No printable pin contours remain at the slicer coordinate precision.')
        for layer, region, islands in pending:
            region.slices.append(islands, orca.host.SurfaceType.stPerimeter)
            layer.make_slices()
        summary = f'{routes.accepted} contacts, {len(routes.pillars)} pillars, {len(pending)} layers with pins'
        if warning:
            self._warnings.append(warning)
            summary += f'. {warning}'
        return orca.ExecutionResult.success(summary)


@orca.plugin
class ResinPinPackage(orca.base):
    def register_capabilities(self):
        orca.register_capability(ResinPinSupports)