import cv2
from ultralytics import YOLO

model = YOLO('models/runs/fine-tuning/finetune_obb_v4/weights/best.pt')

# Warna per kelas
COLORS = {
    'pothole': (0, 0, 255),   # Merah
    'crack':   (0, 255, 255), # Kuning
}

cap = cv2.VideoCapture(0)

while True:
    ret, frame = cap.read()
    if not ret:
        break

    results = model(frame, conf=0.5)
    annotated_frame = results[0].plot()

    # Hitung jumlah deteksi per kelas
    counts = {'pothole': 0, 'crack': 0}
    if results[0].obb is not None:
        for box in results[0].obb:
            label = model.names[int(box.cls[0])]
            if label in counts:
                counts[label] += 1

    # Tampilkan counter di pojok kiri atas
    y = 30
    for label, count in counts.items():
        color = COLORS.get(label, (255, 255, 255))
        cv2.putText(annotated_frame, f"{label}: {count}",
                    (10, y), cv2.FONT_HERSHEY_SIMPLEX,
                    0.8, color, 2)
        y += 30

    cv2.imshow("Road Damage Detection", annotated_frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()