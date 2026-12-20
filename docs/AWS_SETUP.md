# Andaaz Se — AWS Setup & Deployment Guide

This document describes the AWS resources, IAM permissions, environment variables, and verification steps required to run the **Andaaz Se** backend against a real AWS account.

> **Important:** The backend never creates AWS resources automatically (except optional CloudWatch log streams if `ENABLE_CLOUDWATCH_LOGGING=true`) and never hardcodes Bedrock model IDs. Provision the resources below in your target `AWS_REGION` (default `ap-south-1`).

---

## 1. Required AWS Resources

### A. Amazon S3 Buckets (Private)
1. **Recordings Bucket** (`S3_BUCKET_NAME`, e.g., `andaaz-se-recordings`)
   - **Block Public Access**: **All 4 settings ON** (bucket must remain strictly private).
   - **Default Encryption**: SSE-S3 (`AES256`) or SSE-KMS.
   - **CORS Policy** (required for browser presigned PUT uploads):
     ```json
     [
       {
         "AllowedHeaders": ["*"],
         "AllowedMethods": ["PUT", "GET", "HEAD"],
         "AllowedOrigins": ["http://localhost:5173"],
         "ExposeHeaders": ["ETag"],
         "MaxAgeSeconds": 3000
       }
     ]
     ```
2. **Transcribe Output Bucket** (`TRANSCRIBE_OUTPUT_BUCKET`, e.g., `andaaz-se-transcripts`)
   - May be a separate private bucket or the same bucket as `S3_BUCKET_NAME`.
   - **Block Public Access**: **All 4 settings ON**.

### B. Amazon DynamoDB Table
- **Table Name**: `DYNAMODB_TABLE_NAME` (e.g., `andaaz_se_recipes`)
- **Primary Key**: `recipe_id` (String, Partition Key)
- **Global Secondary Index (GSI)**: `user_id-created_at-index`
  - Partition Key: `user_id` (String)
  - Sort Key: `created_at` (String, ISO-8601 UTC)
  - Projection: `ALL`
- **Billing Mode**: `PAY_PER_REQUEST` (On-Demand)

### C. Amazon Bedrock Model Access
- Ensure your chosen multimodal (text + image) model is enabled in **Amazon Bedrock -> Model access** in your configured `AWS_REGION`.
- Set `BEDROCK_MODEL_ID` in `.env` (for example, an active Claude or Nova vision-capable model ID available in your region).
- On startup / first invocation, `BedrockService.verify_model_availability()` calls `bedrock:GetFoundationModel` to confirm the model is `ACTIVE` and supports `IMAGE` input.

### D. Amazon CloudWatch Logs (Optional)
- **Log Group**: `CLOUDWATCH_LOG_GROUP` (default `/andaaz-se/backend`)
- **Log Stream**: `CLOUDWATCH_LOG_STREAM` (default `api`)
- Enable by setting `ENABLE_CLOUDWATCH_LOGGING=true`.
- Sensitive fields (`upload_url`, `download_url`, presigned signatures, `transcript_text`, credentials) are automatically redacted before emission.

---

## 2. Minimum IAM Permissions Policy

Attach the following least-privilege IAM policy to your backend execution role (ECS Task Role / EC2 Instance Profile / Lambda Role / local IAM user):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "S3RecordingsAndArtifacts",
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:HeadObject",
        "s3:AbortMultipartUpload",
        "s3:ListMultipartUploadParts"
      ],
      "Resource": [
        "arn:aws:s3:::andaaz-se-recordings/*",
        "arn:aws:s3:::andaaz-se-transcripts/*"
      ]
    },
    {
      "Sid": "DynamoDBRecipes",
      "Effect": "Allow",
      "Action": [
        "dynamodb:PutItem",
        "dynamodb:GetItem",
        "dynamodb:UpdateItem",
        "dynamodb:DeleteItem",
        "dynamodb:Query",
        "dynamodb:Scan"
      ],
      "Resource": [
        "arn:aws:dynamodb:ap-south-1:*:table/andaaz_se_recipes",
        "arn:aws:dynamodb:ap-south-1:*:table/andaaz_se_recipes/index/user_id-created_at-index"
      ]
    },
    {
      "Sid": "TranscribeJobs",
      "Effect": "Allow",
      "Action": [
        "transcribe:StartTranscriptionJob",
        "transcribe:GetTranscriptionJob",
        "transcribe:ListTranscriptionJobs"
      ],
      "Resource": "*"
    },
    {
      "Sid": "BedrockConverseAndModelCheck",
      "Effect": "Allow",
      "Action": [
        "bedrock:GetFoundationModel",
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream"
      ],
      "Resource": "*"
    },
    {
      "Sid": "CloudWatchLogging",
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:ap-south-1:*:log-group:/andaaz-se/backend:*"
    }
  ]
}
```

---

## 3. Environment Variables (`Backend/.env`)

Copy `Backend/.env.example` to `Backend/.env` and set:

| Variable | Description | Example |
|---|---|---|
| `AWS_REGION` | Target AWS region | `ap-south-1` |
| `S3_BUCKET_NAME` | Private S3 bucket for recordings | `andaaz-se-recordings` |
| `TRANSCRIBE_OUTPUT_BUCKET` | Private S3 bucket for Transcribe JSON | `andaaz-se-transcripts` |
| `DYNAMODB_TABLE_NAME` | DynamoDB table name | `andaaz_se_recipes` |
| `DYNAMODB_USER_INDEX_NAME` | GSI for user recipe queries | `user_id-created_at-index` |
| `BEDROCK_MODEL_ID` | Image-capable Bedrock model ID | *(set per region)* |
| `MAX_UPLOAD_SIZE_MB` | Maximum upload size in MB | `500` |
| `FIREBASE_PROJECT_ID` | Firebase project ID for Google Sign-In verification | `your-firebase-project-id` |
| `FIREBASE_CREDENTIALS_PATH` | Path to Firebase service account JSON | `./serviceAccountKey.json` |
| `TRANSCRIBE_BACKEND` | `whisper` (local EC2) or `aws` (Amazon Transcribe) | `whisper` |
| `WHISPER_MODEL_SIZE` | `faster-whisper` model size | `base` |
| `WHISPER_DEVICE` | Inference device (`cpu` or `cuda`) | `cpu` |
| `WHISPER_COMPUTE_TYPE` | Quantization/precision (`int8`, `float16`, `float32`) | `int8` |
| `ENABLE_CLOUDWATCH_LOGGING` | Ship JSON logs to CloudWatch | `false` / `true` |

---

## 4. EC2 Ubuntu Deployment Guide (Local `faster-whisper`)

1. **Activate your existing Python virtual environment & install dependencies**
   ```bash
   cd ~/AWS-Winter-Hack
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configure `Backend/.env`**
   ```bash
   cp Backend/.env.example Backend/.env
   # Edit Backend/.env with your S3_BUCKET_NAME, TRANSCRIBE_OUTPUT_BUCKET,
   # AWS_REGION, DYNAMODB_*, BEDROCK_MODEL_ID, FIREBASE_*, and:
   # TRANSCRIBE_BACKEND=whisper
   # WHISPER_MODEL_SIZE=base
   # WHISPER_DEVICE=cpu
   # WHISPER_COMPUTE_TYPE=int8
   ```
   *(Ensure your EC2 instance has an attached IAM Role with `s3:GetObject`, `s3:PutObject`, `s3:HeadObject`, DynamoDB, and Bedrock permissions—no static AWS keys needed in `.env`.)*

3. **Verify FFmpeg and `faster-whisper`**
   ```bash
   ffmpeg -version
   python -c "from faster_whisper import WhisperModel; m = WhisperModel('base', device='cpu', compute_type='int8'); print('faster-whisper ready')"
   ```

4. **Start FastAPI with Uvicorn**
   ```bash
   cd Backend
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

5. **Test the Health Endpoint**
   ```bash
   curl -s http://localhost:8000/health
   ```

6. **Test the Video/Audio Transcription Workflow**
   - Sign in on the Frontend via Google to obtain a Firebase ID token, or run a quick S3 + `WhisperTranscribeService` smoke check inside `Backend/`:
     ```bash
     python -c "from app.api.dependencies import get_transcribe_service; from app.core.config import get_settings; print(type(get_transcribe_service(get_settings())).__name__)"
     ```
     *(Should print `WhisperTranscribeService`.)*

7. **Monitor Application Logs**
   - Structured JSON logs stream to `stdout` (or `journalctl -u <service> -f` if running under `systemd`), and to CloudWatch Logs (`/andaaz-se/backend`) when `ENABLE_CLOUDWATCH_LOGGING=true`.

---

## 5. Running Tests

### Isolated Unit Tests (Mocked AWS Clients)
```bash
cd Backend
python -m pytest -v
```

### Real AWS Integration Tests
Ensure AWS credentials (`AWS_PROFILE` or IAM role) and `.env` are configured, then run explicitly:
```bash
cd Backend
RUN_AWS_INTEGRATION_TESTS=1 python -m pytest -v -m aws_integration
```
