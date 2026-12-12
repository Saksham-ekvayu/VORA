# collectors/aws_collector.py

import boto3
from vora_shared.config import get_expected_bucket_owner


def fetch_s3_files(bucket_name, prefix="", expected_bucket_owner=None):
    s3 = boto3.client("s3")
    expected_owner = get_expected_bucket_owner(expected_bucket_owner)

    paginator = s3.get_paginator("list_objects_v2")
    pages = paginator.paginate(
        Bucket=bucket_name,
        Prefix=prefix,
        ExpectedBucketOwner=expected_owner,
    )

    files = []

    for page in pages:
        for obj in page.get("Contents", []):
            files.append(
                {
                    "source": "aws",
                    "file_name": obj["Key"].split("/")[-1],
                    "file_path": f"s3://{bucket_name}/{obj['Key']}",
                    "expected_bucket_owner": expected_owner,
                    "type": "file",
                }
            )

    return files


# all le
