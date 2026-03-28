import time
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense
from tensorflow.keras import Input

from firebase_config import db

# =========================
# CONFIG
# =========================
SEQ_LEN = 10
SLEEP_INTERVAL = 5
MIN_DATA = 50

# =========================
# PREPARE DATA
# =========================
def create_sequences(data, seq_len=SEQ_LEN):
    X, y = [], []
    for i in range(len(data) - seq_len):
        X.append(data[i:i+seq_len])
        y.append(data[i+seq_len])
    return np.array(X), np.array(y)

# =========================
# LSTM MODEL
# =========================
def build_lstm(input_shape):
    model = Sequential([
        Input(shape=input_shape),
        LSTM(64, return_sequences=True),
        LSTM(32),
        Dense(16, activation='relu'),
        Dense(1)
    ])
    model.compile(optimizer='adam', loss='mse')
    return model

# =========================
# TRAIN MODEL
# =========================
def train_models(df, required_cols):
    try:
        df = df.copy()

        # Fill missing safely
        for col in required_cols:
            if col not in df.columns:
                df[col] = 0

        df = df.fillna(0).infer_objects(copy=False)

        features = df[required_cols].values

        X, y = create_sequences(features)

        if len(X) < 10:
            return None, None

        # LSTM
        X_lstm = X.reshape((X.shape[0], X.shape[1], X.shape[2]))
        lstm = build_lstm((X.shape[1], X.shape[2]))
        lstm.fit(X_lstm, y[:, 0], epochs=5, verbose=0)

        # Random Forest
        rf = RandomForestRegressor(n_estimators=50)
        rf.fit(X.reshape(X.shape[0], -1), y[:, 0])

        return lstm, rf

    except Exception as e:
        print("❌ Training error:", e)
        return None, None

# =========================
# PREDICT FUTURE
# =========================
def predict_future(lstm, rf, last_seq, steps=10):
    predictions = []
    current_seq = last_seq.copy()

    for _ in range(steps):
        try:
            lstm_pred = lstm.predict(current_seq[np.newaxis, :, :], verbose=0)[0][0]
            rf_pred = rf.predict(current_seq.reshape(1, -1))[0]

            final_pred = max(lstm_pred, rf_pred)
            predictions.append(float(final_pred))

            # Update next step
            new_row = current_seq[-1].copy()
            new_row[0] = final_pred  # update delay

            current_seq = np.vstack([current_seq[1:], new_row])

        except Exception as e:
            print("❌ Prediction error:", e)
            break

    return predictions

# =========================
# METRICS
# =========================
def calculate_metrics(df, required_cols):
    if len(df) < 30:
        return {"accuracy": 0, "precision": 0, "recall": 0, "f1": 0}

    train = df[:-20]
    test = df[-20:]

    lstm, rf = train_models(train, required_cols)

    if lstm is None:
        return {"accuracy": 0, "precision": 0, "recall": 0, "f1": 0}

    last_seq = train[required_cols].values[-SEQ_LEN:]
    preds = predict_future(lstm, rf, last_seq, steps=len(test))

    y_true = test['delay'].values
    y_pred = np.array(preds[:len(y_true)])

    # =========================
    # DYNAMIC THRESHOLD (SMART)
    # =========================
    mean = np.mean(y_true)
    std = np.std(y_true)

    threshold = np.percentile(y_true, 65)

    # smoothing (biar tidak loncat-loncat)
    threshold = (threshold + np.mean(y_true)) / 2

    y_true_cls = (y_true > threshold).astype(int)
    y_pred_cls = (y_pred > threshold).astype(int)

    # DEBUG
    print(f"📊 Mean: {round(mean,2)} | Std: {round(std,2)} | Threshold: {round(threshold,2)}")
    print("y_true_cls:", np.bincount(y_true_cls))
    print("y_pred_cls:", np.bincount(y_pred_cls))

    return {
        "accuracy": float(accuracy_score(y_true_cls, y_pred_cls)),
        "precision": float(precision_score(y_true_cls, y_pred_cls, zero_division=0)),
        "recall": float(recall_score(y_true_cls, y_pred_cls, zero_division=0)),
        "f1": float(f1_score(y_true_cls, y_pred_cls, zero_division=0))
    }

# =========================
# PUSH FIREBASE
# =========================
def push_forecast(forecast_hours, forecast_days, metrics):
    try:
        db.child("prediction").set({
            "forecast_hours": forecast_hours,
            "forecast_days": forecast_days,
            "metrics": metrics,
            "timestamp": time.time()
        })
    except Exception as e:
        print("❌ Firebase error:", e)

# =========================
# MAIN LOOP
# =========================
def run():
    print("🚀 Predictor running (HYBRID AI - TIME AWARE)...")

    while True:
        try:
            data = db.child("network_monitoring").get().val()

            if not data:
                print("⏳ Waiting data...")
                time.sleep(SLEEP_INTERVAL)
                continue

            df = pd.DataFrame.from_dict(data, orient='index')

            # ===== TIMESTAMP =====
            df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
            df = df.dropna(subset=['timestamp'])
            df = df.sort_values(by="timestamp")

            # ===== TIME FEATURES =====
            df['hour'] = df['timestamp'].dt.hour
            df['day'] = df['timestamp'].dt.day

            # ===== AI FEATURES =====
            df['ai_score'] = df.get('ai_score', 0)
            df['ai_score'] = df['ai_score'].fillna(0)

            df['ai_label'] = df.get('prediction_ai', 'NORMAL').map({
                "NORMAL": 0,
                "WARNING": 1,
                "CRITICAL": 2
            }).fillna(0)

            required = [
                'delay',
                'packet_loss',
                'rx_power',
                'ai_score',
                'ai_label',
                'hour',
                'day'
            ]

            if not all(col in df.columns for col in required):
                print("⚠️ Data belum lengkap")
                time.sleep(SLEEP_INTERVAL)
                continue

            df = df.dropna(subset=['delay', 'packet_loss', 'rx_power'])

            if len(df) < MIN_DATA:
                print("⏳ Data kurang...")
                time.sleep(SLEEP_INTERVAL)
                continue

            print("🧠 Training HOURLY model...")

            lstm, rf = train_models(df, required)

            if lstm is None:
                print("⚠️ Training gagal")
                time.sleep(SLEEP_INTERVAL)
                continue

            last_seq = df[required].values[-SEQ_LEN:]

            # =========================
            # HOURLY FORECAST
            # =========================
            forecast_hours = predict_future(lstm, rf, last_seq, steps=5)

            # =========================
            # DAILY FORECAST (AGGREGATED)
            # =========================
            print("📊 Training DAILY model...")

            numeric_cols = [
                'delay',
                'packet_loss',
                'rx_power',
                'ai_score',
                'ai_label',
                'hour',
                'day'
            ]

            df_daily = (
                df
                .set_index('timestamp')[numeric_cols]
                .resample('D')
                .mean()
                .dropna()
                .reset_index()
            )

            forecast_days = forecast_hours  # fallback default

            if len(df_daily) >= SEQ_LEN:
                lstm_d, rf_d = train_models(df_daily, required)

                if lstm_d is not None:
                    last_seq_daily = df_daily[required].values[-SEQ_LEN:]
                    forecast_days = predict_future(lstm_d, rf_d, last_seq_daily, steps=10)

            # =========================
            # METRICS
            # =========================
            metrics = calculate_metrics(df, required)

            # =========================
            # PUSH
            # =========================
            push_forecast(forecast_hours, forecast_days, metrics)

            print("✅ Updated")
            print("Hours :", forecast_hours)
            print("Days  :", forecast_days)
            print("Metrics:", metrics)

        except Exception as e:
            print("❌ Error:", e)

        time.sleep(SLEEP_INTERVAL)

# =========================
# RUN
# =========================
if __name__ == "__main__":
    run()