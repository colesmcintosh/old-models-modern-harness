#!/usr/bin/env python3
"""Setup and convenience commands: experiment.py {setup,dry-run,run,leaderboard,test}."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / '.venv' / 'bin' / 'python'

HELP = '''Usage: python3 experiment.py <command> [arguments]

  setup         Create .venv and install Python dependencies
  dry-run       Validate config.toml and tasks without model calls
  run           Run or resume the experiment (paid model calls)
  leaderboard   Generate the leaderboard (--input results.json --output . for published results)
  test          Grade all reference solutions without model calls
'''

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ('help', '-h', '--help'):
        print(HELP)
        return 0
    action, args = sys.argv[1], sys.argv[2:]
    os.chdir(ROOT)
    if sys.version_info < (3, 11):
        print('Python 3.11 or later is required.', file=sys.stderr)
        return 2
    if action == 'setup':
        if not VENV.exists():
            subprocess.run([sys.executable, '-m', 'venv', str(ROOT / '.venv')], check=True)
        return subprocess.call([str(VENV), '-m', 'pip', 'install', '-r', str(ROOT / 'requirements.txt')])
    py = str(VENV) if VENV.exists() else sys.executable
    commands = {
        'dry-run': ['run.py', '--dry-run'],
        'run': ['run.py'],
        'leaderboard': ['leaderboard.py'],
        'test': ['grade.py', '--reference'],
    }
    if action not in commands:
        print('Unknown command: ' + action, file=sys.stderr)
        print(HELP, file=sys.stderr)
        return 2
    return subprocess.call([py, str(ROOT / commands[action][0]), *commands[action][1:], *args])

if __name__ == '__main__':
    sys.exit(main())
