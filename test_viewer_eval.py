"""Smoke tests for the standalone 2D viewer in eval."""

import unittest

from app import CliApplication
from viewer_adapters_simulation_adapter import SimulationAdapter
from viewer_app import ViewerApp
from viewer_catalog import DroneCatalog, MapCatalog
from viewer_paths import BACKGROUND_PATH, MAPS_DIR, REPO_ROOT


class EvalViewerTests(unittest.TestCase):
    """Verify the viewer resources and backend are local to eval."""

    def test_viewer_resources_are_local(self) -> None:
        self.assertEqual(REPO_ROOT, MAPS_DIR.parent)
        self.assertTrue(BACKGROUND_PATH.is_file())
        self.assertEqual(len(DroneCatalog().discover()), 4)
        self.assertTrue(MapCatalog().discover())

    def test_copied_map_runs_through_viewer_adapter(self) -> None:
        entries = MapCatalog().discover()
        entry = next(item for item in entries if item.valid)
        result = SimulationAdapter().run(str(entry.path))

        self.assertTrue(result.valid, result.check_error)
        self.assertEqual(result.timeline.total_turns, len(result.lines))

    def test_viewer_application_imports(self) -> None:
        self.assertTrue(callable(ViewerApp))
        args = CliApplication._parser().parse_args(["--gui"])
        self.assertTrue(args.gui)
        self.assertIsNone(args.map)


if __name__ == "__main__":
    unittest.main()
