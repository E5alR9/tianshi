#!/usr/bin/env python3
"""Move the driver-side interior to +X (engine +X = driver's left, LHD M2).
Mirrors across x=0 and reverses winding so faces keep outward orientation.
Usage: python3 mirror_driver.py <root>
"""
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
NAMES = {'Steering wheel leather ring', 'Steering wheel spoke', 'Steering wheel airbag',
         'Curved dual-display bezel', 'Curved dual display'}
for lod in ('near', 'far'):
    p = root / lod / 'parts.json'
    parts = json.loads(p.read_text())
    n = 0
    for o in parts:
        if o['name'] in NAMES:
            cx = sum(v[0] for v in o['vertices']) / len(o['vertices'])
            if cx < 0:
                for v in o['vertices']:
                    v[0] = -v[0]
                o['faces'] = [list(reversed(f)) for f in o['faces']]
                if o.get('uv'):
                    pass
                n += 1
    p.write_text(json.dumps(parts, separators=(',', ':')))
    print(lod, 'mirrored', n)
