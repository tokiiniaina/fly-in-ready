"""Smoke tests for the standalone 2D viewer in eval."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from app import CliApplication
from viewer_adapter import SimulationResult
from viewer_app import ViewerApp
from viewer_catalog import (
    DroneCatalog,
    MapCatalog,
    ViewerSession,
)
from viewer_screens import MenuScreen
from viewer_theme import BACKGROUND_PATH, MAPS_DIR, ROOT


class EvalViewerTests(unittest.TestCase):
    """Verify the viewer resources and backend are local to eval."""

    def test_viewer_resources_are_local(self) -> None:
        self.assertEqual(ROOT, MAPS_DIR.parent)
        self.assertTrue(BACKGROUND_PATH.is_file())
        self.assertEqual(len(DroneCatalog().discover()), 4)
        self.assertTrue(MapCatalog().discover())

    def test_copied_map_runs_through_viewer_adapter(self) -> None:
        entries = MapCatalog().discover()
        entry = next(item for item in entries if item.valid)
        result = SimulationResult.run(str(entry.path))

        self.assertTrue(result.valid, result.solution.check_error)
        self.assertEqual(result.total_turns, len(result.solution.lines))

    def test_viewer_application_imports(self) -> None:
        self.assertTrue(callable(ViewerApp))
        args = CliApplication._parser().parse_args(["--gui"])
        self.assertTrue(args.gui)
        self.assertIsNone(args.map)

    def test_reload_maps_preserves_current_selection(self) -> None:
        session = ViewerSession(skins=[], maps=MapCatalog().discover())
        self.assertTrue(session.maps)
        session.map_index = min(1, len(session.maps) - 1)
        selected_path = session.entry.path.resolve()

        session.reload_maps()

        self.assertEqual(session.entry.path.resolve(), selected_path)

    def test_menu_reload_refreshes_map_catalog(self) -> None:
        menu = MenuScreen.__new__(MenuScreen)
        menu.host = Mock()
        menu.host.session = Mock()
        menu._file_signature = Mock(return_value=("map.txt", 1, 1))
        menu._refresh = Mock()
        menu._message = "stale"

        menu._reload(False)

        menu.host.session.reload_maps.assert_called_once_with()
        self.assertEqual(menu._message, "")
        self.assertEqual(menu._signature, ("map.txt", 1, 1))
        menu._refresh.assert_called_once_with(False)

    def test_map_catalog_reload_observes_file_changes(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "map.txt"
            path.write_text(
                "nb_drones: 1\n"
                "start_hub: start 0 0\n"
                "end_hub: end 1 0\n",
                encoding="utf-8",
            )
            session = ViewerSession(
                skins=[], catalog=MapCatalog(Path(directory)))
            session.reload_maps()
            self.assertTrue(session.entry.valid)

            path.write_text("invalid map\n", encoding="utf-8")
            session.reload_maps()

            self.assertFalse(session.entry.valid)


if __name__ == "__main__":
    unittest.main()
