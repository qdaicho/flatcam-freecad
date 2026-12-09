"""Exercise the original CNCjob routing routines against the native solver."""
import math
from types import SimpleNamespace
import unittest

from flatcam_host.dependencies import configure

configure()
from flatcam_upstream.camlib import CNCjob
from ortools.constraint_solver import pywrapcp


class RoutingContractTests(unittest.TestCase):
    def setUp(self):
        # These original routines need only their callback class and abort flag.
        self.job = CNCjob.__new__(CNCjob)
        self.job.app = SimpleNamespace(abort_flag=False)

    def test_integer_cost_preserves_original_unscaled_distance(self):
        for target in [(1.25, 2.5), (.25, .1)]:
            manager = pywrapcp.RoutingIndexManager(2, 1, 0)
            callback = CNCjob.CreateDistanceCallback([(0., 0.), target], manager)
            self.assertAlmostEqual(callback.matrix[0][1], math.hypot(*target))
            cost = callback.Distance(manager.NodeToIndex(0), manager.NodeToIndex(1))
            self.assertIs(type(cost), int)
            self.assertEqual(cost, int(math.hypot(*target)))

    def test_original_basic_and_meta_routes_visit_all_points(self):
        cases = [
            [(0., 0.), (1.25, 2.5)],
            [(0., 0.), (.25, .1)],
            [(1.25 * x, 1.75 * y + .1 * x) for x in range(8) for y in range(8)],
        ]
        for points in cases:
            for method in ("optimized_ortools_basic", "optimized_ortools_meta"):
                with self.subTest(method=method, points=len(points)):
                    kwargs = {"opt_time": 1} if method.endswith("meta") else {}
                    route = getattr(self.job, method)(points, **kwargs)
                    self.assertEqual(sorted(route), list(range(len(points))))
                    self.assertEqual(route[0], 0)
        route = self.job.optimized_ortools_basic(cases[-1], start=31)
        self.assertEqual(sorted(route), list(range(64)))
        self.assertEqual(route[0], 31)


if __name__ == "__main__":
    unittest.main()
