"""Keep files in an S3 storage. Robots send them there directly, in parts, with signed links."""

from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from reprise.server.settings import Settings


class Store:
    def __init__(self, settings: Settings) -> None:
        self._bucket = settings.bucket
        self._seconds = settings.link_seconds
        self._inside = _client(settings, settings.store)
        self._outside = _client(settings, settings.store_public)

    def prepare(self) -> None:
        try:
            self._inside.create_bucket(Bucket=self._bucket)
        except ClientError as error:
            if _code(error) not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
                raise

    def ready(self) -> None:
        self._inside.head_bucket(Bucket=self._bucket)

    def begin(self, key: str) -> str:
        return str(self._inside.create_multipart_upload(Bucket=self._bucket, Key=key)["UploadId"])

    def parts(self, key: str, upload: str) -> dict[int, tuple[str, int]] | None:
        """Return the mark and the size of each part that arrived. None: this upload has ended."""
        found: dict[int, tuple[str, int]] = {}
        try:
            for page in self._inside.get_paginator("list_parts").paginate(
                Bucket=self._bucket, Key=key, UploadId=upload
            ):
                for part in page.get("Parts", []):
                    found[part["PartNumber"]] = (part["ETag"], part["Size"])
        except ClientError as error:
            if _code(error) == "NoSuchUpload":
                return None
            raise
        return found

    def part_link(self, key: str, upload: str, number: int) -> str:
        values = {"Bucket": self._bucket, "Key": key, "UploadId": upload, "PartNumber": number}
        return str(self._outside.generate_presigned_url("upload_part", values, self._seconds))

    def join(self, key: str, upload: str, parts: dict[int, tuple[str, int]]) -> None:
        marks = [{"PartNumber": number, "ETag": mark} for number, (mark, _) in sorted(parts.items())]
        self._inside.complete_multipart_upload(
            Bucket=self._bucket, Key=key, UploadId=upload, MultipartUpload={"Parts": marks}
        )

    def drop(self, key: str, upload: str) -> None:
        try:
            self._inside.abort_multipart_upload(Bucket=self._bucket, Key=key, UploadId=upload)
        except ClientError as error:
            if _code(error) != "NoSuchUpload":
                raise

    def exists(self, key: str) -> bool:
        try:
            self._inside.head_object(Bucket=self._bucket, Key=key)
        except ClientError as error:
            if _code(error) in ("404", "NoSuchKey", "NotFound"):
                return False
            raise
        return True

    def fetch(self, key: str, file: Path) -> None:
        self._inside.download_file(self._bucket, key, str(file))

    def save(self, key: str, file: Path) -> None:
        self._inside.upload_file(str(file), self._bucket, key)

    def delete(self, key: str) -> None:
        self._inside.delete_object(Bucket=self._bucket, Key=key)

    def link(self, key: str, name: str) -> str:
        values = {
            "Bucket": self._bucket,
            "Key": key,
            "ResponseContentDisposition": f'attachment; filename="{name}.mcap"',
        }
        return str(self._outside.generate_presigned_url("get_object", values, self._seconds))


def _client(settings: Settings, address: str) -> Any:
    return boto3.client(
        "s3",
        endpoint_url=address,
        aws_access_key_id=settings.store_key,
        aws_secret_access_key=settings.store_secret,
        region_name="us-east-1",
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            connect_timeout=5,
            read_timeout=60,
            retries={"max_attempts": 3},
            # Newer checksums are not part of a signed link, and not all S3 servers know them.
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


def _code(error: ClientError) -> str:
    return str(error.response.get("Error", {}).get("Code", ""))
