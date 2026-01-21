import io
import json

import boto3

from config.settings import settings
from dependencies.logger import logger


class S3Client:
    def __init__(self):
        self.bucket_name = settings.bucket_name
        self.client = boto3.client('s3', region_name=settings.region_name)

    def download_file(self, file_key: str) -> bytes | None:
        buffer = io.BytesIO()
        try:
            self.client.download_fileobj(self.bucket_name, file_key, buffer)
            buffer.seek(0)
            return buffer.read()
        except Exception as e:
            logger.error(f'Failed to download {file_key} from S3: {e}')
            return None

    def download_json(self, file_key: str):
        file_content = self.download_file(file_key)
        if file_content is None:
            raise FileNotFoundError(f'File not found in S3: {file_key}')
        return json.loads(file_content)

    def upload_file(self, file_key: str, data: bytes):
        try:
            text_buffer = io.BytesIO(data)
            self.client.upload_fileobj(text_buffer, self.bucket_name, file_key)
        except Exception as e:
            raise RuntimeError(
                f'Failed to upload {file_key.split("/")[-1]} to S3: {e}'
            ) from e

    def upload_json(self, file_key: str, data: object):
        json_data = json.dumps(data, indent=4, ensure_ascii=False).encode('utf-8')
        self.upload_file(file_key, json_data)

    def list_files(self, dir: str) -> list[str]:
        if not dir.endswith('/'):
            dir += '/'

        file_list: list[str] = []
        response = self.client.list_objects_v2(Bucket=self.bucket_name, Prefix=dir)

        if 'Contents' in response:
            for obj in response['Contents']:
                file_list.append(obj['Key'])

        return file_list

    def file_exists(self, s3_key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket_name, Key=s3_key)
            return True
        except self.client.exceptions.ClientError:
            return False
