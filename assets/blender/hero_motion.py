"""Animation for the NightWatch avatar, imported by build_hero.py.

Three sources end up on one rig:
  * motion capture (Carnegie Mellon database, .bvh) for stop, leap, landing
    and backflip, retargeted by world-space rotation;
  * strides built from running mechanics (joint angles over the stride, feet
    pinned to the ground while they carry weight) for walk to sprint, and
    from hand and foot holds for climbing;
  * authored poses for what neither covers: tether swings, dives, perching.

Everything is exported in place. hero.json records how far each cycle travels
so the runtime can match playback to ground speed.
"""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
CAP = os.path.join(HERE, "source", "mocap")
FPS = 30
B, J, ORDER = {}, {}, []
L_UP = L_FO = 0.0


# ------------------------------------------------------------ authored poses
# A pose is a flat dict of numbers so poses can be interpolated.
#   px py pz      pelvis offset: right-hand side(+left), forward, height
#   pp pq pr      pelvis pitch (forward +), yaw (turn left +), roll, degrees
#   sp sy sr      spine+chest pitch / yaw / roll, split across two bones
#   hp hy         head pitch / yaw
#   l? r?         hand target from the shoulder in chest space: out, fwd, up
#   le re         elbow pole: 0 = back/down, 1 = out to the side
#   lc rc         finger curl, 0 open to 1 fist;  lw rw  wrist bend, degrees
#   a? b?         left / right ankle target in root space: out, fwd, up
#   ap bp         foot pitch, toes down +
#   ak bk         knee pole splay outwards
BASE = dict(px=0, py=0, pz=0.965, pp=0, pq=0, pr=0, sp=3, sy=0, sr=0, hp=0, hy=0,
            lx=0.13, ly=0.05, lz=-0.50, le=0.3, rx=0.13, ry=0.05, rz=-0.50, re=0.3, lc=0.32, rc=0.32, lw=0, rw=0,
            ax=0.13, ay=0.02, az=0.095, ap=0, bx=0.13, by=-0.03, bz=0.095, bp=0, ak=0.15, bk=0.15)


def pose(**k):
    p = dict(BASE)
    p.update(k)
    return p


def mirror(p):
    q = dict(p)
    for a, b in (("lx", "rx"), ("ly", "ry"), ("lz", "rz"), ("le", "re"), ("lc", "rc"), ("lw", "rw"), ("ax", "bx"), ("ay", "by"), ("az", "bz"), ("ap", "bp"), ("ak", "bk")):
        q[a], q[b] = p[b], p[a]
    for k in ("px", "pq", "pr", "sy", "sr", "hy"):
        q[k] = -p[k]
    return q


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def frame(d, pole):
    y = unit(d)
    z = pole - y * (pole @ y)
    z = unit(z) if np.linalg.norm(z) > 1e-5 else np.array((0, 0, 1.0))
    return np.column_stack((np.cross(y, z), y, z))


def ik(a, t, l1, l2, pole):
    d = t - a
    ln = np.linalg.norm(d)
    c_ = min(max(ln, abs(l1 - l2) + 0.02), (l1 + l2) * 0.997)
    u = d / max(ln, 1e-6)
    pl = unit(pole - u * (pole @ u))
    c = (l1 * l1 + c_ * c_ - l2 * l2) / (2 * l1 * c_)
    s = math.sqrt(max(0, 1 - c * c))
    return a + u * (l1 * c) + pl * (l1 * s), a + u * c_


def R(p, y, r):
    """Pitch forward (+X rotation tips an up-vector toward -Y), yaw, roll."""
    return np.array(Euler((math.radians(p), math.radians(r), math.radians(y)), "XYZ").to_matrix())


def between(a, b, k=1.0):
    """Shortest rotation from direction a to b, scaled by k."""
    q = Vector(a).rotation_difference(Vector(b))
    return np.array(Quaternion().slerp(q, k).to_matrix())


def about(axis, deg):
    return np.array(Matrix.Rotation(math.radians(deg), 3, Vector(axis)))


def head(n):
    return B[n][0]


def follow(D, par, n):
    """Joint position of n, carried by its parent."""
    r, h = D[par]
    return h + r @ (head(n) - head(par))


def finish(D, curl):
    """Fill in fingers, toes and anything a source did not drive."""
    for n in ORDER:
        if n in D:
            continue
        par = B[n][2]
        r = D[par][0]
        base, sd = n[:-2], n[-2:]
        if base[-1] in "AB" and base[:-1] in ("Thumb", "Index", "Middle", "Ring", "Little"):
            f = base[:-1]
            s = 1 if sd == ".L" else -1
            c = curl[0 if s > 0 else 1]
            m = np.array((s, 1, 1))
            palm = np.cross(J["Middle1"] - J["WRI"], J["Index1"] - J["Little1"])
            palm = unit(palm if palm[0] < 0 else -palm)
            d = unit(B[n][1] - B[n][0])
            if f == "Thumb":
                ax, k = np.cross(d, unit(np.array((-0.4 * s, 0.55, -0.6)))), (28, 34)
            else:
                spread = {"Index": 1, "Middle": 0.2, "Ring": -0.5, "Little": -1}[f]
                ax, k = np.cross(d, palm * m), (78, 96)
                if base[-1] == "A":        # fingers close as they bend
                    r = r @ about(palm * m, s * spread * 9 * min(1, c + 0.45))
            r = r @ about(unit(ax), k[base[-1] == "B"] * c)
        D[n] = (r, follow(D, par, n))
    return D


def torso(p):
    """Pelvis to head of a pose; also the pelvis and chest rotations."""
    D = {"Root": (np.eye(3), np.zeros(3))}
    hr = R(p["pp"], p["pq"], p["pr"])
    D["Hips"] = (hr, np.array((p["px"], -p["py"] + head("Hips")[1], p["pz"] - 0.98 + head("Hips")[2])))
    half = R(p["sp"] / 2, p["sy"] / 2, p["sr"] / 2)
    D["Spine"] = (hr @ half, follow(D, "Hips", "Spine"))
    cr = hr @ half @ half
    D["Chest"] = (cr, follow(D, "Spine", "Chest"))
    nr = cr @ R(p["hp"] * 0.35, p["hy"] * 0.35, 0)
    D["Neck"] = (nr, follow(D, "Chest", "Neck"))
    D["Head"] = (nr @ R(p["hp"] * 0.65, p["hy"] * 0.65, 0), follow(D, "Neck", "Head"))
    return D, hr, cr


def solve(p):
    """Pose dict to {bone: (rotation from rest, joint position)}."""
    D, hr, cr = torso(p)
    for sd, s, k in ((".L", 1, "l"), (".R", -1, "r")):
        t0 = np.array((s * p[k + "x"], -p[k + "y"], p[k + "z"]))
        rest = unit(head("Forearm" + sd) - head("UpperArm" + sd))
        # the collarbone takes a share of every raised or reaching arm
        D["Shoulder" + sd] = (cr @ between(rest, unit(t0), 0.20), follow(D, "Chest", "Shoulder" + sd))
        a = follow(D, "Shoulder" + sd, "UpperArm" + sd)
        e = p[k + "e"]
        pole = cr @ np.array((s * (0.15 + e), 0.9 - 0.7 * e, -0.35))
        j, w = ik(a, a + cr @ t0, L_UP, L_FO, pole)
        rp = np.array((0.0, 1.0, 0.0))
        for n, d, h in (("UpperArm" + sd, j - a, a), ("Forearm" + sd, w - j, j)):
            D[n] = (frame(d, pole) @ frame(B[n][1] - B[n][0], rp).T, h)
        D["Hand" + sd] = (D["Forearm" + sd][0] @ about((0, 1, 0), s * p[k + "w"]), w)
    for sd, s, k in ((".L", 1, "a"), (".R", -1, "b")):
        legs(D, sd, np.array((s * p[k + "x"], -p[k + "y"], p[k + "z"] - 0.095 + J["ANK"][2])), hr @ np.array((s * p[k + "k"], -1.0, 0.12)))
        D["Foot" + sd] = (R(p[k + "p"], p["pq"] * 0.6 + s * 8, 0), D["Foot" + sd][1])
    return finish(D, (p["lc"], p["rc"]))


def legs(D, sd, t, pole, bent=False):
    """`bent` twists the leg by its own knee, for legs that fold past level."""
    a = follow(D, "Hips", "Thigh" + sd)
    n1, n2 = "Thigh" + sd, "Shin" + sd
    l1, l2 = (np.linalg.norm(B[n][1] - B[n][0]) for n in (n1, n2))
    j, w = ik(a, t, l1, l2, pole)
    if bent:
        ln = unit(w - a)
        pole = unit(pole - ln * (pole @ ln))
    rp = np.array((0.0, -1.0, 0.0))
    for n, d, h in ((n1, j - a, a), (n2, w - j, j)):
        D[n] = (frame(d, pole) @ frame(B[n][1] - B[n][0], rp).T, h)
    D["Foot" + sd] = (D[n2][0], w)


def interp(keys, t, loop):
    """Cubic Hermite through keys [(time, pose)]; loops wrap cleanly."""
    ts = [k[0] for k in keys]
    n = len(keys)
    t = min(max(t, ts[0]), ts[-1])
    i = max(0, min(n - 2, next((k for k in range(n - 1) if t <= ts[k + 1]), n - 2)))
    h = ts[i + 1] - ts[i]
    u = (t - ts[i]) / h
    out = {}
    for k in BASE:
        def tan(j):
            if loop and j in (0, n - 1):
                a, b = keys[n - 2], keys[1]
                return (b[1][k] - a[1][k]) / ((b[0] - ts[0]) + (ts[-1] - a[0]))
            if j in (0, n - 1):
                return 0.0
            a, b = keys[j - 1], keys[j + 1]
            if not loop and (keys[j][1][k] - a[1][k]) * (b[1][k] - keys[j][1][k]) <= 0:
                return 0.0
            return (b[1][k] - a[1][k]) / (b[0] - a[0])
        p0, p1, m0, m1 = keys[i][1][k], keys[i + 1][1][k], tan(i) * h, tan(i + 1) * h
        out[k] = (2 * u ** 3 - 3 * u ** 2 + 1) * p0 + (u ** 3 - 2 * u ** 2 + u) * m0 + (-2 * u ** 3 + 3 * u ** 2) * p1 + (u ** 3 - u ** 2) * m1
    return out


SIT = pose(pz=0.115, py=-0.02, pp=6, sp=22, hp=-14, hy=-6, lx=-0.02, ly=0.40, lz=-0.32, le=0.55, rx=0.06, ry=0.36, rz=-0.35, re=0.45, lc=0.45, rc=0.5,
           ax=0.14, ay=0.46, az=-0.36, ap=28, bx=0.12, by=0.38, bz=-0.36, bp=34, ak=0.25, bk=0.2)
CROUCH = pose(pz=0.50, py=-0.10, pp=24, sp=26, hp=-34, lx=0.16, ly=-0.18, lz=-0.40, rx=0.10, ry=0.30, rz=-0.40, ax=0.17, ay=0.10, bx=0.17, by=-0.16, bz=0.13, bp=34, ak=0.5, bk=0.5)
PERCH = pose(pz=0.40, py=-0.09, pp=22, sp=30, hp=-36, hy=8, lx=0.02, ly=0.34, lz=-0.40, le=0.6, rx=0.10, ry=0.12, rz=-0.50, re=0.5, rc=0.12, lc=0.4,
             ax=0.20, ay=0.10, bx=0.20, by=-0.10, bz=0.13, bp=34, ak=0.8, bk=0.8)
SLAM = pose(pz=0.36, py=-0.12, pp=30, sp=30, sy=-14, hp=-46, hy=10, rx=0.06, ry=0.24, rz=-0.52, re=0.4, rc=0.10, lx=0.44, ly=-0.22, lz=0.10, le=0.5, lc=0.25,
            ax=0.18, ay=0.24, bx=0.24, by=-0.30, bz=0.13, bp=40, ak=0.6, bk=0.9)
RISE = pose(pz=1.0, pp=4, sp=-6, hp=-10, lx=0.24, ly=0.10, lz=0.38, le=0.8, rx=0.30, ry=-0.10, rz=-0.32, re=0.6, lc=0.15, rc=0.25,
            ax=0.10, ay=0.18, az=0.56, ap=26, bx=0.12, by=-0.22, bz=0.18, bp=52)
FALL = pose(pz=1.0, pp=16, sp=-8, hp=12, lx=0.46, ly=0.02, lz=0.16, le=0.5, rx=0.46, ry=0.02, rz=0.20, re=0.5, lc=0.12, rc=0.12,
            ax=0.20, ay=0.14, az=0.40, ap=30, bx=0.20, by=-0.24, bz=0.30, bp=50, ak=0.5, bk=0.5)
TUCK = pose(pz=0.96, pp=12, sp=48, hp=26, lx=0.05, ly=0.36, lz=-0.30, le=0.7, rx=0.05, ry=0.36, rz=-0.30, re=0.7, lc=0.7, rc=0.7,
            ax=0.10, ay=0.24, az=0.62, ap=40, bx=0.10, by=0.24, bz=0.62, bp=40, ak=0.2, bk=0.2)
DIVE = pose(pz=0.98, pp=128, sp=-10, hp=-34, lx=0.20, ly=-0.26, lz=-0.40, le=0.4, rx=0.20, ry=-0.26, rz=-0.40, re=0.4, lc=0.08, rc=0.08)


def body_feet(p, l, r):
    """Place feet relative to a rotated pelvis (dive, swing, flips)."""
    q = dict(p)
    rot = R(p["pp"], p["pq"], p["pr"])
    for k, s, v in (("a", 1, l), ("b", -1, r)):
        w = rot @ np.array((s * v[0], -v[1], v[2])) + np.array((p["px"], -p["py"], p["pz"]))
        q[k + "x"], q[k + "y"], q[k + "z"] = s * w[0], -w[1], w[2]
        q[k + "p"] = p["pp"] + v[3]
    return q


DIVE1 = body_feet(DIVE, (0.09, -0.05, -0.85, 58), (0.10, -0.20, -0.80, 62))
DIVE2 = body_feet({**DIVE, "sy": 5, "pr": 3}, (0.10, -0.10, -0.84, 60), (0.09, -0.14, -0.82, 60))
OPEN = body_feet({**DIVE, "pp": 104, "pz": 1.05}, (0.09, -0.05, -0.85, 58), (0.10, -0.20, -0.80, 62))
# Swings: the right hand holds the tether; mirrored copies hold with the left.
SW = dict(rx=-0.05, ry=0.04, rz=0.548, re=0.5, rc=0.95, rw=0, lx=0.20, ly=-0.10, lz=-0.42, le=0.5, lc=0.2)
SW_BACK = body_feet(pose(**{**SW, "ry": 0.20, "rz": 0.50, "pp": 30, "sp": -14, "hp": -4, "sr": -8, "ly": -0.20}), (0.08, -0.34, -0.66, 58), (0.12, -0.46, -0.50, 70))
SW_MID = body_feet(pose(**{**SW, "pp": 6, "sp": -2, "hp": -4, "sr": -9, "ly": 0.12, "lz": -0.40}), (0.08, 0.16, -0.60, 30), (0.11, -0.16, -0.68, 50))
SW_FRONT = body_feet(pose(**{**SW, "ry": -0.06, "pp": -34, "sp": 14, "hp": 12, "sr": -6, "lx": 0.34, "ly": 0.16, "lz": -0.26}), (0.09, 0.42, -0.62, 38), (0.12, 0.28, -0.50, 46))


def sway(p, d, **k):
    q = {**p, **{a: p[a] + b for a, b in k.items()}}
    return [(0, p), (d / 2, q), (d, p)]


IDLE = pose(pz=0.964, pp=1, sp=3, hp=-2, pq=-8, sy=6, hy=4, lx=0.145, ly=0.02, lz=-0.505, rx=0.14, ry=0.07, rz=-0.495, ax=0.16, ay=0.10, bx=0.15, by=-0.10, ak=0.25, bk=0.3)


def idle(u):
    """Eight seconds: three breaths, one weight shift, a glance round."""
    def s(k, o=0.0):
        return math.sin(2 * math.pi * (k * u + o))
    br, w = s(3), s(1)
    look = max(0, s(1, -0.12)) ** 2 - 0.7 * max(0, s(1, 0.42)) ** 3
    return pose(**{**IDLE, "px": 0.026 * w, "pz": 0.962 - 0.006 * abs(w) + 0.003 * br, "pr": -1.9 * w, "sr": 1.7 * w, "pp": 1 + 0.5 * s(2, 0.1),
                   "sp": 2.2 - 1.9 * br, "sy": 6 + 2.0 * s(1, 0.2), "hp": -3 + 1.2 * br + 1.5 * s(2, 0.3), "hy": 4 + 17 * look, "pq": -8 + 1.5 * w,
                   "lx": 0.150 + 0.006 * br + 0.012 * w, "ly": 0.02 + 0.018 * s(1, 0.3), "lz": -0.503 + 0.010 * br, "lc": 0.50 + 0.07 * s(2, 0.15),
                   "rx": 0.155 + 0.006 * br - 0.010 * w, "ry": 0.07 + 0.016 * s(1, 0.55), "rz": -0.494 + 0.010 * br, "rc": 0.52 + 0.08 * s(1, 0.7)})


REACH = {**IDLE, "sy": 16, "hp": 2, "hy": -6, "rx": -0.05, "ry": 0.49, "rz": -0.02, "re": 0.35, "rc": 0.12, "pp": 4, "px": -0.01}


# ------------------------------------------------------------ motion capture
def bvh(name):
    names, par, off, chan, stack, last = [], [], [], [], [], None
    lines = open(os.path.join(CAP, name + ".bvh")).read().split("\n")
    i = 0
    while not lines[i].startswith("MOTION"):
        t = lines[i].split()
        i += 1
        if not t:
            continue
        if t[0] in ("ROOT", "JOINT"):
            names.append(t[1])
            par.append(stack[-1] if stack else -1)
            off.append(None)
            chan.append([])
            last = len(names) - 1
        elif t[0] == "End":
            last = -2
        elif t[0] == "{":
            stack.append(last)
        elif t[0] == "}":
            stack.pop()
        elif t[0] == "OFFSET" and stack[-1] >= 0:
            off[stack[-1]] = [float(v) for v in t[1:4]]
        elif t[0] == "CHANNELS":
            chan[stack[-1]] = t[2:]
    dt = float(lines[i + 2].split()[2])
    d = np.array([[float(v) for v in s.split()] for s in lines[i + 3:] if s.strip()])[1:]     # row 0 is the T-pose
    off = np.array(off)

    def rot(ax, a):
        c, s, o, z = np.cos(a), np.sin(a), np.ones_like(a), np.zeros_like(a)
        m = {"X": (o, z, z, z, c, -s, z, s, c), "Y": (c, z, s, z, o, z, -s, z, c), "Z": (c, -s, z, s, c, z, z, z, o)}[ax]
        return np.stack(m, -1).reshape(a.shape + (3, 3))
    G, P, k = [], [], 0
    for j in range(len(names)):
        r = np.broadcast_to(np.eye(3), (len(d), 3, 3))
        t = np.broadcast_to(off[j], (len(d), 3)).copy()
        for c in chan[j]:
            if c.endswith("position"):
                t[:, "XYZ".index(c[0])] = d[:, k]
            else:
                r = r @ rot(c[0], np.radians(d[:, k]))
            k += 1
        p = par[j]
        G.append(r if p < 0 else G[p] @ r)
        P.append(t if p < 0 else P[p] + np.einsum("nij,nj->ni", G[p], t))
    C = np.array(((1, 0, 0), (0, 0, -1), (0, 1, 0)), float)      # Y up, +Z forward to Z up, -Y forward
    G = C @ np.stack(G, 1) @ C.T
    P = np.stack(P, 1) @ C.T
    ix = {n: a for a, n in enumerate(names)}
    leg = np.linalg.norm(off[ix["LeftLeg"]]) + np.linalg.norm(off[ix["LeftFoot"]])
    mine = np.linalg.norm(J["HIP"] - J["KNE"]) + np.linalg.norm(J["KNE"] - J["ANK"])
    return dict(ix=ix, G=G, P=P * (mine / leg), off=off @ C.T, dt=dt, n=len(d))


LIMBS = [("Shoulder", "Shoulder", "Arm"), ("UpperArm", "Arm", "ForeArm"), ("Forearm", "ForeArm", "Hand"), ("Hand", "Hand", "FingerBase"),
         ("Thigh", "UpLeg", "Leg"), ("Shin", "Leg", "Foot"), ("Foot", "Foot", "ToeBase")]


def retarget(m, times, heading, stride=1.0, lean=0.0, arms=1.0):
    """World rotations and pelvis track on our skeleton at the given times."""
    ix, out = m["ix"], []
    Z = about((0, 0, 1), -math.degrees(heading))
    for t in times:
        f = min(max(t / m["dt"], 0), m["n"] - 1.001)
        i, u = int(f), f - int(f)
        G = m["G"][i] * (1 - u) + m["G"][i + 1] * u
        U, _, Vt = np.linalg.svd(G)
        G = Z @ (U @ Vt)
        P = (m["P"][i] * (1 - u) + m["P"][i + 1] * u) @ Z.T
        D = {"Root": (np.eye(3), np.zeros(3))}
        L = about((1, 0, 0), lean)
        hr = L @ G[ix["Hips"]]
        mid = (P[ix["LeftUpLeg"]] + P[ix["RightUpLeg"]]) / 2
        rest_mid = J["HIP"] * np.array((0, 1, 1))
        D["Hips"] = (hr, mid - hr @ (rest_mid - head("Hips")))
        for n, s in (("Spine", "Spine"), ("Chest", "Spine1"), ("Neck", "Neck1"), ("Head", "Head")):
            D[n] = ((L if n in ("Spine", "Chest") else np.eye(3)) @ G[ix[s]], follow(D, B[n][2], n))
        for sd, S_ in ((".L", "Left"), (".R", "Right")):
            for n, a, b in LIMBS:
                src = unit(m["off"][ix[S_ + b]])
                A = between(unit(B[n + sd][1] - B[n + sd][0]), src)
                r = G[ix[S_ + a]] @ A
                if n in ("UpperArm", "Forearm", "Hand", "Shoulder"):
                    r = L @ r
                    if arms != 1 and n in ("UpperArm", "Forearm"):
                        rest = D["Chest"][0]
                        q = Matrix(rest.T @ r).to_quaternion()
                        ax, an = q.to_axis_angle()
                        an = (an + math.pi) % (2 * math.pi) - math.pi
                        r = rest @ np.array(Matrix.Rotation(an * arms, 3, ax))
                D[n + sd] = (r, follow(D, B[n + sd][2], n + sd))
            if stride != 1:
                ank, knee = D["Foot" + sd][1].copy(), D["Shin" + sd][1]
                hip = D["Thigh" + sd][1]
                ft = D["Foot" + sd][0]
                pole = knee - (hip + ank) / 2
                ank[1] = hip[1] + (ank[1] - hip[1]) * stride
                legs(D, sd, ank, unit(pole) if np.linalg.norm(pole) > 0.02 else np.array((0, -1.0, 0)))
                D["Foot" + sd] = (ft, D["Foot" + sd][1])
        out.append(D)
    return out


def shift(frames, fn):
    return [{n: (r, h + fn(i)) if n != "Root" else (r, h) for n, (r, h) in D.items()} for i, D in enumerate(frames)]


def ground(frames, pct=4):
    """Drop the clip so its lowest foot contact rests on the floor."""
    low = []
    for D in frames:
        for sd in (".L", ".R"):
            toe = follow(D, "Foot" + sd, "Toe" + sd)
            low.append(min(D["Foot" + sd][1][2] - J["ANK"][2], toe[2] - J["TOE"][2]))
    dz = -np.percentile(low, pct)
    return shift(frames, lambda i: np.array((0, 0, dz)))


def heading_of(m, i0, i1):
    d = m["P"][i1, m["ix"]["Hips"]] - m["P"][i0, m["ix"]["Hips"]]
    return math.atan2(d[0], -d[1])


def close(fr):
    """Spread the first-to-last difference over the cycle so it loops."""
    n = len(fr) - 1
    out = []
    dq = {b: Matrix(fr[0][b][0] @ fr[n][b][0].T).to_quaternion() for b in fr[0]}
    dh = fr[0]["Hips"][1] - fr[n]["Hips"][1]
    for i, D in enumerate(fr):
        u = i / n
        E = {}
        for b in ORDER:
            if b not in D:
                continue
            r = np.array(Quaternion().slerp(dq[b], u).to_matrix()) @ D[b][0]
            E[b] = (r, D[b][1] if b == "Root" else D["Hips"][1] + dh * u if b == "Hips" else follow(E, B[b][2], b))
        out.append(E)
    return out


def cycle(name, stride=1.0, lean=0.0, arms=1.0, lo=0.4, hi=1.5, curl=0.5):
    """One seamless stride, left foot forward to left foot forward."""
    m = bvh(name)
    ix = m["ix"]
    a = heading_of(m, 5, m["n"] - 5)
    fwd = np.array((math.sin(a), -math.cos(a), 0))
    n, best = m["n"], None
    for foot, flip in (("LeftFoot", False), ("RightFoot", True)):
        sig = (m["P"][:, ix[foot]] - m["P"][:, ix["Hips"]]) @ fwd
        pk = [i for i in range(4, n - 4) if sig[i] == sig[max(0, i - 24):i + 25].max()]
        for i in pk:
            for j in pk:
                if lo < (j - i) * m["dt"] < hi:
                    err = np.linalg.norm(m["G"][i] - m["G"][j], axis=(1, 2)).mean()
                    if best is None or err < best[0]:
                        best = (err, i, j, flip)
    if best is None:                      # short takes hold just over one stride: match any frame pair
        for i in range(4, n - 4):
            for j in range(i + int(lo / m["dt"]), min(n - 4, i + int(hi / m["dt"]))):
                err = np.linalg.norm(m["G"][i] - m["G"][j], axis=(1, 2)).mean()
                if best is None or err < best[0]:
                    best = (err, i, j, None)
    err, i, j, flip = best
    a = heading_of(m, i, j)
    dur = (j - i) * m["dt"]
    nf = round(dur * FPS)
    fr = retarget(m, [(i + (j - i) * k / nf) * m["dt"] for k in range(nf + 1)], a, stride, lean, arms)
    travel = fr[-1]["Hips"][1] - fr[0]["Hips"][1]
    x0 = np.mean([D["Hips"][1][:2] for D in fr], axis=0) - travel[:2] / 2
    fr = shift(fr, lambda k: np.array((0, head("Hips")[1], 0)) - np.array((*(x0 + travel[:2] * k / nf), 0)))
    fr = close(fr)
    # start every cycle with the left foot furthest forward so clips stay in step
    k0 = int(np.argmin([D["Foot.L"][1][1] - D["Hips"][1][1] for D in fr[:-1]]))
    fr = fr[k0:-1] + fr[:k0 + 1]
    fr = ground(fr)
    return [finish(D, (curl, curl)) for D in fr], dict(speed=round(float(np.linalg.norm(travel[:2]) / dur * stride), 3), err=round(float(err), 3), src=name)


def take(name, t0, t1, curl=0.3, dur=None):
    """A one-shot section of a capture with its travel removed."""
    m = bvh(name)
    i0, i1 = int(t0 / m["dt"]), min(m["n"] - 2, int(t1 / m["dt"]))
    a = heading_of(m, i0, i1)
    nf = round((dur or (t1 - t0)) * FPS)
    fr = retarget(m, [t0 + (t1 - t0) * k / nf for k in range(nf + 1)], a)
    path = np.array([D["Hips"][1][:2] for D in fr])
    fr = shift(fr, lambda k: np.array((-path[k][0], -path[k][1] + head("Hips")[1], 0)))
    return [finish(D, (curl, curl)) for D in ground(fr)]


def blend(A, C, u):
    """Pose between two solved frames, joint positions rebuilt from the root."""
    E = {"Root": A["Root"]}
    for b in ORDER[1:]:
        qa, qc = Matrix(A[b][0]).to_quaternion(), Matrix(C[b][0]).to_quaternion()
        if qa.dot(qc) < 0:
            qc.negate()
        r = np.array(qa.slerp(qc, u).to_matrix())
        E[b] = (r, A[b][1] * (1 - u) + C[b][1] * u if b == "Hips" else follow(E, B[b][2], b))
    return E


def backflip():
    """Captured standing back tuck, retimed, opening into the dive."""
    m = bvh("88_01")
    ix = m["ix"]
    up = m["G"][:, ix["Hips"]][:, :, 2]
    fwd = unit(m["G"][5, ix["Hips"]] @ np.array((0, -1.0, 0)) * np.array((1, 1, 0)))
    pitch = np.degrees(np.unwrap(np.arctan2(up @ fwd, up[:, 2])))
    feet = np.minimum(m["P"][:, ix["LeftFoot"], 2], m["P"][:, ix["RightFoot"], 2])
    air = int(np.argmax(feet > np.percentile(feet, 5) + 0.10))
    turned = int(np.argmax(pitch < -235)) or m["n"] - 2
    a = math.atan2(fwd[0], -fwd[1])
    T, lift, turn, end = m["dt"], 0.30, 0.98, 1.25
    crouch = max(0, air - int(0.42 / T))
    nf = round(end * FPS)
    times = []
    for k in range(nf + 1):
        t = k / FPS
        times.append((crouch + (air - crouch) * t / lift if t < lift else air + (turned - air) * min(1, (t - lift) / (turn - lift))) * T)
    fr = ground(retarget(m, times, a), 2)
    path = np.array([D["Hips"][1] for D in fr])
    fr = shift(fr, lambda k: np.array((-path[k][0], -path[k][1] + head("Hips")[1], min(0, 1.08 - path[k][2]))))
    fr = [finish(D, (0.45, 0.45)) for D in fr]
    last = solve(OPEN)
    out = []
    for k, D in enumerate(fr):
        u = min(1, max(0, (k / FPS - 0.80) / (end - 0.80)))
        out.append(blend(D, last, u * u * (3 - 2 * u)))
    return out, dict(air=round(air * T, 2), turned=round(float(pitch.min())), src="88_01")


# ------------------------------------------------------------ built strides
WALL = 0.42             # the player's radius: how far ahead a wall stands


def curve(x, y, m0=None, m1=None):
    """Smooth curve through (x, y); end slopes when given, else periodic over 1."""
    x, y = list(x), list(y)
    if m0 is None:
        x, y = [v - 1 for v in x] + x + [v + 1 for v in x], y * 3
        m0 = m1 = 0
    x, y = np.array(x, float), np.array(y, float)
    n, h = len(x), np.diff(x)
    A, r = np.eye(n), np.zeros(n)
    r[0], r[-1] = m0, m1
    for i in range(1, n - 1):
        A[i, i - 1:i + 2] = 1 / h[i - 1], 2 / h[i - 1] + 2 / h[i], 1 / h[i]
        r[i] = 3 * ((y[i] - y[i - 1]) / h[i - 1] ** 2 + (y[i + 1] - y[i]) / h[i] ** 2)
    m = np.linalg.solve(A, r)

    def at(t):
        i = int(np.clip(np.searchsorted(x, t) - 1, 0, n - 2))
        u = (t - x[i]) / h[i]
        return float((2 * u ** 3 - 3 * u ** 2 + 1) * y[i] + (u ** 3 - 2 * u ** 2 + u) * h[i] * m[i]
                     + (-2 * u ** 3 + 3 * u ** 2) * y[i + 1] + (u ** 3 - u ** 2) * h[i] * m[i + 1])
    return at


def rolled(deg, f, z):
    """A point ahead of and above a pivot, tipped toes-down."""
    a = math.radians(deg)
    return f * math.cos(a) + z * math.sin(a), z * math.cos(a) - f * math.sin(a)


def planted(ball, pitch):
    """Ankle (forward, up) of a foot whose ball rests at `ball`, rolling over heel or ball."""
    reach = J["ANK"][1] - J["TOE"][1]
    if pitch >= 0:
        f, z = rolled(pitch, -reach, J["ANK"][2] - J["TOE"][2])
        return ball + f, J["TOE"][2] + z
    f, z = rolled(pitch, 0.055, J["ANK"][2])
    return ball - reach - 0.055 + f, z


def arm(D, cr, sd, swing, elbow, out, across):
    """One arm by joint angle: forward swing, elbow bend, held away from the ribs."""
    s = 1 if sd == ".L" else -1

    def way(deg, side):
        a, b = math.radians(deg), math.radians(side)
        return cr @ np.array((s * math.sin(b), -math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b)))
    up, fo = way(swing, out), way(swing + elbow, -across)
    rest = unit(head("Forearm" + sd) - head("UpperArm" + sd))
    D["Shoulder" + sd] = (cr @ between(rest, unit(cr.T @ up), 0.14), follow(D, "Chest", "Shoulder" + sd))
    a = follow(D, "Shoulder" + sd, "UpperArm" + sd)
    limb(D, sd, a, a + up * L_UP, a + up * L_UP + fo * L_FO)


def limb(D, sd, a, j, w):
    """Lay the arm bones along shoulder, elbow and wrist."""
    ln = unit(w - a)
    pole, rp = unit((j - a) - ln * ((j - a) @ ln)), np.array((0.0, 1.0, 0.0))
    for n, d, h in (("UpperArm" + sd, j - a, a), ("Forearm" + sd, w - j, j)):
        D[n] = (frame(d, pole) @ frame(B[n][1] - B[n][0], rp).T, h)
    D["Hand" + sd] = (D["Forearm" + sd][0], w)


def begin(frames):
    """Start with the left foot furthest forward, like every other gait."""
    k = int(np.argmin([D["Foot.L"][1][1] - D["Hips"][1][1] for D in frames]))
    return frames[k:] + frames[:k + 1]


# Phase 0 is the moment a foot lands. `land` is how far ahead of the body that
# is and `hold` how much of the stride it stays down; the thigh (from vertical,
# forward +), knee and ankle follow the listed angles through the air.
WALK = dict(stride=1.28, land=0.385, hold=0.60, hip=0.965, bob=0.013, foot=((0, -18), (0.13, 0), (0.50, 3), (0.76, 17), (1, 48)), lean=(2, 3), twist=(5, 7), wide=0.108,
            air=((0.67, -4, 54, 8), (0.76, 17, 60, -1), (0.85, 30, 38, -5), (0.93, 29, 13, -4)),
            arm=(0, 23, 24, 8, 15, 3), curl=0.55, high=0.30)
JOG = dict(stride=2.9, land=0.36, hold=0.255, hip=0.945, bob=0.026, foot=((0, -9), (0.22, 0), (0.55, 5), (1, 50)), lean=(5, 4), twist=(6, 9), wide=0.100,
           air=((0.36, -20, 42, 8), (0.48, 0, 80, 4), (0.58, 21, 92, 0), (0.68, 37, 76, -4), (0.78, 43, 48, -5), (0.89, 35, 21, -3)),
           arm=(-6, 36, 90, 8, 19, 6), curl=0.95)
RUNNING = dict(stride=4.5, land=0.36, hold=0.165, hip=0.930, bob=0.024, foot=((0, 3), (0.25, 0), (0.55, 6), (1, 56)), lean=(9, 6), twist=(7, 12), wide=0.092,
               air=((0.26, -25, 46, 12), (0.39, -4, 94, 6), (0.51, 26, 114, 0), (0.62, 51, 102, -5), (0.72, 62, 76, -8), (0.82, 55, 43, -6), (0.91, 40, 23, -1)),
               arm=(-6, 50, 92, 10, 19, 7), curl=1.05)
SPRINTING = dict(stride=5.5, land=0.34, hold=0.132, hip=0.925, bob=0.021, foot=((0, 10), (0.3, 3), (0.55, 9), (1, 58)), lean=(12, 7), twist=(8, 15), wide=0.084,
                 air=((0.22, -27, 50, 14), (0.35, -6, 104, 6), (0.47, 28, 126, 0), (0.59, 60, 114, -6), (0.69, 73, 88, -9), (0.80, 66, 50, -7), (0.90, 46, 24, 0)),
                 arm=(-4, 60, 90, 14, 20, 8), curl=1.10)
# Straight up a wall, which is the ground here: trunk nearly upright beside it,
# knees driving high, each foot striking below the hip and pushing down the face.
SCALING = dict(stride=4.3, land=-0.11, hold=0.108, hip=0.680, bob=0.016, foot=((0, 26), (0.3, 24), (0.55, 28), (1, 46)), lean=(76, 13), twist=(8, 14), wide=0.125,
               air=((0.22, -64, 56, 6), (0.34, -58, 112, -4), (0.46, -32, 140, -16), (0.58, 6, 142, -26), (0.69, 34, 140, -30), (0.80, 48, 134, -30), (0.90, 44, 118, -18)),
               arm=(12, 62, 88, 12, 21, 6), curl=1.05, look=0.22, pole=-0.8, wall=True)


def stride(g, n=40):
    """One stride from its recipe: frames, how far it travels, and the worst reach missed."""
    T, hold = g["stride"], g["hold"]
    l1, l2 = (np.linalg.norm(B[k + ".L"][1] - B[k + ".L"][0]) for k in ("Thigh", "Shin"))
    foot = curve([k[0] * hold for k in g["foot"]], [k[1] for k in g["foot"]], 0, 0)
    peak = max(g["air"], key=lambda k: k[1])[0]
    mid = g.get("high", (hold + 0.5) / 2)       # the body is highest in flight, or walking, over the foot

    def body(u):
        w = math.cos(2 * math.pi * (u - peak))                  # +1 as the left knee peaks
        side = math.cos(2 * math.pi * (u - hold / 2))           # +1 over the left foot
        a, c = g["twist"]
        tilt = sum(g["lean"])
        return torso(pose(px=0.010 * side, pz=g["hip"] + g["bob"] * math.cos(4 * math.pi * (u - mid)), pp=g["lean"][0], sp=g["lean"][1], pq=-a * w, sy=(a + c) * w,
                          pr=1.6 * side, sr=-1.6 * side, hp=-g.get("look", 0.80) * tilt, hy=-c * 0.8 * w))

    def hip(u, sd):
        h = follow(body(u)[0], "Hips", "Thigh" + sd)
        return -h[1], h[2]

    def down(t, u, sd):
        """Thigh, knee and ankle angles with the foot on the ground."""
        p = foot(t)
        f, z = np.array(planted(g["land"] - T * t, p)) - hip(u, sd)
        d = min(math.hypot(f, z), (l1 + l2) * 0.997)
        k = math.pi - math.acos((l1 * l1 + l2 * l2 - d * d) / (2 * l1 * l2))
        a = math.atan2(f, -z) + math.acos((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d))
        a, k = math.degrees(a), math.degrees(k)
        return np.array((a, k, p + a - k))
    legs_ = {}
    for sd, o in ((".L", 0.0), (".R", 0.5)):
        e = 1e-3
        a0, a1, b0, b1 = down(hold - e, hold - e + o, sd), down(hold, hold + o, sd), down(0, 1 + o, sd), down(e, 1 + e + o, sd)
        xs = [hold] + [k[0] for k in g["air"]] + [1]
        legs_[sd] = [curve(xs, [a1[i]] + [k[i + 1] for k in g["air"]] + [b0[i]], (a1[i] - a0[i]) / e, (b1[i] - b0[i]) / e) for i in range(3)]
    out, miss = [], 0.0
    for i in range(n):
        u = i / n
        D, hr, cr = body(u)
        for sd, s, o in ((".L", 1, 0.0), (".R", -1, 0.5)):
            t = (u - o) % 1
            hf, hz = hip(u, sd)
            if t < hold:
                p = foot(t)
                f, z = planted(g["land"] - T * t, p)
                miss = max(miss, math.hypot(f - hf, z - hz) - (l1 + l2) * 0.997)
            else:
                a, k, e = (c(t) for c in legs_[sd])
                p = e - (a - k)
                a, b = math.radians(a), math.radians(a - k)
                f, z = hf + l1 * math.sin(a) + l2 * math.sin(b), hz - l1 * math.cos(a) - l2 * math.cos(b)
            legs(D, sd, np.array((s * g["wide"], -f, z)), np.array((s * 0.16, -1.0, g.get("pole", 0.25))), True)
            D["Foot" + sd] = (R(p, s * 6, 0), D["Foot" + sd][1])
            # toes stay flat while the heel lifts, then straighten in the air
            bend = max(p, 0) if t < hold else max(max(foot(hold), 0) * (1 - (t - hold) / 0.10), max(foot(0), 0) * (1 - (1 - t) / 0.07), 0)
            D["Toe" + sd] = (R(p - bend * 0.92, s * 6, 0), follow(D, "Foot" + sd, "Toe" + sd))
            mean, amp, elbow, more, away, across = g["arm"]
            w = math.cos(2 * math.pi * (t - peak - 0.5))        # forward with the other knee
            arm(D, cr, sd, mean + amp * w, elbow + more * w, away, across + 8 * w)
        out.append(finish(D, (g["curl"], g["curl"])))
    out = begin(out)
    if g.get("wall"):
        # stand the ground up in front of the avatar, hips where climbing has them
        up = np.array(((1.0, 0, 0), (0, 0, 1.0), (0, -1.0, 0)))
        out = [{k: (r, h) if k == "Root" else (up @ r, up @ h + np.array((0, -WALL, 0.965))) for k, (r, h) in D.items()} for D in out]
    return out, dict(stride=T, miss=round(float(miss), 3))


# Hand over hand, facing the wall: phase 0 is the right hand taking hold.
REACH_UP = dict(stride=2.4, hand=0.40, foot=0.245, top=1.95, step=0.62)


def climbing(n=40):
    g = REACH_UP
    T = g["stride"]
    out, miss = [], 0.0
    arm_len = (L_UP + L_FO) * 0.992
    # off the wall: out of the hold, back past the ribs, up and over to the next one
    low = g["top"] - T * g["hand"]
    hz = curve([g["hand"], 0.58, 0.74, 0.90, 1], [low, low + 0.10, 1.52, 1.92, g["top"]], -T, -T)
    hf = curve([g["hand"], 0.58, 0.74, 0.90, 1], [0.375, 0.22, 0.18, 0.28, 0.375], 0, 0.4)
    hx = curve([g["hand"], 0.58, 0.74, 0.90, 1], [0.25, 0.31, 0.33, 0.25, 0.20], 0, 0)
    base = g["step"] - T * g["foot"]
    fz = curve([g["foot"], 0.46, 0.66, 0.86, 1], [base, base + 0.05, 0.40, 0.66, g["step"]], -T, -T)
    ff = curve([g["foot"], 0.46, 0.66, 0.86, 1], [0.335, 0.20, 0.12, 0.25, 0.335], 0, 0.3)
    fp = curve([0, g["foot"], 0.46, 0.66, 0.86, 1], [-22, 34, 42, 12, -20, -22], 0, 0)
    for i in range(n):
        u = i / n
        pull = math.cos(2 * math.pi * (u - 0.17))               # +1 hanging off the right hand
        surge = math.cos(4 * math.pi * (u - 0.33))              # highest as each push ends
        D, hr, cr = torso(pose(px=-0.035 * pull, py=0.045, pz=0.965 + 0.060 * surge, pp=-3, sp=2 - 3 * surge, pr=-5 * pull, sr=9 * pull, pq=7 * pull, sy=-13 * pull,
                               hp=-20, hy=5 * pull))
        curl = {}
        for sd, s, o in ((".R", -1, 0.0), (".L", 1, 0.5)):
            t = (u - o) % 1
            held = t < g["hand"]
            z = g["top"] - T * t if held else hz(t)
            x = 0.20 + 0.05 * t / g["hand"] if held else hx(t)
            w = np.array((s * x, -(0.375 if held else hf(t)), z))
            rest = unit(head("Forearm" + sd) - head("UpperArm" + sd))
            a = follow(D, "Chest", "Shoulder" + sd)
            D["Shoulder" + sd] = (cr @ between(rest, unit(cr.T @ (w - a)), 0.24), a)
            a = follow(D, "Shoulder" + sd, "UpperArm" + sd)
            miss = max(miss, np.linalg.norm(w - a) - arm_len) if held else miss
            j, w = ik(a, w, L_UP, L_FO, np.array((s * 0.75, 0.50, -0.65)))
            limb(D, sd, a, j, w)
            # palm flat to the wall, fingers up; a closed hand between holds
            palm = np.cross(J["Middle1"] - J["WRI"], J["Index1"] - J["Little1"])
            palm = unit(palm if palm[0] < 0 else -palm) * np.array((s, 1, 1))
            grip = frame(np.array((-s * 0.12, -0.06, 1.0)), np.array((0, -1.0, -0.06))) @ frame(B["Hand" + sd][1] - B["Hand" + sd][0], palm).T
            hold = 1.0 if held else max(0.0, 1 - (t - g["hand"]) / 0.10, 1 - (1 - t) / 0.20)
            curl[sd] = 0.90 - 0.76 * min(1.0, hold)
            q = Matrix(D["Hand" + sd][0]).to_quaternion().slerp(Matrix(grip).to_quaternion(), hold * 0.9)
            D["Hand" + sd] = (np.array(q.to_matrix()), w)
            # the opposite foot pushes with each pull
            t = (u - o - 0.52) % 1
            on = t < g["foot"]
            f, z, p = (0.335 if on else ff(t)), (g["step"] - T * t if on else fz(t)), fp(t)
            df, dz = rolled(p, J["TOE"][1] - J["ANK"][1], J["ANK"][2] - J["TOE"][2])
            legs(D, sd, np.array((s * 0.155, -(f + df), z + dz)), np.array((s * 0.95, -1.0, 0.35)), True)
            if on:
                miss = max(miss, np.linalg.norm(D["Foot" + sd][1] - np.array((s * 0.155, -(f + df), z + dz))))
            D["Foot" + sd] = (R(p, s * 24, 0), D["Foot" + sd][1])
        out.append(finish(D, (curl[".L"], curl[".R"])))
    return out + out[:1], dict(stride=T, miss=round(float(miss), 3))


# ------------------------------------------------------------------ assembly
def keyed(keys, loop):
    nf = max(2, round(keys[-1][0] * FPS))
    return [solve(interp(keys, keys[-1][0] * f / nf, loop)) for f in range(nf + 1)]


def library(log):
    clips, meta = {}, {}

    def add(name, frames, loop, **k):
        clips[name] = frames
        meta[name] = dict(dur=round((len(frames) - 1) / FPS, 3), loop=loop, **k)
        log("clip", name, meta[name])
    for name, g in (("Walk", WALK), ("Jog", JOG), ("Run", RUNNING), ("Sprint", SPRINTING), ("WallRun", SCALING)):
        fr, m = stride(g)
        add(name, fr, True, **m)
    fr, m = climbing()
    add("Climb", fr, True, **m)
    fr, m = backflip()
    add("Backflip", fr, False, **m)
    add("Stop", take("16_57", 0.42, 1.55, 0.35), False, src="16_57")
    add("Leap", take("49_04", 1.28, 1.86, 0.2), False, src="49_04")
    add("LandSoft", take("13_11", 2.36, 3.30, 0.3), False, src="13_11")
    add("Idle", [solve(idle(k / 240)) for k in range(241)], True)
    add("Sit", keyed(sway(SIT, 3.6, sp=2.5, hp=-2, hy=9, lz=0.012, rz=0.012, lc=0.1), True), True)
    add("StandUp", keyed([(0, SIT), (0.35, {**SIT, "sp": 34, "ly": -0.12, "ry": -0.12, "lz": -0.40, "rz": -0.40, "lx": 0.18, "rx": 0.18, "pz": 0.14, "lc": 0.05, "rc": 0.05,
                                            "ay": 0.24, "az": 0.06, "ap": 10, "by": 0.22, "bz": 0.02, "bp": 10}),
                          (0.70, {**CROUCH, "by": 0.02, "bz": 0.095, "bp": 0, "ay": 0.12}), (1.20, IDLE)], False), False)
    add("Rise", keyed(sway(RISE, 0.8, lz=-0.03, az=-0.03), True), True)
    add("Fall", keyed(sway(FALL, 0.7, lz=0.10, rz=-0.08, ly=0.05, az=0.05, bz=-0.04, sr=4), True), True)
    add("Dive", keyed([(0, DIVE1), (0.4, DIVE2), (0.8, DIVE1)], True), True)
    add("Tuck", keyed(sway(TUCK, 0.6, sp=2), True), True)
    for n, p in (("SwingBack", SW_BACK), ("SwingMid", SW_MID), ("SwingFront", SW_FRONT)):
        add(n, keyed(sway(p, 1.0, lz=0.03, hy=4), True), True)
        add(n + "L", keyed(sway(mirror(p), 1.0, rz=0.03, hy=-4), True), True)
    add("Land", keyed([(0, {**FALL, "az": 0.12, "bz": 0.12, "ay": 0.12, "by": -0.12}), (0.09, SLAM), (0.30, {**SLAM, "pz": 0.38, "sp": 27, "hp": -52}),
                       (0.52, {**CROUCH, "lx": 0.20, "ly": -0.10}), (0.95, IDLE)], False), False)
    add("Perch", keyed(sway(PERCH, 3.0, sp=2, hy=-14, pz=0.008), True), True)
    add("Interact", keyed([(0, IDLE), (0.34, REACH), (0.62, {**REACH, "ry": 0.51, "rc": 0.3}), (1.15, IDLE)], False), False)
    return clips, meta


def build(arm, bones, joints, log):
    global L_UP, L_FO
    B.update(bones)
    J.update(joints)
    ORDER[:] = list(bones)
    L_UP, L_FO = np.linalg.norm(J["ELB"] - J["SHO"]), np.linalg.norm(J["WRI"] - J["ELB"])
    rest = {n: np.array(arm.data.bones[n].matrix_local) for n in ORDER}
    clips, meta = library(log)
    arm.animation_data_create()
    for name, frames in clips.items():
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        arm.animation_data.action = act
        prev = {}
        for f, D in enumerate(frames):
            W = {}
            for n in ORDER:
                r, h = D[n]
                w = np.eye(4)
                w[:3, :3], w[:3, 3] = r @ rest[n][:3, :3], h
                W[n] = w
                p = B[n][2]
                if p is None:
                    continue
                loc = Matrix(np.linalg.inv(np.linalg.inv(rest[p]) @ rest[n]) @ np.linalg.inv(W[p]) @ w)
                q = loc.to_quaternion()
                if n in prev and prev[n].dot(q) < 0:
                    q.negate()
                prev[n] = q
                pb = arm.pose.bones[n]
                pb.rotation_quaternion = q
                pb.keyframe_insert("rotation_quaternion", frame=f)
                if n == "Hips":
                    pb.location = loc.to_translation()
                    pb.keyframe_insert("location", frame=f)
        tr = arm.animation_data.nla_tracks.new()
        tr.name = name
        tr.strips.new(name, 0, act)
        tr.mute = True
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    log(len(clips), "clips keyed")
    return meta


def write_meta(meta, path):
    keep = {n: {k: v for k, v in m.items() if k in ("dur", "loop", "stride")} for n, m in meta.items()}
    with open(path, "w") as f:
        json.dump(dict(clips=keep), f, separators=(",", ":"))


# ------------------------------------------------------------- contact sheet
def sheet(arm, hero, out, args):
    os.makedirs(out, exist_ok=True)
    clips = "--clips" in args
    sc = bpy.context.scene
    tex = os.path.join(os.path.dirname(os.path.dirname(HERE)), "project", "public", "textures")
    mat = hero.data.materials[0]
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    o, b = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], o.inputs[0])

    def img(n, data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(tex, n + ".webp"))
        t.image.colorspace_settings.name = "Non-Color" if data else "sRGB"
        return t
    c, n_, r_, g = img("hero-color", 0), img("hero-normal", 1), img("hero-orm", 1), img("hero-glow", 1)
    nt.links.new(c.outputs[0], b.inputs["Base Color"])
    if not clips:                          # object-space normals only hold in the rest pose
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.space = "OBJECT"
        nt.links.new(n_.outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    s = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(r_.outputs[0], s.inputs[0])
    nt.links.new(s.outputs[1], b.inputs["Roughness"])
    nt.links.new(s.outputs[2], b.inputs["Metallic"])
    b.inputs["Emission Color"].default_value = (0.1, 0.78, 1, 1)
    nt.links.new(g.outputs[0], b.inputs["Emission Strength"])
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type != "CPU"
    sc.cycles.device = "GPU"
    sc.cycles.samples = 6 if clips else 24
    sc.cycles.use_denoising = not clips
    sc.cycles.max_bounces = 3
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    sc.world = w
    bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.16, 0.20, 0.30, 1), 1.0
    for rot, e, col in (((55, 0, 35), 5, (1, 0.93, 0.85)), ((60, 0, 200), 5, (0.45, 0.65, 1)), ((70, 0, -80), 2.5, (1, 0.4, 0.75))):
        li = bpy.data.lights.new("s", "SUN")
        li.energy, li.color, li.angle = e, col, 0.2
        lo = bpy.data.objects.new("s", li)
        lo.rotation_euler = [math.radians(v) for v in rot]
        sc.collection.objects.link(lo)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.view_settings.view_transform = "AgX"

    def shot(path, p, t, scale, rx, ry):
        cam.data.type = "ORTHO"
        cam.location = p
        cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
        cam.data.ortho_scale = scale
        sc.render.resolution_x, sc.render.resolution_y = rx, ry
        sc.render.filepath = os.path.join(out, path)
        bpy.ops.render.render(write_still=True)
    if not clips:
        for i, a in enumerate((-20, 180)):
            r = math.radians(a)
            shot(f"turn_{i}.png", (5 * math.sin(r), -5 * math.cos(r), 1.3), (0, 0, 0.95), 2.05, 640, 960)
        shot("face.png", (1.6, -4, 2.0), (0, -0.05, 1.58), 0.62, 700, 700)
        shot("back.png", (-1.2, 4, 2.0), (0, 0, 1.45), 0.75, 700, 700)
        shot("hand.png", (3, -2.2, 1.2), (0.40, -0.06, 0.95), 0.42, 700, 700)
        shot("foot.png", (2.4, -3, 1.1), (0.17, 0, 0.20), 0.62, 700, 700)
        return
    k = args.index("--clips") + 1
    only = args[k].split(",") if len(args) > k and not args[k].startswith("--") else None
    for t in arm.animation_data.nla_tracks:
        if only and t.name not in only:
            continue
        for q in arm.animation_data.nla_tracks:
            q.mute = q != t
        d = t.strips[0].action.frame_range[1]
        n = 8
        for i in range(n):
            f = d * i / (n if t.name in ("Walk", "Jog", "Run", "Sprint", "WallRun", "Climb", "Idle") else n - 1)
            sc.frame_set(int(f), subframe=f % 1)
            shot(f"clip_{t.name}_{i}.png", (5, -1.6, 1.3), (0, 0, 0.85), 2.6, 190, 230)
