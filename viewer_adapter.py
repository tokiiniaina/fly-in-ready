"""The viewer's link with the backend: solve a map, replay it turn by turn."""

from dataclasses import dataclass

from app import Solution
from checker import TurnState
from models import MapData


@dataclass(frozen=True)
class SimulationResult:
    """What the viewer plays: the solved map and the fleet after each turn."""

    solution: Solution
    states: list[TurnState]

    @property
    def data(self) -> MapData:
        """The map that was solved."""
        return self.solution.data

    @property
    def valid(self) -> bool:
        """Tell whether the independent OutputChecker accepted the run."""
        return self.solution.valid

    @property
    def total_turns(self) -> int:
        """Number of simulation turns."""
        return len(self.states) - 1

    @classmethod
    def run(cls, map_path: str) -> "SimulationResult":
        """Solve a map and replay its lines.

        Raises:
            OSError: If the map file cannot be read.
            ValueError: If the map is invalid or a move is illegal.
        """
        solution = Solution.solve(map_path, keep_states=True)
        if solution.states is None:
            raise RuntimeError("viewer simulation requires replay states")
        return cls(solution, solution.states)
