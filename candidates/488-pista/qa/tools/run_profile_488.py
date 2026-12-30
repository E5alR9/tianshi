#!/usr/bin/env python3
"""488 Pista item 5 static arch profile (gap from tyre to arch lip/well by angle).
Usage: /usr/bin/python3 run_profile_488.py <out.json>"""
import sys, json
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import setup_488 as S
d = S.run_profile(['pista_near', 'pista_far'])
Path(sys.argv[1]).write_text(json.dumps(d, indent=1))
