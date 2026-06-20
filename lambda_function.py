import boto3
import os
from PIL import Image
import io

s3_client = boto3.client('s3')

# The width we want to resize all images to (height auto-scales to keep aspect ratio)
RESIZE_WIDTH = 300

def lambda_handler(event, context):
    # 0. Defensive check: make sure this was actually triggered by an S3 event.
    #    If you're testing via the Lambda console's "Test" button with a
    #    non-S3 event template, this will tell you clearly instead of crashing.
    if 'Records' not in event:
        print(f"Received an event with no 'Records' key. Full event: {event}")
        print("This usually means the function was invoked with a test event "
              "that isn't shaped like a real S3 trigger event. Use the 's3-put' "
              "test template, or better, upload a real file to the uploads/ folder in S3.")
        return {'status': 'error', 'message': "No 'Records' in event - not a valid S3 trigger event"}

    # 1. Get the bucket name and uploaded file's key (path) from the S3 event
    record = event['Records'][0]
    bucket_name = record['s3']['bucket']['name']
    source_key = record['s3']['object']['key']  # e.g. "uploads/photo.jpg"

    print(f"New file uploaded: {source_key} in bucket {bucket_name}")

    # 2. Safety check: only process files inside the 'uploads/' folder
    #    (this also prevents Lambda from accidentally triggering itself)
    if not source_key.startswith('uploads/'):
        print("File is not in uploads/ folder, skipping.")
        return {'status': 'skipped'}

    # 3. Skip non-image files (just in case someone uploads a random file)
    if not source_key.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
        print("File is not a supported image type, skipping.")
        return {'status': 'skipped - not an image'}

    # 4. Download the original image from S3 into memory
    response = s3_client.get_object(Bucket=bucket_name, Key=source_key)
    image_bytes = response['Body'].read()

    # 5. Open the image using Pillow
    image = Image.open(io.BytesIO(image_bytes))
    image_format = image.format  # e.g. 'JPEG', 'PNG'

    # 6. Calculate new height to maintain aspect ratio
    original_width, original_height = image.size
    aspect_ratio = original_height / original_width
    new_height = int(RESIZE_WIDTH * aspect_ratio)

    # 7. Resize the image
    resized_image = image.resize((RESIZE_WIDTH, new_height))

    # 8. Save the resized image into an in-memory buffer
    buffer = io.BytesIO()
    # Convert RGBA to RGB if saving as JPEG (JPEG doesn't support transparency)
    if image_format == 'JPEG' and resized_image.mode in ('RGBA', 'P'):
        resized_image = resized_image.convert('RGB')
    resized_image.save(buffer, format=image_format)
    buffer.seek(0)

    # 9. Build the destination key: replace 'uploads/' with 'resized/'
    filename = os.path.basename(source_key)  # just "photo.jpg", strips the folder
    destination_key = f"resized/{filename}"

    # 10. Upload the resized image back to S3 in the 'resized/' folder
    s3_client.put_object(
        Bucket=bucket_name,
        Key=destination_key,
        Body=buffer,
        ContentType=f'image/{image_format.lower()}' # type: ignore
    )

    print(f"Resized image saved to: {destination_key}")

    return {
        'status': 'success',
        'original': source_key,
        'resized': destination_key,
        'new_dimensions': f"{RESIZE_WIDTH}x{new_height}"
    }