import os
import sys
from pathlib import Path

# Tests never touch the network: the client answers from tests/fixtures/studies.json.
os.environ["TRIALS_MCP_OFFLINE"] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))
