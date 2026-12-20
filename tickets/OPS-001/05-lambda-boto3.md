# OPS-001 · Checkpoint 5 · How Lambda ran eight S3 access checks

[Open the 65-line Python file](../../python-automation/ops-001-inventory-reader/index.py) · [Access ticket](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/2) · [Object properties](02-s3-object-encryption.md)

**Can the reporting application find and read its two reports while Finance and the archive stay private?** We ran the same Lambda from the AWS console and CLI. Both returned the result below. The account and bucket identifiers are omitted.

```json
{
  "InventoryFiles": [
    "daily.csv",
    "weekly.csv"
  ],
  "DailyBytes": 26,
  "WeeklyBytes": 35,
  "ListWholeBucket": "AccessDenied",
  "ListFinance": "AccessDenied",
  "ReadFinance": "AccessDenied",
  "ListArchive": "AccessDenied",
  "ReadArchive": "AccessDenied"
}
```

Read `DailyBytes` as “the function read 26 bytes from the daily CSV.” Read `ReadFinance` as “S3 refused a request for the first byte of the Finance CSV.” Both are expected for this role.

## Start at the moment you pressed Test

The configured entry point is `index.handler`. The file is `index.py`, and `handler` is the function AWS calls. When Python first loads the file, it sets up the client and learns the function definitions. A line beginning with `def` defines a function. Its indented body waits until someone calls it.

### [Lines 45–56 · Give each check a name](../../python-automation/ops-001-inventory-reader/index.py#L45-L56)

```python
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
```

- **45–46** · `event` received your test input `{}`. `context` carries information such as the request ID. Our function ignores both, so callers cannot choose a bucket or filename.
- **47** · `checks` is a dictionary. Here each label points to a piece of work to run later.
- **48** · `list_inventory` saves the function itself. Adding parentheses here would run it immediately, before our error handler is ready.
- **49–50** · Python’s `lambda:` creates a small function without a name. It remembers which filename to pass when called. AWS Lambda is the service running the whole Python file. These lines create no AWS resources.
- **51** · `try_listing` is stored directly because it can run without arguments.
- **52–55** · Each pair attempts a listing and then a separate read using a known key. A hidden filename could still be readable if its exact path is known.
- **56** · The closing brace finishes the dictionary. None of the eight checks has run yet.

### [Lines 57–65 · Run one check at a time](../../python-automation/ops-001-inventory-reader/index.py#L57-L65)

```python
    result = {}
    for label, check in checks.items():
        try:
            result[label] = check()
        except ClientError as error:
            if error.response["Error"]["Code"] != "AccessDenied":
                raise
            result[label] = "AccessDenied"
    return result
```

- **57** · Start with an empty dictionary for answers.
- **58** · `.items()` gives the loop one pair at a time. For the second pair, `label` is `"DailyBytes"` and `check` is the function that will call `count_bytes("daily.csv")`.
- **59–60** · `try` starts the part that may fail. Python evaluates the right side first. `check()` runs the function. If it returns 26, the assignment becomes `result["DailyBytes"] = 26`.
- **61–62** · A service error from S3 can arrive as a `ClientError`. Look inside its response for the error code. `!=` means “is different from.”
- **63** · For any other service error, `raise` sends the original error back up. A missing key reported as `NoSuchKey`, for example, would stop the loop. Errors outside this exception type also propagate.
- **64** · An `AccessDenied` is recorded under the current label. The loop advances to the next check. This explains why the Finance listing failure did not prevent the direct read test.
- **65** · Notice the indentation. This line is outside the loop. Lambda receives the complete dictionary and returns it as JSON for this synchronous invocation.

[AWS Python handlers](https://docs.aws.amazon.com/lambda/latest/dg/python-handler.html) · [Boto3 service errors](https://docs.aws.amazon.com/boto3/latest/guide/error-handling.html)

## What each check does

### [Lines 1–11 · Set up S3](../../python-automation/ops-001-inventory-reader/index.py#L1-L11)

```python
import os

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

s3 = boto3.client("s3", config=Config(connect_timeout=2, read_timeout=4,
                  retries={"mode": "standard", "total_max_attempts": 2}))
bucket = os.environ["REPORT_BUCKET"]
owner = os.environ["BUCKET_OWNER"]
prefix = "reports/inventory/"
```

- **1** · `os` gives Python access to environment variables.
- **3** · Boto3 is the AWS SDK for Python. It lets Python call AWS APIs.
- **4–5** · Botocore supplies the configuration class and the service error type.
- **7–8** · Create an S3 client that can be reused across calls in the same warm environment. The connection timeout is two seconds and the socket read timeout is four seconds. A retryable request can have at most two attempts including the first. The function has its own separate runtime timeout.
- **9–10** · Read two settings supplied by the deployment. `REPORT_BUCKET` names the bucket. `BUCKET_OWNER` gives the expected account ID. Neither is a password. Boto3 uses temporary credentials from the Lambda execution role.
- **11** · This prefix is the shared start of the Inventory keys. The final slash matters because `reports/inventory-archive/` starts differently.

[Botocore timeouts and retries](https://docs.aws.amazon.com/botocore/latest/reference/config.html) · [Lambda execution role](https://docs.aws.amazon.com/lambda/latest/dg/lambda-intro-execution-role.html)

### [Lines 14–21 · Which expected reports appeared?](../../python-automation/ops-001-inventory-reader/index.py#L14-L21)

```python
def list_inventory():
    found = set()
    pages = s3.get_paginator("list_objects_v2").paginate(
        Bucket=bucket, ExpectedBucketOwner=owner, Prefix=prefix)
    for page in pages:
        for item in page.get("Contents", []):
            found.add(item["Key"])
    return [name for name in ("daily.csv", "weekly.csv") if prefix + name in found]
```

- **14–15** · Start the listing function and create an empty set. A set stores unique values and makes membership checks simple.
- **16–17** · A paginator follows S3's pages of results automatically. `Prefix` limits the request to Inventory. `ExpectedBucketOwner` makes S3 reject the request if the bucket belongs to a different account.
- **18–20** · The outer loop visits pages. The inner loop visits objects. `.get("Contents", [])` supplies an empty list if the page has no `Contents` field. Add each full key, such as `reports/inventory/daily.csv`, to the set.
- **21** · Only return the two expected filenames that were found. A third file may exist without appearing in this output.

Here is line 21 written more slowly.

```python
matches = []
for name in ("daily.csv", "weekly.csv"):
    if prefix + name in found:
        matches.append(name)
return matches
```

[Boto3 listing paginator](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/paginator/ListObjectsV2.html)

### [Lines 24–28 · Can the role read the bytes?](../../python-automation/ops-001-inventory-reader/index.py#L24-L28)

```python
def count_bytes(name):
    response = s3.get_object(Bucket=bucket, ExpectedBucketOwner=owner,
                             Key=prefix + name)
    with response["Body"] as stream:
        return sum(len(chunk) for chunk in iter(lambda: stream.read(8192), b""))
```

- **24–26** · With `name = "daily.csv"`, joining the prefix and name gives `reports/inventory/daily.csv`. Boto3 calls `GetObject` for that key. It does this even if the listing was denied.
- **27** · `response["Body"]` provides a stream. `with` closes the stream when the block ends.
- **28** · Ask for up to 8,192 bytes at a time. `iter` keeps calling the little function until it returns `b""`, an empty sequence of bytes. `len` measures each chunk and `sum` adds the lengths. The last read returns no more data. The calculation returns the byte count and keeps the CSV contents out of the result.

Equivalent beginner version of the last line, inside the open stream block.

```python
total = 0
while True:
    chunk = stream.read(8192)
    if chunk == b"":
        break
    total += len(chunk)
return total
```

This reads the full body. For a very large production export, a metadata check or a small range request may be enough if the question is only about size or access. A byte count alone cannot tell us whether the CSV rows are correct.

[Boto3 GetObject](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/get_object.html) · [Python iter](https://docs.python.org/3/library/functions.html#iter)

### [Lines 31–42 · Can the role cross the approved boundary?](../../python-automation/ops-001-inventory-reader/index.py#L31-L42)

```python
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
```

- **31–32** · Calling `try_listing()` leaves `other_prefix` as `None`, so `args` becomes an empty dictionary. Calling it with Finance creates `{"Prefix": "reports/finance/"}`.
- **33** · `**args` passes the dictionary entries as named arguments. With no prefix the request tests bucket-wide listing permission. `MaxKeys=1` limits the page to one result because the test only needs to know whether S3 accepts the request.
- **34** · Reaching this line means the request succeeded, even if the result contained no objects. In this lab that would be unexpected.
- **37–40** · The direct read requests the byte at position zero of a known file. Both ends of the range are included. This limits the amount requested if access is accidentally allowed.
- **41–42** · Close the body on a successful request and report `"Allowed"`. When S3 denies the request, execution jumps to line 61 before either line runs.

## How to explain this in an interview

**Why did Lambda succeed when S3 denied five operations?** The function caught those denials and returned them as data. The test passes only after we compare every value to our expected permissions. A denied daily read or an allowed Finance read would be a problem even if Lambda still returned successfully.

**Why test a direct read after a listing failed?** Listing checks `s3:ListBucket` on the bucket. Downloading a known file checks `s3:GetObject` on the object. The [prefix condition](https://docs.aws.amazon.com/AmazonS3/latest/userguide/amazon-s3-policy-keys.html) limits the listing request. The read grant covers two exact object names.

**What would you change for production?** Compare actual outcomes against an explicit set of expectations. Alert if a required operation is denied or a forbidden operation succeeds. Avoid logging report contents. Confirm the expected owner and the object’s existence before blaming one particular policy for a denial.

The live results apply to the Lambda execution role. We simulated the write denial separately. The function makes no write calls. A human developer session, live write-denial test and cleanup remain outside this checkpoint.
