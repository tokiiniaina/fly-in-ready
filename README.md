*This project has been created as part of the 42 curriculum by .*

<p align="center">
  <h1 align="center">F L Y - I N</h1>
  <p align="center">
    <strong>DRONE ROUTING SYSTEM</strong>
    <br>
    <sub>PATHFINDING • SIMULATION</sub>
  </p>
</p>

---

## Description

Fly-in routes a fleet of drones from a start zone to an end zone through a network of connected zones, in as few simulation turns as possible.

The program reads a map file (zones, connections, capacities), builds the graph, schedules every drone turn by turn, prints the movements in the format required by the subject, and independently checks that the result respects every rule.

**Rules handled**

- Zone types: `normal` (1 turn), `priority` (1 turn, preferred), `restricted` (2 turns, the drone must land on the next turn) and `blocked` (never entered).
- Zone capacity (`max_drones`) and connection capacity (`max_link_capacity`).
- Strategic waiting, simultaneous moves and deadlock-free scheduling.
- Strict map validation with the line number and the cause of every error.

**Overview**

```mermaid
flowchart TD
    A["Map file (.txt)"] --> B["MapParser"]
    B --> C["MapData"]
    C --> D["Graph + Simulator"]
    D --> E["Turn lines (D1-zone ...)"]
    E --> F["OutputChecker"]
    E --> G["Viewer (Ursina)"]
```

## Instructions

### Requirements

- Python **3.10 or later** (the project is pinned to 3.11 in `.python-version`).
- [uv](https://docs.astral.sh/uv/) to manage the environment. `make install`
  installs it automatically if it is missing.
- An Internet connection for the first installation.
- A display, only for the graphical viewer.

### Installation

```bash
git clone <repository-url> fly-in
cd fly-in
make install
```

`make install` installs uv if needed, creates the `.venv` virtual environment
and installs the exact dependency versions recorded in `uv.lock`.
There is nothing to activate: every `make` rule uses `.venv` automatically.

### Running

```bash
make run                                       # default map
make run MAP=maps/03_ultimate_challenge.txt    # choose a map
make viewer                                    # graphical viewer
make debug MAP=maps/01_linear_path.txt         # run under pdb
```

The program can also be called directly:

```bash
uv run python fly_in.py <map> [--timeout SECONDS] [--details] [--gui]
```

| Option | Description | Default |
|--------|-------------|---------|
| `<map>` | Path of the map file. Without it, the graphical viewer opens. | none |
| `--timeout SECONDS` | Abort the simulation if it takes longer than this. | `30` |
| `--details` | Show detailed information after every turn. | off |
| `--gui` | Open the 2D graphical viewer (with the map, if given). | off |

The drone movements are written to **standard output**, one line per turn.
The total (`N turns`) and every error message go to **standard error**, and
an error makes the program exit with code `1`.

### Makefile rules

| Rule | Action |
|------|--------|
| `make install` | Create `.venv` and install the locked dependencies |
| `make run` | Run the simulation on `MAP` (default `maps/02_simple_fork.txt`) |
| `make viewer` | Open the graphical viewer |
| `make debug` | Run the simulation under `pdb` |
| `make clean` | Remove `__pycache__`, `.mypy_cache` and `.pytest_cache` |
| `make lint` | Run `flake8 .` and `mypy .` with the mandatory flags |
| `make lint-strict` | Run `flake8 .` and `mypy . --strict` |

### Input limits

To keep the program responsive and avoid number overflows, the parser rejects
(with the line number and the cause):

- more than 1000 drones;
- coordinates, `max_drones` or `max_link_capacity` above 1 000 000 000.

The computation itself is also bounded by `--timeout` (30 seconds by default).

## Algorithm and implementation strategy

### Strategy in one picture

```mermaid
flowchart TD
    A["MapData"] --> B["Graph + numbering of zones and links"]
    B --> C["Reachability check from the end zone"]
    C --> D["For each drone: Dijkstra on (zone, turn)"]
    D --> E["Reserve zones and links, turn by turn"]
    E --> D
    E --> F["Turn lines: D1-zone D2-link ..."]
```

The drones are planned **one after the other**. Each drone takes the earliest
path that the previous drones left free, and then reserves what it uses
(zones and links, turn by turn). A later drone can only use what is still
free, so the final schedule never breaks a capacity rule by construction.

### Algorithms used

| # | Algorithm | Where | Purpose |
|---|-----------|-------|---------|
| 1 | Iterative depth-first traversal (explicit stack) | `Graph.reachable_from` | Find the zones that can reach the end without crossing a blocked zone. Fails early if the start cannot reach the end, and removes dead zones from the search. |
| 2 | Dijkstra on a time-expanded graph | `Simulator._plan` | Find the earliest path of one drone, with waiting, travel costs and capacities. |
| 3 | Time-indexed reservation tables | `_reserve`, `_zone_has_room`, `_link_has_room` | Remember how many drones use each zone and each link at each turn. Constant-time capacity checks. |
| 4 | Path reconstruction by backtracking | `Simulator._trace` | Rebuild the path from the `previous_state` links once the end is reached. |
| 5 | Grouping by turn | `Simulator._to_lines`, `_moves` | Turn the paths into one text line per turn, with in-flight tokens for restricted zones. |
| 6 | Turn-by-turn replay | `checker.Replay`, `OutputChecker` | Independent verification of every move, capacity and delivery. |
| 7 | Single-pass line parser with validation | `MapParser` | Checks each declaration against the map read so far (duplicates, unknown zones, ranges). |
| 8 | Cooperative time limit | `Simulator._check_time` | Aborts cleanly when the computation exceeds `--timeout`. |

### The pathfinding in detail (Dijkstra on zone and turn)

A **state** is a pair `(zone, turn)`: "the drone is in this zone at the end of
this turn". From a state, a drone can:

- **wait** in the same zone (turn + 1), if the zone has room at the next turn;
- **move** to a neighbor. The arrival turn is `turn + cost`, where the cost is
  1 for `normal` and `priority` zones and 2 for `restricted` zones. The move
  is allowed only if the destination has room **at the arrival turn** and the
  link has room **on every turn of the crossing**.

Blocked zones are never entered. A restricted zone is reached in one
two-turn step, so a drone can never wait on the connection.

The priority queue is ordered by `(turn, penalty, zone)`:

1. **turn** first, so the first time the end zone is popped is the earliest
   possible arrival;
2. **penalty** second, to prefer `priority` zones: a move into a `priority`
   zone costs 0, any other move costs 1, and waiting costs 1 (except in the
   start zone, where it is free). Among paths that arrive at the same turn,
   the one with the fewest detours and waits wins;
3. **zone number** last, so that the result is deterministic.

Outdated queue entries are skipped (lazy deletion), and the search stops as
soon as the end zone is popped.

### Deadlocks and conflicts

- Reservations are made turn by turn, so two drones can never be planned into
  the same full zone or link at the same time.
- Drones leaving a zone free its place on the same turn, because a zone is only
  counted at the turns where a drone arrives or waits in it.
- A path always exists: the start zone has no capacity limit, so a drone can
  wait there until the earlier drones have passed. No circular waiting can
  appear, since earlier drones never change.

### Complexity

Let `Z` be the number of zones, `E` the number of connections, `N` the number
of drones and `T` the number of turns of the schedule.

| Part | Time | Memory |
|------|------|--------|
| Reachability check | O(Z + E) | O(Z) |
| One drone (Dijkstra on `Z × T` states) | O((Z + E) · T · log(Z · T)) | O(Z · T), freed after the drone |
| All drones | O(N · (Z + E) · T · log(Z · T)) | O(N · T) for the reservations |
| Output lines | O(total moves) | O(total moves) |
| Checker replay | O(T · N) | O(N) |

On a congested map `T` grows roughly with `N`, so the total time grows roughly
quadratically with the number of drones. Measured on the Impossible Dream map:
about 0.25 s for 200 drones and about 1.5 s for 1000 drones.

### Caching and recalculation

- Each drone is planned **once**: no path is ever recalculated or revised.
- The numbering of zones and links, and the list of exits of every zone with
  its cost, link and penalty, are computed **once** in the constructor. The
  inner loop only handles integers and dictionary lookups.
- The reservation tables are kept between drones. They are the only data that
  grows with the number of drones.
- Memory stays small: the search tables of a drone are dropped as soon as its
  path is reserved.

### Trade-offs

- Planning drone after drone is a **greedy** strategy. It is fast and always
  valid, but it is not proven optimal on every map.
- If a very large map and fleet make the planning too long, `--timeout`
  stops it with a clear error instead of freezing the machine (see
  *Input limits* above).

### Results

| Map | Drones | Target | Turns |
|-----|-------:|-------:|------:|
| `01_linear_path` | 2 | ≤ 6 | **4** |
| `02_simple_fork` | 4 | ≤ 8 | **4** |
| `03_basic_capacity` | 4 | ≤ 6 | **4** |
| `01_dead_end_trap` | 5 | ≤ 12 | **8** |
| `02_circular_loop` | 6 | ≤ 15 | **15** |
| `03_priority_puzzle` | 5 | ≤ 12 | **7** |
| `01_maze_nightmare` | 8 | ≤ 30 | **13** |
| `02_capacity_hell` | 12 | ≤ 35 | **16** |
| `03_ultimate_challenge` | 15 | ≤ 45 | **26** |
| `01_the_impossible_dream` | 25 | record 45 | **43** |

Every map meets its target, and the challenger map beats the reference record.
Each result is validated by the independent `OutputChecker`.

## Visual representation

The project has two ways to follow a simulation.

### Terminal

The movements are printed in the format of the subject, one line per turn.
With `--details`, the program also prints, after every turn, the moves, the
number of delivered drones, the position of each drone, and the use of every
zone and connection (for example `junction: 2/2`).

### Graphical viewer (2D, built with Ursina)

Start it with `make viewer` (or `uv run python fly_in.py --gui [map]`).

**Menu screen**

- Lists every map found in `maps/`, sorted by difficulty (`EASY`, `MEDIUM`,
  `HARD`, `CHALLENGER`, read from the comment at the top of each file).
- Shows a one-line summary for each map (difficulty, number of drones, number
  of zones). A map that cannot be parsed is shown as `INVALID` with the error.
- Shows a live preview of the network and lets you pick a drone sprite
  (`SPHERE`, `SPIDER`, `ROVER`, `CUBE`).

**Simulation screen**

- The network is drawn with roads (connections) and zones. Each zone type has
  its own fill color (start, end, normal, priority, restricted, blocked), and
  the `color=` metadata of the map tints the rim of the zone. `color=rainbow`
  gives an animated rim.
- Drones fly smoothly from zone to zone, with easing, during each turn.
- The left panel shows **DRONES LEFT**, **DELIVERED**, the playback
  **STATUS**, and whether the **OUTPUT** is `VALID` or `INVALID` according to
  the checker. It also has *play*, *pause*, *restart* and *speed* controls
  (from `0.25x` to `8x`), a button to change the map, and a legend that lists
  only the zone types that exist on the current map.
- A timeline bar under the map shows the current turn and the progress.

**Controls**

| Key | Action |
|-----|--------|
| `Space` | Play or pause |
| `Left` / `Right` | Previous or next turn |
| `Up` / `Down` | Faster or slower |
| `R` | Restart |
| Mouse wheel, `+` / `-` | Zoom |
| `W` `A` `S` `D` | Move the view |
| `Esc` | Back to the menu |

### How it helps to understand the simulation

- The viewer never decides where a drone is. It replays the **validated
  output** turn by turn, so what you see is exactly what the checker accepted.
- Stepping turn by turn makes the key behaviors visible: drones waiting at a
  full zone, drones sharing the paths of a fork, and the two-turn crossing of
  restricted zones.
- The counters and the legend give the state of the fleet at a glance, and the
  speed control lets you slow down on hard maps or skim through long ones.
- Colors of the map are kept, so a map designer can recognize their own zones.

## Example

### Input: `maps/02_simple_fork.txt`

```text
# Easy Level 2: Simple fork with two paths
nb_drones: 4

start_hub: start 0 0 [color=green]
hub: junction 1 0 [color=yellow max_drones=2]
hub: path_a 2 1 [color=blue]
hub: path_b 2 -1 [color=blue]
end_hub: goal 3 0 [color=red]

connection: start-junction [max_link_capacity=2]
connection: junction-path_a
connection: junction-path_b
connection: path_a-goal
connection: path_b-goal
```

### Command and output

```bash
make run MAP=maps/02_simple_fork.txt
```

```text
D1-junction D2-junction
D1-path_a D2-path_b D3-junction D4-junction
D1-goal D2-goal D3-path_a D4-path_b
D3-goal D4-goal
4 turns
```

Each line is one turn, and only the drones that move are listed.

- Turn 1: `junction` holds 2 drones (`max_drones=2`), and the link
  `start-junction` carries 2 (`max_link_capacity=2`), so D1 and D2 go first.
- Turn 2: D1 and D2 take the two branches, which frees `junction` for D3 and
  D4.
- Turns 3 and 4: the fleet reaches `goal`. The last line `4 turns` is printed
  on standard error.

### A restricted zone

With `hub: tunnel 1 0 [zone=restricted]` between `start` and `goal` and two
drones, the output is:

```text
D1-start-tunnel
D1-tunnel
D1-goal D2-start-tunnel
D2-tunnel
D2-goal
5 turns
```

`D1-start-tunnel` means that D1 is on the connection to the restricted zone
(turn 1). It lands in `tunnel` on turn 2 and cannot wait on the connection.
The connection (capacity 1) stays busy during both turns of the flight, so
D2 only leaves at turn 3.

### An invalid map

```text
Error: Line 3: invalid zone type 'dangerous'
```

The program prints the line and the cause on standard error and exits with
code `1`.

## Resources

### References

- E. W. Dijkstra, *A note on two problems in connexion with graphs*,
  Numerische Mathematik 1, 1959.
- D. Silver, *Cooperative Pathfinding*, AIIDE 2005 (space-time search with a
  reservation table).
- M. Erdmann and T. Lozano-Pérez, *On multiple moving objects*,
  Algorithmica 2, 1987 (prioritized planning).
- R. Stern et al., *Multi-Agent Pathfinding: Definitions, Variants, and
  Benchmarks*, SoCS 2019.
- Python documentation: `heapq`, `argparse`, `collections`, `dataclasses`,
  `typing` (https://docs.python.org/3/).
- PEP 8 and PEP 257 (https://peps.python.org/).
- flake8 (https://flake8.pycqa.org) and mypy (https://mypy.readthedocs.io).
- uv (https://docs.astral.sh/uv/) and GNU Make
  (https://www.gnu.org/software/make/manual/).
- Ursina engine (https://www.ursinaengine.org).

### Use of AI

An AI assistant (Claude) was used for:

- **Reviewing** the backend against the subject: finding bugs, edge cases and
  missing requirements (audit only, no code was taken without being tested).
- **Designing and checking fixes**: the cooperative time limit
  (`SimulationTimeout`, `--timeout`) and the overflow-safe number parsing
  (`MapParser._positive_int`, `_coordinate`).
- **Tooling**: the `Makefile` (titles, exclusion of virtual environments),
  the `uv` setup (`pyproject.toml`, `uv.lock`), and the structure and text of
  this README.

Every suggestion was read, tested on the project maps and on custom edge
cases,


No graph library is used. The project is fully object-oriented, typed (`mypy`) and `flake8` compliant.