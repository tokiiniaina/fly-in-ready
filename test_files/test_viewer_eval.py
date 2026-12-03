"""Smoke tests for the standalone 2D viewer in eval."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from app import CliApplication
from viewer_adapters_simulation_adapter import SimulationAdapter
from viewer_animation import DroneAnimator, DroneTarget
from viewer_app import ViewerApp
from viewer_catalog import DroneCatalog, MapCatalog, MapEntry
from viewer_paths import BACKGROUND_PATH, MAPS_DIR, REPO_ROOT
from viewer_screens_menu import MenuScreen
from viewer_session import ViewerSession


class EvalViewerTests(unittest.TestCase):
    """Verify the viewer resources and backend are local to eval."""

    def test_animation_indexes_only_visible_and_moving_drones(self) -> None:
        animator = DroneAnimator()
        animator.go({
            1: DroneTarget(0, 0, True),
            2: DroneTarget(0, 1, False),
        }, 0.0)
        self.assertEqual(set(animator.iter_visible_ids()), {1})

        animator.go({
            1: DroneTarget(1, 0, False),
            2: DroneTarget(2, 1, False),
        }, 1.0)
        self.assertTrue(animator.moving)
        self.assertEqual(set(animator.iter_visible_ids()), {1})

        animator.tick(1.0)
        self.assertFalse(animator.moving)
        self.assertEqual(set(animator.iter_visible_ids()), set())
        self.assertAlmostEqual(animator.sample(2).x, 2.0)

        animator.go({2: DroneTarget(3, 1, True)}, 0.0)
        self.assertEqual(set(animator.iter_visible_ids()), {2})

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

    def test_reload_maps_preserves_current_selection(self) -> None:
        maps = MapCatalog().discover()
        self.assertTrue(maps)
        app = ViewerApp()
        app.session = ViewerSession(maps=maps, skins=[])
        app.session.map_index = min(1, len(maps) - 1)
        selected_path = maps[app.session.map_index].path.resolve()

        selected = app.reload_maps()

        if selected is None:
            self.fail("selected map disappeared during reload")
        self.assertEqual(selected.path.resolve(), selected_path)

    def test_menu_reloads_map_after_file_change(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "map.txt"
            path.write_text("old map", encoding="utf-8")
            entry = MapEntry(path, "TEST", None, error="invalid")
            session = ViewerSession(maps=[entry], skins=[])
            stat = path.stat()
            menu = MenuScreen.__new__(MenuScreen)
            menu.host = Mock()
            menu.host.session = session
            menu._map_signature = (str(path), stat.st_mtime_ns, stat.st_size)
            menu._due = None
            menu._message = ""
            path.write_text("updated map", encoding="utf-8")

            with patch.object(menu, "_refresh") as refresh:
                menu._check_map_update()

            menu.host.reload_maps.assert_called_once_with()
            refresh.assert_called_once_with(True)


if __name__ == "__main__":
    unittest.main()
