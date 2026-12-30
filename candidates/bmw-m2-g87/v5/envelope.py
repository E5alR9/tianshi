import numpy as np, math
# wheel cylinders from v4 near geometry
W = {
 'FL': dict(x0=0.671, x1=0.946, yc=-1.3735, zc=0.33755, r=0.33755, front=True),
 'FR': dict(x0=-0.946, x1=-0.671, yc=-1.3735, zc=0.33755, r=0.33755, front=True),
 'RL': dict(x0=0.660, x1=0.945, yc=1.3735, zc=0.3395, r=0.3395, front=False),
 'RR': dict(x0=-0.945, x1=-0.660, yc=1.3735, zc=0.3395, r=0.3395, front=False),
}
AX = 1.3735

def ack(rack, track):
    return math.atan(math.tan(rack) / (1.0 - track * math.tan(rack) / (AX + AX)))

def wheel_samples(w, step=0.012):
    cx = 0.5 * (w['x0'] + w['x1'])
    xs = np.arange(w['x0'], w['x1'] + 1e-9, step)
    ang = np.linspace(0, 2 * math.pi, int(2 * math.pi * w['r'] / step) + 1, endpoint=False)
    ys = w['yc'] + w['r'] * np.cos(ang)
    zs = w['zc'] + w['r'] * np.sin(ang)
    # disk fill
    pts = []
    for rr in np.linspace(0, w['r'], int(w['r'] / step) + 1):
        pts.append(np.stack([np.full_like(ang, 0), w['yc'] + rr * np.cos(ang), w['zc'] + rr * np.sin(ang)], 1))
    disk = np.vstack(pts)
    out = []
    for x in xs:
        d = disk.copy(); d[:, 0] = x
        out.append(d)
    return np.vstack(out), cx

def envelope(name, margin=0.0):
    w = W[name]
    base, cx = wheel_samples(w)
    poses = []
    if w['front']:
        heaves = np.linspace(-0.075, 0.075, 7)
        racks = np.linspace(-0.52, 0.52, 9)
    else:
        heaves = np.linspace(-0.070, 0.070, 7)
        racks = [0.0]
    track = cx  # signed hub x
    for h in heaves:
        for rk in racks:
            p = base.copy()
            if w['front'] and abs(rk) > 1e-9:
                a = ack(rk, track)
                # rotation about vertical axis through hub: coach.vert steer
                dx = p[:, 0] - cx; dy = p[:, 1] - w['yc']
                ca, sa = math.cos(a), math.sin(a)
                p[:, 0] = cx + dx * ca - dy * sa
                p[:, 1] = w['yc'] + dx * sa + dy * ca
            p[:, 2] += h
            poses.append(p)
    return np.vstack(poses)
