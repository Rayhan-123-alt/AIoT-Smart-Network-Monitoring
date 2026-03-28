from firebase_config import db

def clean_database():
    try:
        # 🔥 hapus semua data di node network_monitoring
        db.child("network_monitoring").remove()

        print("✅ Semua data berhasil dihapus dari Firebase!")

    except Exception as e:
        print("❌ Error saat menghapus data:", e)


if __name__ == "__main__":
    confirm = input("Yakin mau hapus SEMUA data? (y/n): ")

    if confirm.lower() == 'y':
        clean_database()
    else:
        print("❌ Dibatalkan")