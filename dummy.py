import time
import random
from datetime import datetime
from firebase_config import db  # 🔥 Firebase

# =========================
# GLOBAL STATE (BIAR ADA TREND)
# =========================
base_delay = 20.0

# =========================
# GENERATE REALISTIC DATA
# =========================
def generate_data():
    global base_delay

    # =========================
    # 1. TREND + NOISE
    # =========================
    noise = random.uniform(-2, 2)

    # spike (gangguan mendadak)
    spike_chance = random.random()

    if spike_chance < 0.05:
        spike = random.uniform(20, 40)  # gangguan besar
    elif spike_chance < 0.15:
        spike = random.uniform(10, 20)  # gangguan sedang
    else:
        spike = 0

    # decay (balik normal perlahan)
    decay = -random.uniform(1, 3) if base_delay > 40 else 0

    base_delay = base_delay + noise + spike + decay

    # clamp biar realistis
    base_delay = max(5, min(base_delay, 120))

    delay = round(base_delay, 2)

    # =========================
    # 2. KORELASI REAL NETWORK
    # =========================
    # packet loss naik kalau delay naik
    packet_loss = delay / 25 + random.uniform(0, 1)
    packet_loss = round(max(0, min(packet_loss, 5)), 2)

    # rx power makin jelek kalau delay tinggi
    rx_power = -20 - (delay / 12) + random.uniform(-1, 1)
    rx_power = round(max(-30, min(rx_power, -15)), 2)

    # tx power relatif stabil
    tx_power = round(random.uniform(1, 5), 2)

    # =========================
    # 3. STATUS LOGIC (TETAP SAMA STRUKTUR)
    # =========================
    if delay < 40 and packet_loss < 2 and rx_power > -25:
        status = "NORMAL"
    elif delay < 80 and packet_loss < 4:
        status = "WARNING"
    else:
        status = "CRITICAL"

    # =========================
    # 4. RETURN (FORMAT IDENTIK)
    # =========================
    return {
        "timestamp": datetime.utcnow().isoformat(),
        "delay": float(delay),
        "packet_loss": float(packet_loss),
        "rx_power": float(rx_power),
        "tx_power": float(tx_power),
        "status": status
    }


# =========================
# MAIN LOOP
# =========================
def main():
    print("🚀 Sending realistic data to Firebase...\n")

    while True:
        try:
            data = generate_data()

            # 🔥 kirim ke Firebase (struktur tetap sama)
            db.child("network_monitoring").push(data)

            print("Sent:", data)

        except Exception as e:
            print("❌ Error sending data:", e)

        time.sleep(3)


# =========================
# RUN
# =========================
if __name__ == "__main__":
    main()