import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from personal_agents import main

if __name__ == '__main__':
    sys.argv.insert(1, 'relationships')
    main()
