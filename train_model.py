# train_model.py - train calorie model without getting blocked by scipy/sklearn DLLs
# How to use:
#   1. Make sure data/calories.csv exists
#   2. Run: py train_model.py
#   3. Output is saved to model/kalori_model.pkl (used automatically by app.py)

import os

import joblib
import numpy as np
import pandas as pd

FOLDER = os.path.dirname(os.path.abspath(__file__))
CALORIES = os.path.join(FOLDER, "data", "calories.csv")
EXERCISE = os.path.join(FOLDER, "data", "exercise.csv")
MODEL_PATH = os.path.join(FOLDER, "model", "kalori_model.pkl")
HELPER_PATH = os.path.join(FOLDER, "model_utils.py")

# Auto-generate helper module so joblib.load() in app.py can load the model without changing app.py
# Model predicts CALORIES PER MINUTE from user profile, then multiplies by duration.
helper_code = """import numpy as np

class RegresiLinearModel:
    def __init__(self, coef, intercept, fitur):
        self.coef_ = np.array(coef, dtype=float)
        self.intercept_ = float(intercept)
        self.fitur = list(fitur)

    def predict(self, X):
        per_minute = X[self.fitur].to_numpy(dtype=float) @ self.coef_ + self.intercept_
        return np.maximum(per_minute, 0) * X["Duration"].to_numpy(dtype=float)
"""
with open(HELPER_PATH, "w", encoding="utf-8") as f:
    f.write(helper_code)

from model_utils import RegresiLinearModel

# 1. Load data
df = pd.read_csv(CALORIES)
if "Gender" not in df.columns:
    # dataset version split into two files: merge on User_ID
    df = pd.read_csv(EXERCISE).merge(df, on="User_ID")

# 2. Prepare columns: heart rate and body temp are not used
#    Target is calories per minute (Calories / Duration), not total calories
df["Gender"] = df["Gender"].map({"male": 1, "female": 0})
features = ["Gender", "Age", "Height", "Weight"]
X = df[features].to_numpy(dtype=float)
y = (df["Calories"] / df["Duration"]).to_numpy(dtype=float)

# 3. Split data: 80% for training, 20% for testing
rng = np.random.default_rng(42)
idx = rng.permutation(len(df))
split_idx = int(len(df) * 0.8)
train_idx, test_idx = idx[:split_idx], idx[split_idx:]

# 4. Train model (Ordinary Least Squares Linear Regression)
X_train_b = np.column_stack([np.ones(len(train_idx)), X[train_idx]])
params, _, _, _ = np.linalg.lstsq(X_train_b, y[train_idx], rcond=None)
intercept, coef = params[0], params[1:]

model = RegresiLinearModel(coef, intercept, features)

# 5. Evaluate model: compare predicted total calories against actual total calories
test_data = df.iloc[test_idx]
predictions = model.predict(test_data)
y_test = test_data["Calories"].to_numpy(dtype=float)
mae = np.mean(np.abs(y_test - predictions))
ss_res = np.sum((y_test - predictions) ** 2)
ss_tot = np.sum((y_test - np.mean(y_test)) ** 2)
r2 = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0.0

print("Mean absolute error (MAE):", round(float(mae), 2), "kcal")
print("R2:", round(float(r2), 4))
print("Training duration range:", df["Duration"].min(), "to", df["Duration"].max(), "minutes")
print("Note: calories are computed per minute then multiplied by duration. Routes longer than this range are extrapolated.")

# 6. Save model
os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
joblib.dump(model, MODEL_PATH)
print("Model saved to", MODEL_PATH)
