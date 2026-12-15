from ultralytics import YOLO

# Model YOLO11m-OBB hasil fine-tuning. Hasil deteksi dibaca dari results[0].obb.
MODEL_PATH = 'models/runs/fine-tuning/finetune_obb_v4/weights/best.pt'
model = YOLO(MODEL_PATH)
