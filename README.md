# Serverless Image Resizer 

An automatic image resizing pipeline built on AWS Lambda and S3. When an image is uploaded to a bucket's `uploads/` folder, a Lambda function automatically resizes it and saves the result to `resized/` in the same bucket.

A single S3 bucket is used with two prefixes (`uploads/` and `resized/`) instead of two separate buckets. The Lambda trigger is scoped to the `uploads/` prefix only, which both simplifies the setup and prevents the function from triggering itself when it writes the resized output back to the same bucket.

## AWS Services Used

- **Amazon S3** — stores both original and resized images
- **AWS Lambda** (Python) — performs the resize operation
- **Lambda Layers** — packages the Pillow (PIL) image library, since it isn't included in the base Lambda runtime
- **IAM** — grants Lambda permission to read/write S3 and write CloudWatch logs

## How It Works

1. An image is uploaded to `s3://<bucket>/uploads/<filename>`
2. S3 sends an event notification to the Lambda function
3. Lambda:
   - Downloads the original image into memory
   - Resizes it to a fixed width (300px), preserving aspect ratio
   - Converts RGBA→RGB when needed (JPEG doesn't support transparency)
   - Uploads the resized image to `s3://<bucket>/resized/<filename>`
4. The function includes a defensive check for malformed/non-S3 events, so it fails clearly rather than throwing an unhandled `KeyError` if invoked incorrectly (e.g. via the Lambda console's default test event)

## Setup

1. Create an S3 bucket with two folders: `uploads/` and `resized/`
2. Create an IAM role for Lambda with S3 read/write and CloudWatch Logs permissions
3. Build the Pillow layer for your Lambda's Python runtime version:
   ```bash
   pip install pillow --target ./python --platform manylinux2014_x86_64 --only-binary=:all: --python-version <your-runtime-version>
   zip -r pillow-layer.zip python
   ```
4. Upload the layer in the Lambda console and attach it to the function
5. Deploy `lambda/lambda_function.py` as the function code
6. Set memory to 512 MB and timeout to 30 seconds
7. Add an S3 trigger: event type "All object create events," prefix `uploads/`

## Lessons Learned / Gotchas

- **Lambda layers are Python-version-specific.** A layer built for Python 3.12 will silently fail with `No module named 'PIL'` on a Python 3.14 function, even though it's attached — the layer must be rebuilt for the exact runtime version in use.
- **S3 prefix filters are exact-match.** A folder created with a trailing space (e.g. `uploads ` instead of `uploads`) results in object keys that don't match a trigger's `uploads/` prefix, so the trigger silently never fires — no error, just nothing happens. Always verify exact key names with `aws s3 ls` rather than relying on the console folder view alone.
- **Default Lambda test events aren't S3 events.** Testing via the console's default "Hello World" template produces a `KeyError: 'Records'`, since that key only exists in real S3-triggered event payloads.
