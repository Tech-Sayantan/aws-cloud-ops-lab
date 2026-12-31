# OPS-007 · The private instance downloaded its release

**The inventory server needed one file from S3.** We wanted it to fetch `releases/app.txt` with no public IP and no general internet access. The original request timed out. After the routing change the same instance downloaded the expected file.

## Why one network change was enough

DNS had already answered the question “What address is S3 using?” The security group allowed HTTPS to that address. The subnet route table still had only a local VPC route, so there was no way to get the packet to S3.

We associated a Mumbai S3 **gateway endpoint** with the route table used by the app subnet. AWS added a route for the regional S3 address ranges, grouped together in an AWS-managed prefix list. The instance kept using its usual S3 hostname. It could resolve a public address and still send the request privately through the endpoint.

| Check | Before | After the routing change |
| --- | --- | --- |
| Name resolution | Succeeded | Succeeded |
| Matching route for Mumbai S3 | None | Active route to the gateway endpoint |
| EC2 role | Read one object | Same role and object |
| Application request | Connection timeout | Downloaded the expected 13 bytes |

## How we proved it

We compared a fresh boot's console output with the expected contents from Terraform. The expected file includes a trailing newline.

```bash
printf 'northstar-v1\n' | shasum -a 256
```

The instance printed this result after its own S3 request.

```text
OPS007 OK 039be4d5201c327a0698de61c10d69f502a9c48dbb5a9353ae29c5bf1cc52d9c  /run/ops007.txt
```

The full digest matched. Running the S3 request on the operator's Mac would have tested a different identity and network path.

## How to read the timeline

The first console check returned no output. A later boot gave us the result above. The following order is important. Times are India Standard Time on 31 December 2026.

| Time | Evidence |
| --- | --- |
| 14:12 | The instance was started after the endpoint was available. |
| 14:15 | The operator requested a stop. EC2 is now stopped. |
| 14:18 | The subsequent practice exercise changed the endpoint policy. |

The successful download proves the routing fix. It predates the separate policy exercise. We have no new boot or observed HTTP 403 after that edit.

## Interview practice

**Why could DNS work while the download timed out?** A resolver can supply an IP address even when the subnet has no route to that destination. I checked the associated route table, verified the regional S3 route after the change and repeated the original request on the affected host.

**Would I add administrator access?** No. Permissions cannot create a missing route. An HTTP 403 on a later request would prompt me to compare the caller, operation and exact object key with the applicable policies.

[AWS gateway endpoint routing](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html) · [Endpoint policies](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-access.html)
