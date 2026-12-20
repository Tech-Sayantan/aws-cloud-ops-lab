# OPS-001 · Checkpoint 2 · Why can an encrypted CSV open normally?

[Inventory report access request](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/2) · [Previous checkpoint](01-caller-identity.md)

The Inventory team wants to read `reports/inventory/daily.csv`. We checked the properties of that exact report in Mumbai. The console and the AWS CLI agreed.

| Object property | Observed value | What we learned |
| --- | --- | --- |
| ContentLength | 26 bytes | This is the size of the report S3 would return. |
| ContentType | `text/csv` | The object is labeled as CSV. A content check would still be needed to validate the rows. |
| ServerSideEncryption | `AES256` | S3 manages the encryption keys for this object (SSE-S3). |

## Finding the right report

In the S3 console, open the lab bucket and follow **Objects → reports/ → inventory/ → daily.csv → Properties**. The full object name, called its **key**, is `reports/inventory/daily.csv`. The archive also has a file called `daily.csv`. A listing prefix of `reports/inventory` matched both reports in the lab. Adding the trailing slash narrowed the listing to the current report. A prefix filters a listing. It cannot enforce who may download an object.

For the CLI check, `LAB_BUCKET` holds the private training bucket name, omitted here. The [head-object command](https://docs.aws.amazon.com/cli/latest/reference/s3api/head-object.html) asks for information about the file without downloading its contents.

```bash
aws s3api head-object \
  --bucket "${LAB_BUCKET:?Set LAB_BUCKET to the training bucket name}" \
  --key reports/inventory/daily.csv \
  --profile sandbox \
  --region ap-south-1 \
  --query '{Bytes:ContentLength,Type:ContentType,Encryption:ServerSideEncryption}' \
  --output table
```

## What happens to the CSV?

Think of a lock and a key. AES is the method used to lock the data. The 256 tells you how many bits are in the secret key. The report's size and the key's length measure different things.

1. **Upload.** HTTPS protects the CSV on its way to S3. This is encryption in transit.
2. **Storage.** S3 encrypts the file contents with a key unique to this object. S3 also protects that key with another key it manages. This is encryption at rest.
3. **Authorized download.** S3 checks the request, decrypts the data for an allowed read and sends the original CSV back over HTTPS. The reader does not handle the secret key.

The word *key* has two meanings here. An **object key** names the file. An **encryption key** is a secret used to protect its contents. [How SSE-S3 works](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingServerSideEncryption.html) · [How S3 handles downloads](https://docs.aws.amazon.com/AmazonS3/latest/userguide/serv-side-encryption.html)

## Interview drill

**A Finance report uses SSE-S3. Someone accidentally grants the Inventory developer effective read access to it. Will encryption prevent the download?**

No. S3 decrypts the report for an authorized read. Check the effective permissions for the Finance object and test with the developer's own identity. Hiding the file from a listing still leaves the possibility of a direct read by its full key.

**Evidence boundary.** We verified object properties as the operator. The developer's allowed and denied requests remain untested. The access ticket stays open.
