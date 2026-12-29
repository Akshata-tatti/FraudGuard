from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from pathlib import Path
from datetime import datetime
import joblib
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "fraudguard.db"
MODEL_PATH = BASE_DIR / "fraud_model.joblib"

app = Flask(__name__)
app.secret_key = "change-this-demo-secret-before-deployment"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT NOT NULL,
                amount REAL NOT NULL,
                hour INTEGER NOT NULL,
                international INTEGER NOT NULL,
                new_device INTEGER NOT NULL,
                failed_attempts INTEGER NOT NULL,
                merchant_risk INTEGER NOT NULL,
                distance_km REAL NOT NULL,
                prediction TEXT NOT NULL,
                probability REAL NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

def load_model():
    if not MODEL_PATH.exists():
        raise RuntimeError("Model file not found. Run: python train_model.py")
    return joblib.load(MODEL_PATH)

model = None

@app.route("/", methods=["GET"])
def index():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM transactions ORDER BY id DESC LIMIT 100"
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        flagged = conn.execute(
            "SELECT COUNT(*) FROM transactions WHERE prediction='Review'"
        ).fetchone()[0]
        legitimate = total - flagged
    return render_template(
        "index.html", rows=rows, total=total, flagged=flagged,
        legitimate=legitimate
    )

@app.route("/analyze", methods=["POST"])
def analyze():
    try:
        customer_id = request.form["customer_id"].strip()
        amount = float(request.form["amount"])
        hour = int(request.form["hour"])
        international = int(request.form["international"])
        new_device = int(request.form["new_device"])
        failed_attempts = int(request.form["failed_attempts"])
        merchant_risk = int(request.form["merchant_risk"])
        distance_km = float(request.form["distance_km"])

        if not customer_id or amount <= 0 or not (0 <= hour <= 23):
            raise ValueError("Enter a customer ID, a positive amount and an hour from 0 to 23.")
        if international not in (0, 1) or new_device not in (0, 1):
            raise ValueError("Choose valid yes/no values.")
        if failed_attempts < 0 or merchant_risk not in (0, 1, 2) or distance_km < 0:
            raise ValueError("Check failed attempts, merchant risk and distance.")

        features = pd.DataFrame([{
            "amount": amount,
            "hour": hour,
            "international": international,
            "new_device": new_device,
            "failed_attempts": failed_attempts,
            "merchant_risk": merchant_risk,
            "distance_km": distance_km
        }])
        probabilities = model.predict_proba(features)[0]
        fraud_index = list(model.classes_).index(1)
        probability = float(probabilities[fraud_index])
        # This demo threshold flags transactions for review; it does not prove fraud.
        prediction = "Review" if probability >= 0.50 else "Likely legitimate"

        with get_db() as conn:
            conn.execute("""
                INSERT INTO transactions
                (customer_id, amount, hour, international, new_device,
                 failed_attempts, merchant_risk, distance_km, prediction,
                 probability, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (customer_id, amount, hour, international, new_device,
                  failed_attempts, merchant_risk, distance_km, prediction,
                  probability, datetime.now().strftime("%Y-%m-%d %H:%M")))
        flash(f"Analysis complete: {prediction}. Treat this as a review signal, not a final decision.")
    except (ValueError, KeyError) as exc:
        flash(str(exc))
    return redirect(url_for("index"))

@app.route("/clear", methods=["POST"])
def clear_history():
    with get_db() as conn:
        conn.execute("DELETE FROM transactions")
    flash("Demo transaction history cleared.")
    return redirect(url_for("index"))

if __name__ == "__main__":
    init_db()
    model = load_model()
    app.run(debug=True)
