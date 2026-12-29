"""Build first so browser checks exercise the current renderer."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
subprocess.run(['npm', 'run', 'build'], cwd=root / 'frontend', check=True)
sys.exit(subprocess.call([sys.executable, '-m', 'pytest', '-q'], cwd=root))
