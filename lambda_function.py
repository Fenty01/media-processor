import boto3
import os
import io
import subprocess
import tempfile
from PIL import Image

s3 = boto3.client("s3")

DEST_BUCKET = os.environ.get("DEST_BUCKET", "my-processed-files-bucket")

IMAGE_SIZES = {
    "large":     (1200, 1200),
    "medium":    (800, 800),
    "thumbnail": (200, 200),
}

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


def lambda_handler(event, context):
    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        key    = record["s3"]["object"]["key"]
        ext    = os.path.splitext(key)[1].lower()

        print(f"Processing: s3://{bucket}/{key}")

        if ext in IMAGE_EXTS:
            process_image(bucket, key, ext)
        elif ext in VIDEO_EXTS:
            process_video(bucket, key, ext)
        else:
            print(f"Unsupported file type: {ext}. Skipping.")

    return {"statusCode": 200, "body": "Done"}


def process_image(bucket, key, ext):
    # Download the image from S3 into memory
    response = s3.get_object(Bucket=bucket, Key=key)
    img_data = response["Body"].read()
    image    = Image.open(io.BytesIO(img_data))

    # Convert to RGB so JPEG saving works on all image types
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")

    base_name = os.path.splitext(os.path.basename(key))[0]

    for size_name, dimensions in IMAGE_SIZES.items():
        resized = image.copy()
        resized.thumbnail(dimensions, Image.LANCZOS)

        buffer = io.BytesIO()
        save_format = "JPEG" if ext in (".jpg", ".jpeg") else "PNG"
        resized.save(buffer, format=save_format, quality=85, optimize=True)
        buffer.seek(0)

        dest_key = f"images/{size_name}/{base_name}.{'jpg' if save_format == 'JPEG' else 'png'}"
        s3.put_object(
            Bucket=DEST_BUCKET,
            Key=dest_key,
            Body=buffer,
            ContentType=f"image/{'jpeg' if save_format == 'JPEG' else 'png'}",
        )
        print(f"Uploaded {size_name}: s3://{DEST_BUCKET}/{dest_key}")


def process_video(bucket, key, ext):
    with tempfile.TemporaryDirectory() as tmp:
        input_path  = os.path.join(tmp, "input" + ext)
        output_path = os.path.join(tmp, "output.mp4")
        thumb_path  = os.path.join(tmp, "thumb.jpg")

        # Download video to temp folder
        s3.download_file(bucket, key, input_path)

        # Transcode to H.264 MP4 at max 720p
        subprocess.run([
            "ffmpeg", "-y",
            "-i", input_path,
            "-vf", "scale='min(1280,iw)':'min(720,ih)':force_original_aspect_ratio=decrease",
            "-c:v", "libx264",
            "-crf", "23",
            "-preset", "fast",
            "-c:a", "aac",
            "-b:a", "128k",
            output_path,
        ], check=True, capture_output=True)

        # Extract thumbnail at 3-second mark
        subprocess.run([
            "ffmpeg", "-y",
            "-ss", "3",
            "-i", input_path,
            "-vframes", "1",
            "-q:v", "2",
            thumb_path,
        ], check=True, capture_output=True)

        base_name = os.path.splitext(os.path.basename(key))[0]

        # Upload transcoded video
        video_key = f"videos/transcoded/{base_name}.mp4"
        s3.upload_file(output_path, DEST_BUCKET, video_key,
                       ExtraArgs={"ContentType": "video/mp4"})
        print(f"Uploaded video: s3://{DEST_BUCKET}/{video_key}")

        # Upload thumbnail
        thumb_key = f"videos/thumbnails/{base_name}.jpg"
        s3.upload_file(thumb_path, DEST_BUCKET, thumb_key,
                       ExtraArgs={"ContentType": "image/jpeg"})
        print(f"Uploaded thumbnail: s3://{DEST_BUCKET}/{thumb_key}")
