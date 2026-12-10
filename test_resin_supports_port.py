import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box

host = SimpleNamespace(slicing=SimpleNamespace(SlicingPipelineCapabilityBase=object, Step=SimpleNamespace(posSlice='slice'),
                                               unscale=lambda value: value * 1e-6),
                       base=object, plugin=lambda package: package, register_capability=Mock(),
                       PluginResult=SimpleNamespace(RecoverableError='log-only', FatalError='error'),
                       LifecycleEvent=SimpleNamespace(SliceStarted='start', SlicingJobComplete='done'),
                       LifecycleEvtCode=SimpleNamespace(Ok='ok'),
                       ExecutionResult=SimpleNamespace(success=lambda message='': ('ok', message),
                                                       skipped=lambda message: ('skipped', message),
                                                       failure=lambda status, message: (status, message)))
with patch.dict(sys.modules, orca=host):
    import resin_supports_port as port


class ContactTests(unittest.TestCase):
    def test_only_unsupported_material_receives_points(self):
        stem = box(-2, -2, 2, 2)
        cap = box(-5, -4, 5, 4).difference(box(3, -1, 4, 1))
        layers = [port._Slice(0, 0.2, stem), port._Slice(0.2, 0.4, stem),
                  port._Slice(0.4, 0.6, cap)]
        contacts = list(port._contacts(layers, port._DEFAULTS, 30, lambda: False))
        self.assertTrue(contacts)
        for index, xy in contacts:
            self.assertEqual(index, 2)
            self.assertTrue(cap.contains(Point(xy)))
            self.assertFalse(stem.contains(Point(xy)))
        for offset, (_, first) in enumerate(contacts):
            for _, second in contacts[offset + 1:]:
                self.assertGreaterEqual(Point(first).distance(Point(second)), 1.5)

    def test_density_adapts_to_nozzle_and_actual_layer_height(self):
        stem = box(-2, -2, 0, 2)
        cap = box(-2, -2, 12, 8)

        def contacts(nozzle, height):
            layers = [port._Slice(0, 0.2, stem), port._Slice(0.2, 0.2 + height, cap)]
            return [xy for _, xy in port._contacts(layers, port._DEFAULTS, 30, lambda: False, nozzle)]

        baseline = contacts(0.4, 0.2)
        self.assertGreater(len(contacts(0.2, 0.2)), len(baseline))
        self.assertGreater(len(contacts(0.4, 0.06)), len(baseline))
        fine = contacts(0.2, 0.06)
        self.assertGreater(len(fine), len(baseline))
        for offset, first in enumerate(fine):
            for second in fine[offset + 1:]:
                self.assertGreaterEqual(Point(first).distance(Point(second)), 1.5)

    def test_nozzle_diameter_uses_smallest_valid_configured_value(self):
        self.assertEqual(port._nozzle_diameter('0.4,0.2'), 0.2)
        self.assertEqual(port._nozzle_diameter('0,nan'), 0.4)
        self.assertEqual(port._nozzle_diameter(None), 0.4)

    def test_nozzle_profiles_scale_pin_geometry(self):
        self.assertEqual(port._DEFAULTS['nozzle_profile'], '0.4')
        for name, expected in (('0.2', 0.96), ('0.4', 1.3), ('0.6', 1.8), ('0.8', 2.3)):
            with self.subTest(profile=name):
                settings = port._settings(json.dumps({'nozzle_profile': name}))
                self.assertEqual(settings['pin_support_pillar_diameter'], expected)
                self.assertLessEqual(settings['pin_support_head_front_diameter'], expected)
        default = port._settings('{}')
        self.assertEqual(default['pin_support_pillar_diameter'], port._NOZZLE_PROFILES['0.4']['pin_support_pillar_diameter'])
        with self.assertRaisesRegex(ValueError, 'nozzle_profile must be 0.2, 0.4, 0.6 or 0.8'):
            port._settings(json.dumps({'nozzle_profile': '0.5'}))
        with self.assertRaisesRegex(ValueError, 'nozzle_profile must be 0.2, 0.4, 0.6 or 0.8'):
            port._settings(json.dumps({'nozzle_profile': 'auto'}))
        explicit = port._settings(json.dumps({'nozzle_profile': '0.6', 'pin_support_pillar_diameter': 3.0}))
        self.assertEqual(explicit['pin_support_pillar_diameter'], 3.0)

    def test_nozzle_profiles_keep_at_least_two_walls_in_the_trunk(self):
        for name in port._NOZZLE_PROFILES:
            with self.subTest(profile=name):
                minimum = port._min_pillar_diameter(name)
                self.assertGreaterEqual(port._NOZZLE_PROFILES[name]['pin_support_pillar_diameter'], minimum)
                self.assertGreaterEqual(minimum, port._MIN_WALLS * port._NOZZLE_EXTRUSION_WIDTH[name]
                                        + (port._MIN_WALLS - 1) * port._NOZZLE_EXTRUSION_GAP[name] - 1e-9)
        with self.assertRaisesRegex(ValueError, 'Pillar diameter must be at least 0.52 mm for the 0.2 mm nozzle profile'):
            port._settings(json.dumps({'nozzle_profile': '0.2', 'pin_support_pillar_diameter': 0.5}))

    def test_nozzle_profile_selects_density_reference(self):
        stem = box(-2, -2, 0, 2)
        cap = box(-2, -2, 12, 8)
        layers = [port._Slice(0, 0.2, stem), port._Slice(0.2, 0.4, cap)]
        fine = port._resolve_nozzle('0.2', '0.4')
        coarse = port._resolve_nozzle('0.8', '0.4')
        self.assertEqual(fine, 0.2)
        self.assertEqual(coarse, 0.8)
        self.assertEqual(port._resolve_nozzle('0.4', '0.4,0.2'), 0.4)
        self.assertEqual(port._resolve_nozzle('unknown', None), 0.4)
        self.assertGreater(len(list(port._contacts(layers, port._DEFAULTS, 30, lambda: False, fine))),
                           len(list(port._contacts(layers, port._DEFAULTS, 30, lambda: False, coarse))))

    def test_fine_layers_keep_narrow_extension_contacts(self):
        stem = box(-2, -2, 0, 2)
        cap = stem.union(box(0, -2, 4, 2)).union(box(4, -0.15, 10, 0.15))
        layers = [port._Slice(index * 0.06, (index + 1) * 0.06, stem if index < 60 else cap)
                  for index in range(61)]
        contacts = list(port._contacts(layers, port._DEFAULTS, 30, lambda: False))
        self.assertTrue(any(index == 60 and xy[0] > 6 for index, xy in contacts))
        routes = port._plan(layers, port._DEFAULTS, 30, True, lambda: False)
        self.assertTrue(any(member.contact and member.end[0] > 6 for member in routes.members))

    def test_small_island_and_zero_density(self):
        layers = [port._Slice(0, 0.2, box(0, 0, 1, 1)), port._Slice(0.2, 0.4, box(3, 0, 3.2, 0.1))]
        contacts = list(port._contacts(layers, port._DEFAULTS, 30, lambda: False))
        self.assertEqual(contacts, [(1, (3.1, 0.05))])
        config = dict(port._DEFAULTS, pin_support_density=0)
        self.assertEqual(list(port._contacts(layers, config, 30, lambda: False)), [])


class RoutingTests(unittest.TestCase):
    def setUp(self):
        stem = box(-1, -1, 1, 1)
        cap = box(-9, -6, 9, 6)
        self.layers = [port._Slice(index / 5, (index + 1) / 5, stem if index < 55 else cap)
                       for index in range(56)]

    def test_share_tips_and_generate_clear_sections(self):
        routes = port._plan(self.layers, port._DEFAULTS, 30, True, lambda: False)
        self.assertGreater(routes.accepted, len(routes.pillars))
        self.assertTrue(all(pillar.tips <= 8 for pillar in routes.pillars))
        sections = routes.sections()
        self.assertEqual(set(sections), set(range(55)))
        for index, section in sections.items():
            self.assertEqual(section.intersection(self.layers[index].solid).area, 0)
        self.assertGreater(sections[0].area, sections[5].area)

    def test_model_anchor_and_gap(self):
        self.layers[8] = port._Slice(1.6, 1.8, box(-5, -5, 5, 5))
        cfg = dict(port._DEFAULTS, contact_z_gap_mm=0.39, pin_support_max_bridge_length=0)
        routes = port._Routes(self.layers, cfg, lambda: False)
        self.assertFalse(routes.attach(55, (3, 0), True))
        self.assertTrue(routes.attach(55, (3, 0), False))
        member = routes.pillars[0].member
        self.assertFalse(member.foot)
        self.assertEqual(member.bottom, 1.8)
        self.assertEqual(routes.indices(member)[-1], 52)

    def test_offset_foot_routes_around_an_obstruction(self):
        self.layers[8] = port._Slice(1.6, 1.8, box(-5, -5, 5, 5))
        routes = port._Routes(self.layers, port._DEFAULTS, lambda: False)
        self.assertTrue(routes.attach(55, (3, 0), True))
        self.assertTrue(routes.pillars[0].member.foot)
        self.assertNotEqual(routes.pillars[0].member.start, (3, 0))

    def test_bracing_modes(self):
        counts = {}
        for mode in ('none', 'zigzag', 'cross', 'dynamic'):
            cfg = dict(port._DEFAULTS, pin_support_max_tips_per_pillar=1, pin_support_pillar_connection_mode=mode)
            routes = port._Routes(self.layers, cfg, lambda: False)
            self.assertTrue(routes.attach(55, (3, 0), True))
            self.assertTrue(routes.attach(55, (5, 0), True))
            routes.brace()
            counts[mode] = sum(not member.contact for member in routes.members)
        self.assertGreater(counts['zigzag'], 0)
        self.assertEqual(counts['cross'], 2 * counts['zigzag'])
        self.assertEqual(counts['dynamic'], counts['cross'])
        self.assertEqual(counts['none'], 0)


class _Ring:
    def __init__(self, points):
        self.points = points

    def as_array(self):
        return self.points


class _Island:
    def __init__(self, shell, holes):
        if shell.dtype != np.int64 or shell.ndim != 2 or shell.shape[1] != 2:
            raise TypeError('Expected scaled (N,2) int64 contour')
        self.contour = _Ring(shell)
        self.holes = [_Ring(hole) for hole in holes]


host.host = SimpleNamespace(ExPolygon=_Island, SurfaceType=SimpleNamespace(stPerimeter='perimeter'))


class _Layer:
    def __init__(self, number, shape):
        self.height = 0.2
        self.print_z = number * self.height
        self.original = port._host_islands(shape, 1e-6)
        self.added = []
        self.region = SimpleNamespace(slices=SimpleNamespace(append=self.append, empty=lambda: not self.original))
        self.rebuilt = False

    def lslices(self):
        return self.original + self.added

    def regions(self):
        return [self.region]

    def append(self, shapes, surface_type):
        assert surface_type == 'perimeter'
        self.added.extend(shapes)

    def make_slices(self):
        self.rebuilt = True


def _coupon():
    layers = [_Layer(index, box(-6, -1.5, -3, 1.5) if index <= 30 else box(-6, -1.5, 6, 1.5))
              for index in range(1, 36)]
    config = {'enable_support': '0', 'support_threshold_angle': '30', 'support_on_build_plate_only': '1'}
    model = SimpleNamespace(is_fdm_support_painted=lambda: False, volumes=lambda: [])
    obj = SimpleNamespace(layers=lambda: layers, config_value=config.get, model_object=lambda: model)
    ctx = SimpleNamespace(object=obj, step='slice', cancelled=lambda: False, config_value={'nozzle_diameter': '0.4'}.get)
    plugin = port.ResinPinSupports()
    plugin.get_config = lambda: '{}'
    return plugin, ctx, layers, config


def _export_coupon(destination):
    from manifold3d import Manifold

    plugin, ctx, layers, _ = _coupon()
    original = (Manifold.cube((3, 3, 6)).translate((4, -1.5, 0))
                + Manifold.cube((12, 3, 1)).translate((4, -1.5, 6))).to_mesh64()
    mesh = SimpleNamespace(vertices=lambda: original.vert_properties, triangles=lambda: original.tri_verts)
    volume = SimpleNamespace(is_model_part=lambda: True, is_support_modifier=lambda: False,
                             mesh=lambda: mesh, matrix=lambda: np.eye(4))
    model = ctx.object.model_object()
    model.volumes = lambda: [volume]
    model.instances = lambda: [SimpleNamespace(matrix=lambda: np.eye(4))]
    ctx.object.trafo = lambda: np.eye(4)
    ctx.print = SimpleNamespace(objects=lambda: [ctx.object])
    ctx.config_value = lambda key: None
    plugin.get_config = lambda: json.dumps({'export_separate_parts': True, 'separate_part_3mf_path': str(destination)})
    return plugin, ctx, layers


class PipelineTests(unittest.TestCase):
    def test_saved_export_path_does_not_opt_in(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / 'parts.3mf'
            for enabled in ({}, {'export_separate_parts': False}):
                with self.subTest(settings=enabled):
                    plugin, ctx, layers, _ = _coupon()
                    plugin.get_config = lambda: json.dumps(dict(enabled, separate_part_3mf_path=str(destination)))
                    self.assertEqual(plugin.execute(ctx)[0], 'ok')
                    self.assertTrue(any(layer.added for layer in layers))
                    self.assertFalse(destination.exists())

    def test_enabled_export_requires_an_absolute_3mf_path(self):
        for path in ('', 'relative.3mf', str(Path.cwd() / 'parts.stl')):
            with self.subTest(path=path):
                with self.assertRaisesRegex(ValueError, 'absolute path to a new .3mf file'):
                    port._settings(json.dumps({'export_separate_parts': True, 'separate_part_3mf_path': path}))

    def test_export_writes_two_aligned_parts_without_mutating_the_slice(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / 'parts.3mf'
            plugin, ctx, layers = _export_coupon(destination)
            status, message = plugin.execute(ctx)
            self.assertEqual(status, 'ok', message)
            self.assertFalse(any(layer.rebuilt or layer.added for layer in layers))
            expected = destination.read_bytes()
            status, message = plugin.execute(ctx)
            self.assertEqual(status, 'error', message)
            self.assertEqual(destination.read_bytes(), expected)
            with ZipFile(destination) as archive:
                root = ET.fromstring(archive.read('3D/3dmodel.model'))
        objects = root.findall('./{*}resources/{*}object')
        self.assertEqual([obj.get('name') for obj in objects[:2]], ['Original model', 'Resin Supports'])
        self.assertEqual([part.get('objectid') for part in objects[2].findall('./{*}components/{*}component')], ['1', '2'])
        points = [np.array([[float(vertex.get(axis)) for axis in 'xyz'] for vertex in
                            obj.findall('./{*}mesh/{*}vertices/{*}vertex')]) for obj in objects[:2]]
        np.testing.assert_allclose(points[0].min(axis=0), (-6, -1.5, 0))
        np.testing.assert_allclose(points[0].max(axis=0), (6, 1.5, 7))
        self.assertGreater(points[1][:, 0].max(), 0)
        self.assertAlmostEqual(points[1][:, 2].min(), 0)
        self.assertAlmostEqual(points[1][:, 2].max(), 6)

    def test_config_form_matches_slicing_settings(self):
        from html.parser import HTMLParser

        fields = {}

        class Controls(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag in ('input', 'select'):
                    attributes = dict(attrs)
                    name = attributes['name']
                    if name in fields:
                        raise AssertionError(f'Duplicate configuration control: {name}')
                    fields[name] = (tag, attributes)

        plugin = port.ResinPinSupports()
        self.assertTrue(plugin.has_config_ui())
        Controls().feed(plugin.get_config_ui())
        self.assertEqual(set(fields), set(plugin.get_default_config()))
        for key, (_, attrs) in fields.items():
            self.assertIn('default', attrs['title'].casefold(), key)
        for key, (default, minimum, maximum) in port._NUMBERS.items():
            tag, attrs = fields[key]
            self.assertEqual((tag, attrs['type']), ('input', 'number'))
            self.assertEqual(tuple(float(attrs[attr]) for attr in ('value', 'min', 'max')), (default, minimum, maximum))
            self.assertIn(f'Range: {minimum} to {maximum}', attrs['title'])
            self.assertIn(f'Default: {default}', attrs['title'])
        self.assertEqual(fields['pin_support_max_tips_per_pillar'][1]['step'], '1')
        self.assertEqual(fields['pin_support_pillar_connection_mode'][0], 'select')
        self.assertEqual(fields['require_all_contacts'][1]['type'], 'checkbox')
        self.assertEqual(fields['use_custom_threshold_angle'][1]['type'], 'checkbox')
        self.assertEqual(fields['nozzle_profile'][0], 'select')
        self.assertEqual(fields['nozzle_profile'][1]['name'], 'nozzle_profile')

    def test_custom_threshold_angle_override(self):
        self.assertFalse(port._settings('{}')['use_custom_threshold_angle'])
        with self.assertRaisesRegex(ValueError, 'use_custom_threshold_angle must be true or false'):
            port._settings(json.dumps({'use_custom_threshold_angle': 1}))
        with self.assertRaisesRegex(ValueError, 'custom_threshold_angle must be a number'):
            port._settings(json.dumps({'custom_threshold_angle': 90}))

        for orca_angle, settings, expected in (
            ('42', {}, 42),
            ('42', {'custom_threshold_angle': 18}, 42),
            ('unavailable',
                 {'use_custom_threshold_angle': True, 'custom_threshold_angle': 18}, 18)):
            with self.subTest(settings=settings):
                plugin, ctx, _, config = _coupon()
                config['support_threshold_angle'] = orca_angle
                plugin.get_config = lambda settings=settings: json.dumps(settings)
                routes = SimpleNamespace(rejected=0, accepted=0, sections=lambda: [])
                with patch.object(port, '_plan', return_value=routes) as plan:
                    self.assertEqual(plugin.execute(ctx)[0], 'ok')
                self.assertEqual(plan.call_args.args[2], expected)

    def test_partial_coverage_survives_and_warns_only_after_success(self):
        for strict, complete in ((False, 'ok'), (False, 'cancelled'), (True, 'error')):
            with self.subTest(strict=strict, complete=complete):
                plugin, ctx, layers, _ = _coupon()
                layers[1] = _Layer(2, box(-6, -1.5, -3, 1.5).union(box(-12, 4, -11, 5)))
                plugin.get_config = lambda: json.dumps({'contact_z_gap_mm': 0.2, 'require_all_contacts': strict})
                ui = SimpleNamespace(NotificationLevel=SimpleNamespace(WarningNotificationLevel='warning'),
                                     push_notification=Mock())
                with patch.object(host.host, 'ui', ui, create=True):
                    plugin.on_lifecycle_event('start', SimpleNamespace())
                    status, message = plugin.execute(ctx)
                    self.assertEqual(status, 'error' if strict else 'ok')
                    self.assertIn('Lowest missed underside: Z 0.20 mm', message)
                    self.assertEqual(any(layer.added for layer in layers), not strict)
                    ui.push_notification.assert_not_called()
                    plugin.on_lifecycle_event('done', SimpleNamespace(code=complete))
                    if complete == 'ok':
                        ui.push_notification.assert_called_once()
                        self.assertIn('incomplete coverage', ui.push_notification.call_args.args[1])
                    else:
                        ui.push_notification.assert_not_called()
                    calls = ui.push_notification.call_count
                    plugin.on_lifecycle_event('done', SimpleNamespace(code='ok'))
                    self.assertEqual(ui.push_notification.call_count, calls)

    def test_no_reachable_contacts_is_a_visible_error(self):
        plugin, ctx, layers, _ = _coupon()
        layers[:] = layers[:1] + [_Layer(2, box(-12, 4, -11, 5))]
        plugin.get_config = lambda: '{"contact_z_gap_mm": 0.2}'
        status, message = plugin.execute(ctx)
        self.assertEqual(status, 'error')
        self.assertIn('No pins applied', message)
        self.assertFalse(any(layer.added for layer in layers))

    def test_registration_config_and_distinct_layer_writes(self):
        port.ResinPinPackage().register_capabilities()
        host.register_capability.assert_called_with(port.ResinPinSupports)
        plugin, ctx, layers, _ = _coupon()
        self.assertEqual(port._settings(json.dumps(plugin.get_default_config())), port._DEFAULTS)
        self.assertEqual(plugin.execute(ctx)[0], 'ok')
        self.assertTrue(all(layer.rebuilt and layer.added for layer in layers[:30]))
        self.assertFalse(any(layer.rebuilt or layer.added for layer in layers[30:]))
        self.assertTrue(all(len(layer.original) == 1 for layer in layers))

    def test_holes_and_scale_round_trip(self):
        shape = box(-4, -2, 4, 2).difference(box(-1, -1, 1, 1))
        layer = _Layer(1, shape)
        self.assertTrue(shape.equals(port._read_solid(layer, 1e-6)))

    def test_no_writes_on_wrong_step_cancel_conflict_or_invalid_config(self):
        for case in ('other step', 'cancel', 'native', 'config', 'paint', 'zero'):
            with self.subTest(case=case):
                plugin, ctx, layers, config = _coupon()
                if case == 'other step':
                    ctx.step = 'perimeters'
                elif case == 'cancel':
                    ctx.cancelled = Mock(side_effect=[False] * 40 + [True])
                elif case == 'native':
                    config['enable_support'] = '1'
                elif case == 'config':
                    plugin.get_config = lambda: '{"pin_support_density": -1}'
                elif case == 'paint':
                    ctx.object.model_object().is_fdm_support_painted = lambda: True
                else:
                    plugin.get_config = lambda: '{"pin_support_density": 0}'
                expected = {'other step': 'ok', 'cancel': 'skipped', 'zero': 'skipped'}.get(case, 'error')
                self.assertEqual(plugin.execute(ctx)[0], expected)
                self.assertFalse(any(layer.rebuilt or layer.added for layer in layers))


def _slabs_stl(layers, destination):
    triangles = []
    for layer in layers:
        low, high = layer.print_z - layer.height, layer.print_z
        for island in port._parts(port._read_solid(layer, 1e-6), 'Polygon'):
            island = shapely.orient_polygons(island)
            for face in shapely.constrained_delaunay_triangles(island).geoms:
                points = list(shapely.orient_polygons(face).exterior.coords)[:3]
                triangles.append([(*xy, high) for xy in points])
                triangles.append([(*xy, low) for xy in reversed(points)])
            for ring in [island.exterior, *island.interiors]:
                points = list(ring.coords)
                for start, end in zip(points, points[1:]):
                    triangles.append([(*start, low), (*end, low), (*end, high)])
                    triangles.append([(*start, low), (*end, high), (*start, high)])
    with destination.open('wb') as stream:
        stream.write(struct.pack('<80sI', b'Pin support callback coupon', len(triangles)))
        for triangle in triangles:
            stream.write(struct.pack('<12fH', 0, 0, 0, *(coord for vertex in triangle for coord in vertex), 0))


@unittest.skipUnless(os.environ.get('ORCA_SLICER_CLI'), 'Set ORCA_SLICER_CLI to run the stock extrusion test')
class StockSlicerTests(unittest.TestCase):
    def test_separate_export_round_trips_as_two_printable_parts(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = folder / 'parts.3mf'
            plugin, ctx, _ = _export_coupon(source)
            status, message = plugin.execute(ctx)
            self.assertEqual(status, 'ok', message)
            printer = folder / 'printer.json'
            printer.write_text(json.dumps({'type': 'machine', 'name': 'Coupon printer', 'from': 'system',
                                           'use_relative_e_distances': '0'}), encoding='utf-8')
            result = subprocess.run([os.environ['ORCA_SLICER_CLI'], '--datadir', str(folder / 'settings'),
                                     '--load-settings', str(printer), '--slice', '0', '--outputdir', str(folder),
                                     '--export-3mf', 'roundtrip.3mf', str(source)],
                                    cwd=folder, capture_output=True, timeout=120)
            self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode(errors='replace')[-2500:])
            with ZipFile(folder / 'roundtrip.3mf') as archive:
                settings = ET.fromstring(archive.read('Metadata/model_settings.config'))
            objects = settings.findall('object')
            self.assertEqual(len(objects), 1)
            self.assertEqual([part.get('subtype') for part in objects[0].findall('part')],
                             ['normal_part', 'normal_part'])
            gcode, = folder.glob('*.gcode')
            self.assertGreater(gcode.stat().st_size, 0)

    def test_extrusion_reaches_the_last_pin_layer(self):
        plugin, ctx, layers, _ = _coupon()
        self.assertEqual(plugin.execute(ctx)[0], 'ok')
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            model = folder / 'pin_coupon.stl'
            _slabs_stl(layers, model)
            printer = folder / 'coupon_printer.json'
            printer.write_text(json.dumps({'type': 'machine', 'name': 'Coupon printer', 'from': 'system',
                                           'use_relative_e_distances': '0'}), encoding='utf-8')
            run = subprocess.run([os.environ['ORCA_SLICER_CLI'], '--datadir', str(folder / 'settings'),
                                  '--load-settings', str(printer), '--slice', '0', '--outputdir', str(folder), str(model)],
                                 cwd=folder, capture_output=True, timeout=120)
            self.assertEqual(run.returncode, 0, (run.stdout + run.stderr).decode(errors='replace')[-2500:])
            gcode, = folder.glob('*.gcode')
            widths = {}
            height, outer = None, False
            for line in gcode.read_text(encoding='utf-8', errors='replace').splitlines():
                if line.startswith((';Z:', '; Z_HEIGHT:')):
                    height = round(float(line.partition(':')[2]), 3)
                    outer = False
                elif line.startswith((';TYPE:', '; FEATURE:')):
                    outer = line.partition(':')[2].strip() == 'Outer wall'
                elif outer and height is not None and line.startswith('G1 ') and ' E' in line:
                    coords = dict(re.findall(r'([XY])(-?\d+(?:\.\d+)?)', line))
                    if 'X' in coords:
                        widths.setdefault(height, []).append(float(coords['X']))
            for level in (0.2, 3.0, 6.0):
                with self.subTest(z=level):
                    self.assertIn(level, widths, f'Emitted outer-wall levels: {sorted(widths)}')
                    self.assertGreater(max(widths[level]) - min(widths[level]), 6.0,
                                       'The original stem alone is only 3 mm wide')