"""Regression coverage for the native Double-Sided PCB Tool callbacks."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from flatcam_host.dependencies import configure

configure()
from shapely import affinity
from shapely.geometry import Point
from flatcam_upstream.appTools.ToolDblSided import DblSidedTool


class DoubleSidedToolTests(unittest.TestCase):
    def setUp(self):
        self.bounds = Mock(bounds=Mock(return_value=(10., 20., 30., 50.)))
        self.target = Mock(kind='excellon', options={'name': 'holes'})
        self.target.geometry = Point(12, 24)
        self.target.mirror.side_effect = self.mirror_target
        collection = Mock()
        collection.index.side_effect = self.index
        self.app = Mock(collection=collection)
        self.app.app_obj.new_object.side_effect = self.create_alignment
        self.app.f_handlers.export_excellon.return_value = ''
        self.ui = Mock()
        self.ui.box_combo.rootModelIndex.return_value = 'bounds'
        self.ui.object_combo.rootModelIndex.return_value = 'target'
        self.ui.box_combo.currentIndex.return_value = 0
        self.ui.object_combo.currentIndex.return_value = 0
        self.ui.point_entry.get_value.return_value = (16, 30)
        self.ui.axis_location.get_value.return_value = 'box'
        self.ui.drill_dia.get_value.return_value = 2.
        self.ui.alignment_holes.text.return_value = '(12, 24)'
        self.tool = SimpleNamespace(app=self.app, ui=self.ui)

    def index(self, row, column, root):
        obj = self.bounds if root == 'bounds' else self.target
        return Mock(internalPointer=Mock(return_value=SimpleNamespace(obj=obj)))

    def mirror_target(self, axis, point):
        x, y = {'X': (1., -1.), 'Y': (-1., 1.)}[axis]
        self.target.geometry = affinity.scale(self.target.geometry, x, y, origin=tuple(point))

    def create_alignment(self, kind, name, initialize):
        self.assertEqual(kind, 'excellon')
        self.alignment = Mock(options={'name': name})
        initialize(self.alignment, self.app)

    def test_box_reference_uses_its_own_category_for_mirror_and_drill(self):
        for axis, expected in [('X', (12., 46.)), ('Y', (28., 24.))]:
            with self.subTest(axis=axis):
                self.check_geometry(axis, expected)

    def test_point_reference_uses_same_reflection_for_mirror_and_drill(self):
        self.ui.axis_location.get_value.return_value = 'point'
        for axis, expected in [('X', (12., 36.)), ('Y', (20., 24.))]:
            with self.subTest(axis=axis):
                self.check_geometry(axis, expected)

    def check_geometry(self, axis, expected):
        self.target.geometry = Point(12, 24)
        self.ui.mirror_axis.get_value.return_value = axis
        self.ui.align_axis_radio.get_value.return_value = axis
        DblSidedTool.on_mirror(self.tool)
        DblSidedTool.on_create_alignment_holes(self.tool)
        self.assertEqual(self.target.geometry.coords[0], expected)
        drills = self.alignment.tools[1]['drills']
        self.assertEqual([p.coords[0] for p in drills], [(12., 24.), expected])
        self.assertEqual(self.alignment.tools[1]['tooldia'], 2.)


class RegistrationSuggestionTests(unittest.TestCase):
    def test_symmetrical_seed_is_on_clear_scrap_rail(self):
        from flatcam_host.alignment import suggest_alignment_seed

        seed, reference = suggest_alignment_seed((0, 0, 38, 36), (2, 2, 36, 29), 'Y', 2)
        self.assertEqual(seed, (3, 33))
        self.assertEqual(reference[0], 19)
        self.assertEqual(2 * reference[0] - seed[0], 35)

    def test_refuses_obstructed_or_undersized_blank(self):
        from flatcam_host.alignment import suggest_alignment_seed

        board = (2, 2, 36, 29)
        self.assertIsNone(suggest_alignment_seed(board, board, 'Y', 2))
        self.assertIsNone(suggest_alignment_seed((0, 0, 38, 36), board, 'Y', 2,
                                                 keepouts=[(0, 31, 38, 36)]))
