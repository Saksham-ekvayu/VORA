import os

import boto3
from vora_shared.config import get_expected_bucket_owner

AWS_FOLDER = "aws_files"

os.makedirs(AWS_FOLDER, exist_ok=True)

s3 = boto3.client("s3")


def download_file(s3_path, expected_bucket_owner=None):

    if s3_path.startswith("s3://"):
        parts = s3_path.replace("s3://", "").split("/", 1)

        bucket = parts[0]
        key = parts[1]

        filename = os.path.basename(key)

        local_path = os.path.join(AWS_FOLDER, filename)

        expected_owner = get_expected_bucket_owner(expected_bucket_owner)
        s3.download_file(
            bucket,
            key,
            local_path,
            ExtraArgs={"ExpectedBucketOwner": expected_owner},
        )

        return local_path

    return s3_path
