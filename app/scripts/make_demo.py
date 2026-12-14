"""Generate a small demo folder; never overwrite existing sample files."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))
from fixtures import make_fixture

root = Path("data/generated")
for fixture in ("clean", "quiet", "hum50", "clipped", "rate48000", "hum_loud", "clipped_heavy", "silence_edges"):
    folder = root / fixture
    if not (folder / "input.wav").exists():
        make_fixture(fixture, folder)
    print(folder)
