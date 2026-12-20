import os

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

s3 = boto3.client("s3", config=Config(connect_timeout=2, read_timeout=4,
                  retries={"mode": "standard", "total_max_attempts": 2}))
bucket = os.environ["REPORT_BUCKET"]
owner = os.environ["BUCKET_OWNER"]
prefix = "reports/inventory/"


def list_inventory():
    found = set()
    pages = s3.get_paginator("list_objects_v2").paginate(
        Bucket=bucket, ExpectedBucketOwner=owner, Prefix=prefix)
    for page in pages:
        for item in page.get("Contents", []):
            found.add(item["Key"])
    return [name for name in ("daily.csv", "weekly.csv") if prefix + name in found]


def count_bytes(name):
    response = s3.get_object(Bucket=bucket, ExpectedBucketOwner=owner,
                             Key=prefix + name)
    with response["Body"] as stream:
        return sum(len(chunk) for chunk in iter(lambda: stream.read(8192), b""))


def try_listing(other_prefix=None):
    args = {} if other_prefix is None else {"Prefix": other_prefix}
    s3.list_objects_v2(Bucket=bucket, ExpectedBucketOwner=owner, MaxKeys=1, **args)
    return "Allowed"


def try_read(key):
    # A direct read tests the object permission independently of listing.
    response = s3.get_object(Bucket=bucket, ExpectedBucketOwner=owner,
                             Key=key, Range="bytes=0-0")
    response["Body"].close()
    return "Allowed"


def handler(event, context):
    # Callers cannot supply an arbitrary bucket or key.
    checks = {
        "InventoryFiles": list_inventory,
        "DailyBytes": lambda: count_bytes("daily.csv"),
        "WeeklyBytes": lambda: count_bytes("weekly.csv"),
        "ListWholeBucket": try_listing,
        "ListFinance": lambda: try_listing("reports/finance/"),
        "ReadFinance": lambda: try_read("reports/finance/daily.csv"),
        "ListArchive": lambda: try_listing("reports/inventory-archive/"),
        "ReadArchive": lambda: try_read("reports/inventory-archive/daily.csv"),
    }
    result = {}
    for label, check in checks.items():
        try:
            result[label] = check()
        except ClientError as error:
            if error.response["Error"]["Code"] != "AccessDenied":
                raise
            result[label] = "AccessDenied"
    return result
