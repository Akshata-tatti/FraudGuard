"""
Creates a small illustrative training dataset and trains a demo classifier.
The generated data is synthetic, not real bank data, and is for learning only.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
import joblib

BASE_DIR = Path(__file__).resolve().parent
rng = np.random.default_rng(42)
n = 5000

df = pd.DataFrame({
    "amount": np.clip(rng.lognormal(mean=7.0, sigma=1.0, size=n), 10, 200000),
    "hour": rng.integers(0, 24, n),
    "international": rng.binomial(1, 0.12, n),
    "new_device": rng.binomial(1, 0.20, n),
    "failed_attempts": np.clip(rng.poisson(0.35, n), 0, 6),
    "merchant_risk": rng.choice([0, 1, 2], n, p=[0.70, 0.22, 0.08]),
    "distance_km": np.clip(rng.exponential(30, n), 0, 1000)
})

# Synthetic teaching labels based on a transparent rule with some noise.
score = (
    (df["amount"] > 50000).astype(int) * 1.2
    + (df["hour"].between(0, 4)).astype(int) * 0.8
    + df["international"] * 0.9
    + df["new_device"] * 0.8
    + (df["failed_attempts"] >= 2).astype(int) * 1.0
    + (df["merchant_risk"] == 2).astype(int) * 1.0
    + (df["distance_km"] > 200).astype(int) * 0.7
    + rng.normal(0, 0.8, n)
)
df["fraud"] = (score > 2.7).astype(int)

X = df.drop(columns=["fraud"])
y = df["fraud"]
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)

model = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("classifier", RandomForestClassifier(
        n_estimators=150, random_state=42, class_weight="balanced"
    ))
])
model.fit(X_train, y_train)
pred = model.predict(X_test)

print("Demo model evaluation on synthetic test data")
print(classification_report(y_test, pred, zero_division=0))
print("Confusion matrix:")
print(confusion_matrix(y_test, pred))

joblib.dump(model, BASE_DIR / "fraud_model.joblib")
print("Saved fraud_model.joblib")
