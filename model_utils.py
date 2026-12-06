import numpy as np

class RegresiLinearModel:
    def __init__(self, coef, intercept, fitur):
        self.coef_ = np.array(coef, dtype=float)
        self.intercept_ = float(intercept)
        self.fitur = list(fitur)

    def predict(self, X):
        per_minute = X[self.fitur].to_numpy(dtype=float) @ self.coef_ + self.intercept_
        return np.maximum(per_minute, 0) * X["Duration"].to_numpy(dtype=float)
