"""Camera in photo heights, light travel along seams and contours."""
import math

import cv2
import numpy as np

from wall import LIVE, ROWS, COLS


def ease(a, b, t):
    u = np.clip((t-a)/(b-a), 0., 1.)
    return u*u*u*(10+u*(6*u-15))


def integral(a, b, t):
    if t < a:
        return 0.
    if t > b:
        return t - (a+b)*.5
    u = (t-a)/(b-a)
    return (b-a)*u**3*(1-.5*u)


def camera(t):
    # Integrate log-height velocity so that the framing eases without a hard stop.
    span = math.log(42.45/.798)
    opening = span/8.35
    rush = (span-opening*4.075-.155*1.25-.070*3.30)/2.15
    climb = (opening*integral(.6, 4.65, t) + (.155-opening)*integral(6.30, 7.10, t)
             + (rush-.155)*integral(7.10, 8.80, t) + (.070-rush)*integral(8.80, 11.40, t)
             - .070*integral(10.50, 16.30, t))
    lift = ease(2.22, 4.78, t)-ease(4.78, 7.67, t)
    x = 30.75-.75*ease(5.55, 12.19, t)
    y = 8.51+4.49*ease(6, 12.12, t)+2.36*ease(6.62, 12.59, t)-.217*lift
    return x, y, .798*math.exp(climb)*(1+.111*lift)


# Endpoints in wall space, departure time, travel time, acceleration.
RAYS = [
    (30,8,30,3,4.12,5.33,.88), (30,8,30,12,4.12,3.44,.66),
    (30,8,40.5,8,4.12,5.12,.71), (30,9,8.66,9,5.54,5.53,1.26),
    (30,6,8.04,6,7.35,4.07,.57), (30,12,30,24.5,7.56,4.26,.20),
    (30,12,9.27,12,7.56,3.67,.445), (30,12,50.73,12,7.56,3.67,.445),
    (30,13,19.5,13,8.45,2.02,.216), (40.5,8,40.5,3,9.25,1.31,.22),
    (40.5,8,40.5,12,9.25,1.31,.22), (40.5,6,51.96,6,9.96,1.76,.146),
    (40.5,7,51.75,7,9.72,1.75,.141), (19.5,12,19.5,21.76,10.45,1.91,.187),
    (30,17,10.28,17,10.29,2.26,.162), (30,16,49.91,16,10.08,2.02,.114),
    (30,20,47.28,20,10.97,1.93,.08), (30,3,30,.26,9.45,2.19,.02)
]


def signal(t):
    return t + .45*ease(6.62, 8.98, t) + .56*ease(9.25, 11.4, t)


def ignition(seed):
    r, c = np.indices((ROWS, COLS))
    x, y = 1.5*c+.75, r+.5
    start = 9.62+1.52*abs(x-30)/30+.97*abs(y-9)/17
    for x0, y0, x1, y1, at, duration, k in RAYS:
        dx, dy = x1-x0, y1-y0
        length = math.hypot(dx, dy)
        p = np.clip(((x-x0)*dx + (y-y0)*dy)/length**2, 0, 1)
        dist = np.hypot(x-x0-dx*p, y-y0-dy*p)
        travel = duration*np.log1p(p*length*k)/math.log1p(length*k)
        arrival = at + travel + dist*(.48 if at < 7 else .25)
        # A lamp only feeds its own neighbours. Distant rows wait for a branch.
        start = np.minimum(start, np.where(dist < 1.42, arrival, np.inf))
    start += np.random.default_rng(seed).uniform(.01, .21, start.shape)
    for col, row, when in LIVE:
        start[row, col] = when if when else -1
    return start


def outline_clock(mask):
    """Split each component and hole at its top and bottom. Never join islands."""
    contours = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)[0]
    events = np.full(mask.shape, -1, np.float32)
    for contour in contours:
        pts = contour[:, 0, :]
        if len(pts) < 4:
            continue
        x, y = pts.T
        centre = .5*(x.min()+float(x.max()))
        start = np.argmin(y + .001*abs(x-centre))
        pts = np.roll(pts, -start, axis=0)
        end = np.argmin(-pts[:, 1] + .001*abs(pts[:, 0]-centre))
        for half in (pts[:end+1], np.vstack([pts[0], pts[end:][::-1]])):
            length = np.r_[0., np.linalg.norm(np.diff(half, axis=0), axis=1).cumsum()]
            events[half[:, 1], half[:, 0]] = length/max(1, length[-1])
    edge = events >= 0
    if not edge.any():
        raise ValueError("图案太细，无法描出轮廓。请加粗图案。")
    _, labels = cv2.distanceTransformWithLabels((~edge).astype("uint8"), cv2.DIST_L2,
                                               5, labelType=cv2.DIST_LABEL_PIXEL)
    table = np.zeros(labels.max()+1, np.float32)
    table[labels[edge]] = events[edge]
    return table[labels], edge.astype("uint8")*255


def draw_rays(size, x, y, scale, t):
    w, h = size
    ink = np.zeros((h, w), np.uint8)
    now = signal(t)
    for x0, y0, x1, y1, at, duration, k in RAYS:
        if now < at:
            continue
        d = math.hypot(x1-x0, y1-y0)*k
        p = math.expm1(min(1, (now-at)/duration)*math.log1p(d))/d
        a = (round(x+x0*scale), round(y+y0*scale))
        b = (round(x+(x0+(x1-x0)*p)*scale), round(y+(y0+(y1-y0)*p)*scale))
        cv2.line(ink, a, b, round(194-90*ease(10.5, 15., t)), max(1, round(h/680)), cv2.LINE_AA)
        if p < 1:
            cv2.circle(ink, b, max(1, round(h/345)), 255, -1, cv2.LINE_AA)
    return ink
