"""Numerical proposals for two-copy fits on arbitrary tone measurements.

A failed optimizer never rejects a fit. Exact rational witnesses or sign
proofs are required for every reported decision. No SciPy dependency.
"""

from __future__ import annotations

import math
from fractions import Fraction as F

import numpy as np

from . import path_cover
from . import ray_model as rm


def arrays(tones, guards):
    k, a, b, g, h, p = np.asarray(tones, dtype=float).T
    w = (b / a) * np.exp(1j * p * (math.pi / 180000000))
    if not guards:
        g, h = a, b
    return k, w, g / a, h / a


def _seeds(data, n=26, starts=4):
    """Whiten the two diagonal blocks and rank promising separation and clock pairs.

    The largest singular value of the whitened cross block ranks alignments.
    Keep well-separated starts. Only a proposal, never an exclusion.
    """
    k, w, g, h = data
    p, q = np.meshgrid(
        (np.arange(n) + 0.5) * np.pi / n, (np.arange(-2 * n, 2 * n)) * 0.5 * np.pi / n
    )
    # No dependence of within-block terms on common phase slope.
    h0 = p[0, :, None] / 2
    T = np.stack((np.cos(h0 * k), np.sin(h0 * k) / np.sin(h0)), axis=-1)
    a = abs(w)
    # Approximate relative error scaling.
    G = np.maximum(1e-9, g + h / a)
    G = (np.median(G) / np.maximum(G, 1e-9)) ** 2
    L1 = np.linalg.inv(np.linalg.cholesky(T.swapaxes(-2, -1) @ (T * (a * G)[:, None])))
    L2 = np.linalg.inv(np.linalg.cholesky(T.swapaxes(-2, -1) @ (T * (G / a)[:, None])))
    c = np.exp(1j * q[:, 0, None] * k) * (w.conj() / a * G)
    U = (T[:, :, None, :] * T[:, :, :, None]).reshape(n, len(k), 4)
    D = (c @ U.transpose(1, 0, 2).reshape(len(k), -1)).reshape(len(c), n, 2, 2)
    C = L1 @ D @ L2.swapaxes(-1, -2)
    norm = (abs(C) ** 2).sum(axis=(-1, -2))
    det = abs(C[..., 0, 0] * C[..., 1, 1] - C[..., 0, 1] * C[..., 1, 0]) ** 2
    S = norm + np.maximum(0, norm**2 - 4 * det) ** 0.5
    for _ in range(starts):
        i, j = np.unravel_index(np.argmax(S), S.shape)
        x, _, y = np.linalg.svd(C[i, j])
        joint = np.r_[L1[j].T @ x[:, 0], L2[j].T @ y[0].conj()]
        yield p[i, j], q[i, j], joint
        S[
            (abs(p - p[i, j]) < 0.19) & (abs((q - q[i, j] + np.pi) % (2 * np.pi) - np.pi) < 0.20)
        ] = -2


def _compact(p, q, y):
    i = int(np.argmax(abs(y)))
    c = np.delete(y / y[i], i)
    return np.r_[p, q, c.real, c.imag], i


def _residual(data, v, ind, jac=True):
    """Disk residual and Jacobian in eight real coordinates, fixing a complex gauge."""
    k, w, g, h = data
    c = np.insert(v[2:5] + 1j * v[5:8], ind, 1)
    a, b = v[:2]
    t = np.exp(0.5j * a * k)
    sa, ca = math.sin(0.5 * a), math.cos(0.5 * a)
    z = np.exp(1j * b * k)
    F = np.column_stack((t.real, t.imag / sa))
    S = F @ c[:2]
    Y = (F @ c[2:]) * z
    u = w * S - Y
    den = np.maximum(1e-20, h * abs(S) + g * abs(Y))
    r = u / den
    if not jac:
        return r
    dF = 0.5 * np.column_stack((-k * t.imag, (k * t.real - ca * t.imag / sa) / sa))
    dsp = np.zeros((len(k), 8), complex)
    dyp = np.zeros_like(dsp)
    dsp[:, 0] = dF @ c[:2]
    dyp[:, 0] = z * (dF @ c[2:])
    dyp[:, 1] = 1j * k * Y
    j = [l for l in range(4) if l != ind]
    dsp[:, 2:5] = np.column_stack((F, F * 0))[:, j]
    dyp[:, 2:5] = np.column_stack((F * 0, F))[:, j] * z[:, None]
    dsp[:, 5:] = dsp[:, 2:5] * 1j
    dyp[:, 5:] = dyp[:, 2:5] * 1j
    ds = (h * S.conj() / np.maximum(1e-20, abs(S)))[:, None] * dsp
    dy = (g * Y.conj() / np.maximum(1e-20, abs(Y)))[:, None] * dyp
    J = (w[:, None] * dsp - dyp - r[:, None] * (ds + dy).real) / den[:, None]
    return r, J, c, S, Y, den


def _refine(data, start, early, limit=32):
    """Damped Gauss–Newton iterations, moving from least squares to a smooth maximum."""
    v, ind = _compact(*start)
    best = v
    score = max(abs(_residual(data, v, ind, False)))
    damping = 1e-4
    trials = 0
    stages = [(0.0, 7), (3.0, 6), (14.0, 7), (75.0, 7), (420.0, 6)]
    if limit > 32:
        stages.extend([(2400.0, 12), (12000.0, 13), (80000.0, 14), (480000.0, 14), (3100000.0, 16)])
    for p, maxiter in stages:
        if trials >= limit:
            break
        for _ in range(maxiter):
            r, J, *_ = _residual(data, v, ind)
            G = abs(r) ** 2
            scale = max(G.max(), 1e-23)
            if scale < 1e-19 or score <= early:
                break
            ratios = np.exp(p * (G / scale - 1))
            ratios /= ratios.sum()
            gk = (J.conj() * r[:, None]).real
            grad = ratios @ gk
            hess = (J.conj().T @ (ratios[:, None] * J)).real
            res = gk - grad
            hess += 2 * p / scale * res.T @ (ratios[:, None] * res)
            hess += damping * np.diag(np.maximum(1e-10, hess.diagonal()))
            try:
                step = np.linalg.solve(hess, grad)
            except np.linalg.LinAlgError:
                break
            if np.linalg.norm(step) < 1e-8:
                break

            # Backtrack on the log-sum-exp cost at the current scale.
            def dist(u, p=p, scale=scale):
                if p == 0:
                    return np.mean(u)
                m = np.max(u)
                return m + scale / p * np.log(np.sum(np.exp(p * (u - m) / scale)))

            startcost = dist(G)
            trials += 1
            for m in [1, 0.5, 0.25, 0.125, 0.0625, 0.015625]:
                x = v - m * step
                x[0] = max(1e-4, min(math.pi, x[0]))
                if np.max(abs(x)) > 100:
                    continue
                new = abs(_residual(data, x, ind, False))
                if new.max() < score:
                    score = new.max()
                    best = x.copy()
                if dist(new**2) < startcost:
                    damping = max(1e-7, damping * 0.4)
                    v = x
                    break
            else:
                damping = min(1e4, damping * 50)
            if trials >= limit:
                break
        if score <= early:
            break
    r, J, c, X, Y, den = _residual(data, best, ind)
    # Estimate nonnegative weights from gradients near the worst residual.
    act = abs(r) > (0.96 if limit <= 32 else 0.99995) * score
    if not act.any():
        act[:] = True
    grad = (J.conj() * r[:, None]).real
    lam = np.zeros(len(r))
    for _ in range(len(r)):
        if act.sum() <= 1:
            lam[act] = 1
            break
        A = grad[act].T
        if limit > 32:
            A = A / np.maximum(1e-16, np.linalg.norm(A, axis=1))[:, None]
        H = np.vstack((A, np.ones(act.sum())))
        x = np.linalg.lstsq(H, np.r_[np.zeros(8), 1.0], rcond=None)[0]
        if x.min() >= 0:
            lam[act] = x
            break
        act[np.where(act)[0][np.argmin(x)]] = False
    _, w, g, h = data
    f = lam * abs(w) / den**2
    rho = g * abs(Y) / np.maximum(1e-18, h * abs(X))
    return float(score), best, ind, c, f / np.mean(f), rho


def _multipliers(weights, splits):
    return {
        "weights": [round(float(x) * rm.WEIGHT) for x in weights],
        "splits": [round(float(x) * rm.WEIGHT) for x in np.clip(splits, 1e-5, 1e5)],
    }


def propose(tones, *, guards, early=0, starts=3, limit=32):
    """Return the best numerical proposal, a normalised response and a dual proposal."""
    if len(tones) < 5:
        return None
    data = arrays(tones, guards)
    best = None
    with np.errstate(all="raise", under="ignore"):
        try:
            for start in _seeds(data, starts=starts):
                score, v, i, c, f, rho = _refine(data, start, early, limit)
                if best and score >= best[0]:
                    continue
                point = rm.encode(v[0], v[1], c)
                multipliers = _multipliers(f, rho)
                best = (score, point, multipliers, v, i)
                if score < early:
                    break
        except (np.linalg.LinAlgError, ArithmeticError, ValueError):
            pass
    return best


def _signs(matrices, budget):
    """Try a bounded proof. Only a complete cover counts."""
    if not matrices:
        return None
    return path_cover.prove(matrices, max_depth=30, budget=budget)


def exclusion(tones, tolerance, *, guards, proposals=(), bound=None, budget=300):
    rows = []
    used = []
    for z in [rm.uniform(len(tones)), *proposals]:
        try:
            a = rm.quadratic(tones, tolerance, z, guards=guards, bound=bound)
        except ValueError:
            continue
        if len(a) >= 2 and a not in rows:
            rows.append(a)
            used.append(z)
    if bound and not any(z.get("constraint") for z in used):
        return None
    proof = _signs(rows, budget)
    if proof is not None:
        return {"multipliers": used, "cover": proof}
    return None


def _is_fit(point, tones, tolerance, guards):
    try:
        return rm.fits(point, tones, tolerance, guards=guards)
    except ValueError:
        return False


def check(tones, tolerance, *, guards=False, prior=(), fit=None):
    """Decide a tolerance for one subset or explicitly leave it open."""
    if len(tones) < 5:
        return {"status": "open", "reason": "coverage"}
    for point in prior:
        if _is_fit(point, tones, tolerance, guards):
            return {"status": "possible", "fit": point}
    if fit is None:
        fit = propose(tones, guards=guards, early=float(tolerance) * 0.997)
    proposals = []
    if fit:
        if _is_fit(fit[1], tones, tolerance, guards):
            return {"status": "possible", "fit": fit[1]}
        proposals.append(fit[2])
    proof = exclusion(tones, tolerance, guards=guards, proposals=proposals)
    if proof is not None:
        return {"status": "excluded", "proof": proof}
    # If the first relaxation is too loose, try a sharper residual
    # maximum.
    if fit and fit[0] < float(tolerance) * 1.4:
        alt = propose(tones, guards=guards, early=float(tolerance) * 0.99999, starts=4, limit=112)
        if alt and _is_fit(alt[1], tones, tolerance, guards):
            return {"status": "possible", "fit": alt[1]}
        if alt:
            proof = exclusion(tones, tolerance, guards=guards, proposals=(fit[2], alt[2]))
            if proof is not None:
                return {"status": "excluded", "proof": proof}
    return {"status": "open", "reason": "no_certificate"}


def diagnose(tones, tolerance, *, guards=False):
    """Test the complete set first. Re-use any successful construction on its subsets."""
    if type(tolerance) is not F or tolerance <= 0:
        raise ValueError("use a positive rational allowance")
    first = check(tones, tolerance, guards=guards)
    choices = []
    prior = [first["fit"]] if first["status"] == "possible" else []
    if len(tones) >= 6:
        for k, *_ in tones:
            trial = check(
                [row for row in tones if row[0] != k], tolerance, guards=guards, prior=prior
            )
            if trial["status"] == "possible" and trial["fit"] not in prior:
                prior.append(trial["fit"])
            choices.append({"omit_khz": k, **trial})
    return {"together": first, "omissions": choices}


def interpretation(result):
    status = result["together"]["status"]
    choices = result["omissions"]
    yes = [r["omit_khz"] for r in choices if r["status"] == "possible"]
    open0 = [r["omit_khz"] for r in choices if r["status"] == "open"]
    if status == "possible":
        return "joint"
    if status == "open":
        return "unresolved"
    if not choices:
        return "insufficient"
    if len(yes) > 1:
        return "multiple"
    if open0:
        return "unresolved"
    return "unique" if yes else "none"
