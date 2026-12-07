from pathlib import Path
from PIL import Image, ImageOps

FILES = [
    "car-damage.jpg",
    "scratch-reference.jpg",
    "car-no-damage.jpg",
]

images_dir = Path("images")

for filename in FILES:
    source = images_dir / filename
    destination = images_dir / filename.replace(".jpg", "-ready.jpg")

    with Image.open(source) as original:
        photo = ImageOps.exif_transpose(original)
        photo.thumbnail((1568, 1568))

        if min(photo.size) < 280:
            raise ValueError(
                f"{filename}: image is too small after preparation."
            )

        photo.convert("RGB").save(
            destination,
            format="JPEG",
            quality=90,
        )

    print(f"Prepared: {destination}")
