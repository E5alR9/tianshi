#!/usr/bin/env python3
"""488 Pista item 3 envelope: max free compression per steer angle (tyre cylinder vs group-0 body).
Usage: /usr/bin/python3 run_envelope_488.py <setup_module> <out.json>"""
import sys, json, importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
setup = importlib.import_module(sys.argv[1])
d = setup.run_envelope(['pista_near', 'pista_far'])
Path(sys.argv[2]).write_text(json.dumps(d, indent=1))
