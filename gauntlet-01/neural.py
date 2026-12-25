"""One fixed tanh layer, linear skip and fitted log-quantile readout."""
from typing import NamedTuple
import numpy as np


class Model(NamedTuple):
    weights: np.ndarray
    bias: np.ndarray
    readout: np.ndarray


def _features(X: np.ndarray, weights: np.ndarray, bias: np.ndarray) -> np.ndarray:
    x = (X - (0.15, 0.13, 0.1075)) / (0.35, 0.09, 0.0425)
    return np.column_stack((np.ones(len(x)), x, np.tanh(x @ weights + bias)))


def fit(X: np.ndarray, Y: np.ndarray) -> Model:
    rng = np.random.default_rng(413)
    weights = rng.normal(0, 0.20, (3, 64))
    bias = rng.normal(0, 0.55, 64)
    A = _features(X, weights, bias)
    # Remove the known terminal pole before learning the smooth remainder.
    target = np.log(Y * (X[:, 2:3] - 0.025))
    ridge = np.eye(A.shape[1]) * 1e-6
    return Model(weights, bias, np.linalg.solve(A.T @ A + ridge, A.T @ target))


def predict(model: Model, X: np.ndarray) -> np.ndarray:
    if np.any(X[:, 2] <= 0.025):
        raise ValueError("Discount rate must exceed terminal growth.")
    A = _features(X, model.weights, model.bias)
    return np.exp(A @ model.readout) / (X[:, 2:3] - 0.025)
