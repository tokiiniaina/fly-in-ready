import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from line_reader import LineReader


reader = LineReader()
result = reader.read("map_example.txt")

print(result)