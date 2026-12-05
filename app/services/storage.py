from __future__ import annotations

from botocore.exceptions import ClientError
import boto3

from app.core.config import settings


class S3ObjectStorage:
    def __init__(self) -> None:
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url or None,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
        )
        self.bucket = settings.s3_bucket

    def ensure_bucket(self) -> None:
        try:
            self.client.head_bucket(Bucket=self.bucket)
            return
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code not in {"404", "NoSuchBucket", "NotFound"}:
                raise
        if settings.s3_auto_create_bucket:
            self.client.create_bucket(Bucket=self.bucket)
        else:
            raise RuntimeError(f"Object storage bucket '{self.bucket}' does not exist")

    def put_bytes(self, key: str, content: bytes, content_type: str) -> None:
        request = {
            "Bucket": self.bucket,
            "Key": key,
            "Body": content,
            "ContentType": content_type,
        }
        if not settings.s3_endpoint_url:
            request["ServerSideEncryption"] = "AES256"
        self.client.put_object(**request)

    def get_bytes(self, key: str) -> bytes:
        response = self.client.get_object(Bucket=self.bucket, Key=key)
        return response["Body"].read()

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)


_storage: S3ObjectStorage | None = None


def get_storage() -> S3ObjectStorage:
    global _storage
    if _storage is None:
        _storage = S3ObjectStorage()
    return _storage
