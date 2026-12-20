import base64
import binascii
import math
from typing import Any, Optional
from uuid import uuid4

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings
from app.core.exceptions import FileValidationError, StorageServiceError
from app.core.logging import get_logger
from app.models.recipe import MultipartPartUrl, UploadUrlRequest, UploadUrlResponse

logger = get_logger(__name__)

_EXTENSION_MIME_MAP: dict[str, set[str]] = {
    "mp4": {"video/mp4"},
    "mov": {"video/quicktime"},
    "mp3": {"audio/mpeg", "audio/mp3"},
    "wav": {"audio/wav", "audio/x-wav", "audio/wave"},
}


def _matches_magic_bytes(header: bytes, ext: str) -> bool:
    """Inspect actual file header bytes to verify the true media container/format."""
    if ext == "mp4":
        return len(header) >= 8 and header[4:8] in {b"ftyp", b"moov", b"mdat", b"wide"}
    if ext == "mov":
        if len(header) < 8:
            return False
        if header[4:8] == b"ftyp":
            return len(header) >= 12 and header[8:12] in {b"qt  ", b"isom", b"mp42"}
        return header[4:8] in {b"moov", b"mdat", b"wide", b"free", b"skip"}
    if ext == "mp3":
        if len(header) < 2:
            return False
        if len(header) >= 3 and header[:3] == b"ID3":
            return True
        return header[0] == 0xFF and (header[1] & 0xE0) == 0xE0
    if ext == "wav":
        return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE"
    return False


class StorageService:
    """Handles file validation and secure S3 presigned upload URL generation."""

    def __init__(self, settings: Settings, s3_client: Optional[Any] = None) -> None:
        self._settings = settings
        self._s3_client = s3_client

    def _get_client(self) -> Any:
        if self._s3_client is None:
            self._s3_client = boto3.client(
                "s3",
                region_name=self._settings.aws_region,
                endpoint_url=f"https://s3.{self._settings.aws_region}.amazonaws.com",
                config=Config(
                    signature_version="s3v4",
                    s3={"addressing_style": "virtual"},
                ),
            )
        return self._s3_client

    def validate_upload_request(self, request: UploadUrlRequest) -> None:
        if request.file_size <= 0:
            raise FileValidationError("File size must be greater than zero bytes.")

        if request.file_size > self._settings.max_upload_size_bytes:
            raise FileValidationError(
                f"File size exceeds the maximum limit of {self._settings.max_upload_size_mb} MB."
            )

        ext = request.file_name.rsplit(".", 1)[-1].lower() if "." in request.file_name else ""
        if ext not in self._settings.allowed_file_extensions:
            allowed = ", ".join(e.upper() for e in self._settings.allowed_file_extensions)
            raise FileValidationError(
                f"Unsupported file format '.{ext or 'unknown'}'. Allowed formats: {allowed}."
            )

        normalized_mime = request.content_type.strip().lower()
        if normalized_mime not in self._settings.allowed_content_types:
            raise FileValidationError(
                f"Unsupported content type '{request.content_type}'."
            )

        expected_mimes = _EXTENSION_MIME_MAP.get(ext, set())
        if normalized_mime not in expected_mimes:
            raise FileValidationError(
                f"Content type '{request.content_type}' does not match '.{ext}' file extension."
            )

        try:
            header_bytes = base64.b64decode(request.file_header_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise FileValidationError("file_header_base64 must be valid base64 data.") from exc

        if not _matches_magic_bytes(header_bytes, ext):
            raise FileValidationError(
                f"Actual file content does not match a valid {ext.upper()} recording."
            )

    def verify_uploaded_object(self, s3_key: str) -> None:
        """Verify the uploaded S3 object exists, is within size limits, and has valid magic bytes."""
        ext = s3_key.rsplit(".", 1)[-1].lower() if "." in s3_key else ""
        if ext not in self._settings.allowed_file_extensions:
            raise FileValidationError(f"Unsupported S3 object extension '.{ext or 'unknown'}'.")

        client = self._get_client()
        try:
            head = client.head_object(Bucket=self._settings.s3_bucket_name, Key=s3_key)
            content_length = head.get("ContentLength", 0)
            if content_length <= 0:
                raise FileValidationError("Uploaded recording in storage is empty.")
            if content_length > self._settings.max_upload_size_bytes:
                raise FileValidationError(
                    f"Uploaded recording exceeds maximum limit of {self._settings.max_upload_size_mb} MB."
                )

            obj = client.get_object(
                Bucket=self._settings.s3_bucket_name,
                Key=s3_key,
                Range="bytes=0-31",
            )
            header_bytes = obj["Body"].read(32)
            if not _matches_magic_bytes(header_bytes, ext):
                raise FileValidationError(
                    f"Uploaded file content does not match a valid {ext.upper()} recording."
                )
        except FileValidationError:
            raise
        except (ClientError, BotoCoreError, KeyError) as exc:
            logger.exception("Failed to verify uploaded S3 object", extra={"s3_key": s3_key})
            raise StorageServiceError("Could not verify uploaded recording in storage.") from exc

    def create_presigned_upload(
        self,
        request: UploadUrlRequest,
        *,
        user_id: str,
    ) -> UploadUrlResponse:
        self.validate_upload_request(request)

        recipe_id = uuid4()
        s3_key = f"recordings/{user_id}/{recipe_id}/{request.file_name}"
        client = self._get_client()
        expires_in = self._settings.s3_presigned_url_expiry_seconds

        try:
            if request.file_size <= self._settings.multipart_threshold_bytes:
                upload_url = client.generate_presigned_url(
                    ClientMethod="put_object",
                    Params={
                        "Bucket": self._settings.s3_bucket_name,
                        "Key": s3_key,
                        "ContentType": request.content_type,
                    },
                    ExpiresIn=expires_in,
                )
                logger.info(
                    "Generated single presigned S3 upload URL",
                    extra={
                        "recipe_id": str(recipe_id),
                        "user_id": user_id,
                        "s3_key": s3_key,
                        "file_size": request.file_size,
                    },
                )
                return UploadUrlResponse(
                    recipe_id=recipe_id,
                    video_s3_key=s3_key,
                    upload_mode="single",
                    upload_url=upload_url,
                    expires_in_seconds=expires_in,
                )

            multipart = client.create_multipart_upload(
                Bucket=self._settings.s3_bucket_name,
                Key=s3_key,
                ContentType=request.content_type,
            )
            upload_id = multipart["UploadId"]
            part_size = self._settings.multipart_part_size_bytes
            total_parts = math.ceil(request.file_size / part_size)

            part_urls = [
                MultipartPartUrl(
                    part_number=part_number,
                    upload_url=client.generate_presigned_url(
                        ClientMethod="upload_part",
                        Params={
                            "Bucket": self._settings.s3_bucket_name,
                            "Key": s3_key,
                            "UploadId": upload_id,
                            "PartNumber": part_number,
                        },
                        ExpiresIn=expires_in,
                    ),
                )
                for part_number in range(1, total_parts + 1)
            ]

            logger.info(
                "Generated multipart S3 presigned upload URLs",
                extra={
                    "recipe_id": str(recipe_id),
                    "user_id": user_id,
                    "s3_key": s3_key,
                    "total_parts": total_parts,
                },
            )
            return UploadUrlResponse(
                recipe_id=recipe_id,
                video_s3_key=s3_key,
                upload_mode="multipart",
                upload_id=upload_id,
                part_urls=part_urls,
                part_size_bytes=part_size,
                expires_in_seconds=expires_in,
            )
        except (ClientError, BotoCoreError, KeyError) as exc:
            logger.exception("Failed to generate S3 presigned upload URL")
            raise StorageServiceError("Could not generate secure upload URL.") from exc

    def object_exists(self, s3_key: str, *, bucket: Optional[str] = None) -> bool:
        """Check if an object exists in the private S3 bucket."""
        target_bucket = bucket or self._settings.s3_bucket_name
        client = self._get_client()
        try:
            client.head_object(Bucket=target_bucket, Key=s3_key)
            return True
        except ClientError as exc:
            error_code = str(exc.response.get("Error", {}).get("Code", ""))
            status_code = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if error_code in {"404", "NoSuchKey", "NotFound"} or status_code == 404:
                return False
            logger.error(
                "AWS S3 head_object failed",
                extra={"s3_key": s3_key, "aws_error_code": error_code},
            )
            raise StorageServiceError("Failed to check S3 object existence.") from exc
        except BotoCoreError as exc:
            logger.error("AWS S3 connection error during head_object", extra={"s3_key": s3_key})
            raise StorageServiceError("Failed to check S3 object existence.") from exc

    def upload_artifact(
        self,
        s3_key: str,
        body: bytes | str,
        *,
        content_type: str = "application/json",
        bucket: Optional[str] = None,
    ) -> str:
        """Upload a processed artifact privately to S3 with server-side encryption."""
        target_bucket = bucket or self._settings.s3_bucket_name
        payload = body.encode("utf-8") if isinstance(body, str) else body
        client = self._get_client()
        try:
            client.put_object(
                Bucket=target_bucket,
                Key=s3_key,
                Body=payload,
                ContentType=content_type,
                ServerSideEncryption="AES256",
            )
            logger.info(
                "Uploaded processed artifact to private S3 bucket",
                extra={"s3_key": s3_key, "size_bytes": len(payload)},
            )
            return s3_key
        except (ClientError, BotoCoreError) as exc:
            logger.error("Failed to upload artifact to S3", extra={"s3_key": s3_key})
            raise StorageServiceError("Could not upload processed artifact to S3.") from exc

    def generate_download_url(
        self,
        s3_key: str,
        *,
        expires_in_seconds: Optional[int] = None,
        bucket: Optional[str] = None,
    ) -> str:
        """Generate a temporary presigned download URL for a private S3 object."""
        target_bucket = bucket or self._settings.s3_bucket_name
        ttl = expires_in_seconds or self._settings.s3_playback_url_expiry_seconds
        client = self._get_client()
        try:
            url = client.generate_presigned_url(
                ClientMethod="get_object",
                Params={"Bucket": target_bucket, "Key": s3_key},
                ExpiresIn=ttl,
            )
            logger.info(
                "Generated temporary S3 download URL",
                extra={"s3_key": s3_key, "expires_in_seconds": ttl},
            )
            return url
        except (ClientError, BotoCoreError) as exc:
            logger.error("Failed to generate S3 download URL", extra={"s3_key": s3_key})
            raise StorageServiceError("Could not generate temporary download URL.") from exc

    def delete_object(self, s3_key: str, *, bucket: Optional[str] = None) -> None:
        """Delete an object from the private S3 bucket."""
        target_bucket = bucket or self._settings.s3_bucket_name
        client = self._get_client()
        try:
            client.delete_object(Bucket=target_bucket, Key=s3_key)
            logger.info("Deleted object from private S3 bucket", extra={"s3_key": s3_key})
        except (ClientError, BotoCoreError) as exc:
            logger.error("Failed to delete S3 object", extra={"s3_key": s3_key})
            raise StorageServiceError("Could not delete recording from storage.") from exc

    def download_file(
        self,
        s3_key: str,
        destination_path: str,
        *,
        bucket: Optional[str] = None,
    ) -> str:
        """Download a private S3 object to a local file path."""
        target_bucket = bucket or self._settings.s3_bucket_name
        client = self._get_client()
        try:
            client.download_file(target_bucket, s3_key, destination_path)
            logger.info("Downloaded S3 object to local temp file", extra={"s3_key": s3_key})
            return destination_path
        except (ClientError, BotoCoreError) as exc:
            logger.error("Failed to download S3 object", extra={"s3_key": s3_key})
            raise StorageServiceError("Could not download recording from storage.") from exc
