from pathlib import Path
from ultralytics import YOLO

print("============================================================")
print("Real YOLO offline detection test")
print("============================================================")

package_root = Path("/offline_pkg")

model_path = package_root / "05_MODELS" / "yolov8n.pt"
image_path = package_root / "06_TEST_IMAGES" / "bus.jpg"
output_dir = package_root / "04_TEST_LOGS" / "yolo_detection_result"

print("Model:", model_path)
print("Image:", image_path)
print("Output:", output_dir)

if not model_path.exists():
    raise FileNotFoundError(f"Model file not found: {model_path}")

if not image_path.exists():
    raise FileNotFoundError(f"Test image not found: {image_path}")

output_dir.mkdir(parents=True, exist_ok=True)

model = YOLO(str(model_path))

results = model.predict(
    source=str(image_path),
    save=True,
    project=str(output_dir),
    name="bus_test",
    exist_ok=True,
    conf=0.25,
    verbose=True
)

print("")
print("Detection finished.")

for result in results:
    print("Detected boxes:", len(result.boxes))

    for box in result.boxes:
        cls_id = int(box.cls[0])
        conf = float(box.conf[0])
        name = model.names[cls_id]
        print(f"object={name}, confidence={conf:.3f}")

print("")
print("Result image folder:")
print(output_dir / "bus_test")
print("============================================================")