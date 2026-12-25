"""A comonotonic cash-flow proxy with a fitted neural residual and exact fallback."""
from typing import Callable, NamedTuple

import numpy as np
from numpy.typing import NDArray

Matrix = NDArray[np.float64]
_YEARS = np.arange(1., 6.)
_GROWTH = np.cumsum(.65 ** (_YEARS - 1))
_Q = np.sqrt(_YEARS)[:, None] * np.array([-1.6448536269514729, 0., 1.6448536269514729])


class Hybrid(NamedTuple):
    low: Matrix
    high: Matrix
    hidden: Matrix
    output: Matrix


def _proxy(x: Matrix) -> Matrix:
    # Each discounted year has a lognormal distribution. Its quantiles
    # are analytic. Summing those assumes perfect dependence between years.
    g, vol, rate = x.T[:, :, None]
    pv = .16 * np.exp((.03 - np.log1p(rate)) * _YEARS + (g - .03) * _GROWTH)
    pv[:, -1] *= (1. + rate[:, 0]) / (rate[:, 0] - .025)
    return (pv[:, :, None] * np.exp(vol[:, :, None] * _Q)).sum(axis=1)


def _features(x: Matrix, low: Matrix, high: Matrix, hidden: Matrix) -> Matrix:
    augmented = np.column_stack((np.ones(len(x)), 2 * (x - low) / (high - low) - 1))
    return np.column_stack((augmented, np.tanh(augmented @ hidden)))


def fit(X: Matrix, Y: Matrix) -> Hybrid:
    low, high = X.min(axis=0), X.max(axis=0)
    # Fixed random hidden layer, linear skips, ridge-trained readout.
    hidden = np.random.default_rng(1168).normal(0., .45, (4, 72))
    features = _features(X, low, high, hidden)
    residual = np.log(Y / _proxy(X))
    w = np.linalg.solve(features.T @ features + 1e-3 * np.eye(features.shape[1]),
                        features.T @ residual)
    return Hybrid(low, high, hidden, w)


def predict(model: Hybrid, X: Matrix, exact: Callable[[Matrix], Matrix]) -> tuple[Matrix, int]:
    if not np.isfinite(X).all() or (X[:, 2] <= .025).any() or (X[:, 1] < 0.).any():
        raise ValueError("Require finite inputs, nonnegative volatility and discount above 2.5%")
    good = ((X >= model.low) & (X <= model.high)).all(axis=1)
    result = np.empty((len(X), 3))
    if good.any():
        x = X[good]
        residual = _features(x, model.low, model.high, model.hidden) @ model.output
        result[good] = _proxy(x) * np.exp(residual)
        y = result[good]
        good[good] = (np.isfinite(y).all(axis=1) & (y[:, 0] > 0) &
                      (np.diff(y, axis=1) >= 0).all(axis=1))
    fallback = ~good
    if fallback.any():
        result[fallback] = exact(X[fallback])
    return result, int(fallback.sum())
