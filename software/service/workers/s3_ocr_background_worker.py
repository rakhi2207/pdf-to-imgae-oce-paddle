import io
import json
import boto3
import logging

class S3Client:
    def __init__(self):
        self.bucket_name = "pr-proofread-ocr-engine-model-dev"
        self.client = boto3.client('s3', region_name="us-west-2")
        self.logger = logging.getLogger(__name__)

    def upload_file(self, file_key: str, data: bytes):
        try:
            text_buffer = io.BytesIO(data)
            self.client.upload_fileobj(text_buffer, self.bucket_name, file_key)
        except Exception as e:
            self.logger.error(f'Failed to upload {file_key} to S3: {e}')
            raise RuntimeError(
                f'Failed to upload {file_key.split("/")[-1]} to S3: {e}'
            ) from e
        
    def download_file(self, file_key: str) -> bytes | None:
        buffer = io.BytesIO()
        try:
            self.client.download_fileobj(self.bucket_name, file_key, buffer)
            buffer.seek(0)
            return buffer.read()
        except Exception as e:
            self.logger.error(f'Failed to download {file_key} from S3: {e}')
            return None