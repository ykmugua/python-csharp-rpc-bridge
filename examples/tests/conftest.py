from pathlib import Path
import sys

GENERATION_DIR = Path(__file__).resolve().parents[1] / "generation"
generation_path = str(GENERATION_DIR)
if generation_path not in sys.path:
    sys.path.insert(0, generation_path)
