import sys
from pathlib import Path

SOFTWARE = Path(__file__).resolve().parents[1]
DAQ = SOFTWARE.parent
sys.path.insert(0, str(SOFTWARE / "src"))  # run without installing
