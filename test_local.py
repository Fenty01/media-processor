import io
import os
from PIL import Image

IMAGE_SIZES = {
    "large":     (1200, 1200),
    "medium":    (800, 800),
    "thumbnail": (200, 200),
}

def test_image_processing(image_path):
    print(f"Opening: {image_path}")
    
    with open(image_path, "rb") as f:
        img_data = f.read()

    image = Image.open(io.BytesIO(img_data))
    print(f"Original size: {image.size}")
    print(f"Mode: {image.mode}")

    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")

    base_name = os.path.splitext(os.path.basename(image_path))[0]

    os.makedirs("test_output", exist_ok=True)

    for size_name, dimensions in IMAGE_SIZES.items():
        resized = image.copy()
        resized.thumbnail(dimensions, Image.LANCZOS)

        output_path = f"test_output/{base_name}_{size_name}.jpg"
        resized.save(output_path, format="JPEG", quality=85, optimize=True)
        print(f"Saved {size_name}: {output_path} -> {resized.size}")

    print("\nImage processing test PASSED!")

test_image_processing("test-image.jpg")
