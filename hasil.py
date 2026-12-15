# val_only.py
from ultralytics import YOLO

PROJECT_PATH = 'models/runs/fine-tuning/finetune_obb_v4/weights/best.pt'

# Load model terbaik yang sudah tersimpan
model = YOLO(PROJECT_PATH)

# Jalankan validasi
metrics = model.val(
    data='data.yaml',
    project=PROJECT_PATH,
    name='val_check',
    exist_ok=True,
)

print(f"\n--- Box (Deteksi) ---")
print(f"mAP50     : {metrics.box.map50:.3f}")
print(f"mAP50-95  : {metrics.box.map:.3f}")
print(f"Precision : {metrics.box.p.mean():.3f}")
print(f"Recall    : {metrics.box.r.mean():.3f}")

