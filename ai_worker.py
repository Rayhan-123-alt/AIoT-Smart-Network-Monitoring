import time
import os
import joblib
import pandas as pd
from firebase_config import db
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

# ==============================
# CONFIG
# ==============================
SLEEP_INTERVAL = 1
TRAIN_WINDOW = 300
RETRAIN_INTERVAL = 60
CLEAN_INTERVAL = 30
MAX_DATA = 800

MODEL_PATH = "model.pkl"
SCALER_PATH = "scaler.pkl"

last_train_time = 0
last_clean_time = 0

model = None
scaler = None
model_ready = False

# ==============================
# FUNCTION: CLASSIFY AI + RULE
# ==============================
def classify(pred, score, data):
    # 1. HARD anomaly
    if pred == -1:
        return "CRITICAL"

    # 2. SCORE ZONE (lebih smooth)
    if score < -0.02:
        return "CRITICAL"
    elif score < 0.02:
        return "WARNING"

    return "NORMAL"

# ==============================
# INIT MODEL
# ==============================
def init_model():
    return IsolationForest(
        contamination=0.2,
        random_state=42
    )

# ==============================
# LOAD MODEL + SCALER
# ==============================
def load_model():
    global model, scaler, model_ready

    if os.path.exists(MODEL_PATH) and os.path.exists(SCALER_PATH):
        try:
            model = joblib.load(MODEL_PATH)
            scaler = joblib.load(SCALER_PATH)
            model_ready = True
            print("📦 Model & Scaler loaded")
        except:
            print("⚠️ Failed to load, creating new ones")
            model = init_model()
            scaler = StandardScaler()
    else:
        print("🆕 No saved model, creating new one")
        model = init_model()
        scaler = StandardScaler()

# ==============================
# SAVE MODEL + SCALER
# ==============================
def save_model():
    try:
        joblib.dump(model, MODEL_PATH)
        joblib.dump(scaler, SCALER_PATH)
        print("💾 Model & Scaler saved")
    except Exception as e:
        print("❌ Failed to save model:", e)

# ==============================
# MAIN AI WORKER
# ==============================
def run_ai():
    global model, scaler, last_train_time, last_clean_time, model_ready

    print("🚀 AI Worker started...")
    load_model()

    while True:
        try:
            data = db.child("network_monitoring").get().val()

            if not data:
                print("⏳ Waiting data...")
                time.sleep(SLEEP_INTERVAL)
                continue

            df = pd.DataFrame.from_dict(data, orient='index')

            required_cols = ['delay', 'packet_loss', 'rx_power']
            if not all(col in df.columns for col in required_cols):
                print("⚠️ Data belum lengkap")
                time.sleep(SLEEP_INTERVAL)
                continue

            df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
            df = df.sort_values(by="timestamp")

            now = time.time()

            # ==============================
            # RETRAIN MODEL
            # ==============================
            if (now - last_train_time) > RETRAIN_INTERVAL:
                df_ref = df.tail(TRAIN_WINDOW)
                df_ref = df_ref.dropna(subset=required_cols)

                if len(df_ref) >= 50:
                    scaler.fit(df_ref[required_cols])
                    scaled_data = scaler.transform(df_ref[required_cols])

                    model.fit(scaled_data)

                    last_train_time = now
                    model_ready = True
                    save_model()

                    print(f"🧠 Model retrained with {len(df_ref)} data")
                else:
                    print("⏳ Data training belum cukup...")

            # ==============================
            # FILTER DATA BARU
            # ==============================
            if 'anomaly' in df.columns:
                df_new = df[df['anomaly'].isna()]
            else:
                df_new = df.copy()

            if len(df_new) == 0:
                time.sleep(SLEEP_INTERVAL)
                continue

            # ==============================
            # PREDICT
            # ==============================
            if model_ready:
                df_new_clean = df_new.dropna(subset=required_cols)

                if len(df_new_clean) > 0:
                    scaled_new = scaler.transform(df_new_clean[required_cols])

                    preds = model.predict(scaled_new)
                    scores = model.decision_function(scaled_new)

                    for key, pred, score in zip(df_new_clean.index, preds, scores):
                        safe_score = float(score) if score is not None else 0.0

                        label = classify(pred, safe_score, df_new_clean.loc[key])

                        if label not in ["NORMAL", "WARNING", "CRITICAL"]:
                            label = "NORMAL"

                        result = {
                            "anomaly": int(pred),
                            "is_anomaly": True if pred == -1 else False,
                            "ai_score": safe_score,
                            "prediction_ai": label
                        }

                        db.child("network_monitoring").child(key).update(result)

                        print(f"✅ Updated {key} | pred={pred} | score={round(score,3)} | label={result['prediction_ai']}")
            else:
                print("⏳ Model belum siap, menunggu training...")

            # ==============================
            # CLEAN OLD DATA
            # ==============================
            if (now - last_clean_time) > CLEAN_INTERVAL:
                if len(df) > MAX_DATA:
                    df_sorted = df.sort_values(by="timestamp")
                    keys_to_delete = df_sorted.head(len(df) - MAX_DATA).index

                    for key_del in keys_to_delete:
                        db.child("network_monitoring").child(key_del).remove()

                    print(f"🧹 Deleted {len(keys_to_delete)} old data")

                last_clean_time = now

        except Exception as e:
            print("❌ Error:", e)

        time.sleep(SLEEP_INTERVAL)

# ==============================
# RUN
# ==============================
if __name__ == "__main__":
    run_ai()