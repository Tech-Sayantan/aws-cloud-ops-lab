# OPS-007 · DNS worked. Why did the release download time out?

## The incident

A private instance needs `releases/app.txt` before the inventory service can start. It has no inbound administration port. Operations can still inspect the EC2 console from a workstation. The narrow question is whether the **instance itself** can download the release.

This checkpoint established the failure. Recovery still needs a separate test from the same instance.

## Read the evidence in order

Tan applied seven additional resources. Two prepared the bucket and its public access settings, one uploaded the release, three provided an EC2 role, policy and instance profile, and one launched the instance. Terraform formatting and validation passed. Both the rendered outer boot script and the inner probe passed a Bash syntax check.

| Check | What we verified in Mumbai | What we can conclude |
| --- | --- | --- |
| Instance | Private address only, expected subnet, security group and instance profile. IMDSv2 required. | The instance has a way to obtain temporary credentials. |
| Artifact | The object exists, is 13 bytes, uses SSE-S3 and matches the recorded ETag. All four bucket public access blocks are enabled. | The artifact exists. A successful metadata check from an operator account says nothing about connectivity from the workload. |
| Authorization | EC2 is trusted to assume the role. Its only permissions policy allows `s3:GetObject` on this exact object. | This is the intended grant. A successful live read from the instance still needs proof. |
| DNS | The regional bucket hostname resolved to an IPv4 address in the AWS-managed Mumbai S3 prefix list. | The resolver answered. A separate CLI lookup could select a different S3 address. |
| Filtering | No inbound SG rules. The sole outbound rule allows TCP 443 to that prefix list. The subnet ACL allows traffic in both directions. | The inspected address matches the outbound permission. The stateful SG permits the reply to a permitted connection. |
| Routing | The explicitly associated subnet route table has only `10.7.0.0/16 → local`. No VPC endpoint exists. | The S3 address falls outside the local range. No route matches. |
| Actual request | The EC2 console showed a boot marker, a DNS answer, `OPS007 FAIL rc=255` and a connection timeout for the expected object URL. | The CLI never obtained an HTTP response from S3. The error text explains the failure. Code 255 by itself is too broad. |

**Diagnosis.** The instance has permission to send HTTPS to the regional S3 ranges, but its subnet has no route for those destinations. More IAM permissions cannot deliver a TCP packet. Keep the IAM role, security group and object unchanged during the recovery test so the result is easy to explain.

## Three requests from two machines

1. **Terraform on the Mac** reads the Amazon Linux AMI parameter from the Systems Manager API using the operator's session. The instance subnet plays no part in this request.
2. **The AWS CLI on EC2** can fetch temporary role credentials from the link-local instance metadata service. IMDSv2 requires a token. No internet gateway is needed for that exchange. Never copy the returned credentials into logs.
3. **The same CLI on EC2** must reach the regional S3 service to use those credentials. A working metadata service and working DNS do not create an S3 route.

The request starts at a temporary client port and targets TCP 443. With only the local route it stops before S3. In a working connection the reply would come from TCP 443 back to that client port. A custom stateless ACL would need to permit that return direction.

## Reproduce the read-only checks

Run from `terraform/ops-007` on the Mac while the resources exist. Reading console output works for the stopped instance in this lab. It does not execute a new probe.

```bash
export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
INSTANCE_ID=$(terraform output -raw instance_id)
RT=$(terraform output -raw app_route_table_id)

aws ec2 describe-route-tables --route-table-ids "$RT" \
  --query 'RouteTables[0].Routes[].{CIDR:DestinationCidrBlock,Prefix:DestinationPrefixListId,Target:GatewayId,State:State}' \
  --output table

aws ec2 get-console-output --instance-id "$INSTANCE_ID" --latest \
  --query Output --output text | grep OPS007
```

The regional hostname has the form `<bucket>.s3.ap-south-1.amazonaws.com`. Keep bucket names, boot IDs, console logs and Terraform state out of public ticket comments.

## The boot script has a subtle failure mode

Plain EC2 shell user data normally runs at launch. Our outer script renders the bucket and key, writes an executable into cloud-init's `scripts/per-boot` directory and calls it immediately. The quoted heredoc keeps shell expressions such as `$host` for the probe to evaluate later. Cloud-init can run the saved probe on later boots. Compare boot markers to distinguish a fresh result from buffered console output.

The failed download enters the error branch. The final `sed` can succeed and leave the script with exit status zero. This mirrors a common incident where bootstrap appears successful even though the application never received a required file. For a mandatory production step, capture the failing exit code immediately, log a sanitized error, return failure and hold readiness until the artifact is verified. Keep this diagnostic script unchanged during the comparison.

## Interview practice

**Would a role without GetObject still work?** Trust controls who can assume the role. The permissions policy controls what it can do. With a working network and no other applicable grant, the request would usually reach S3 and receive HTTP 403. A 403 on its own cannot identify which policy blocked access.

**Fifty new instances are running, but the app is down. What would you do?** Pause the rollout and protect the known-good capacity. Compare launch template versions, AMIs and affected subnets. Inspect the load balancer target health reasons. On a reachable host inspect cloud-init output, service logs, listening ports and local readiness. If every host failed to fetch the same artifact, check that dependency before recycling the fleet. A healthy VM can have no application process. Use a meaningful target health path, enable load balancer health checks on the Auto Scaling group with a measured grace period, and alert on lost healthy capacity or bootstrap failures. Validate one replacement before continuing. This is an interview scenario, not infrastructure deployed in this checkpoint.

## Handoff

Live state at review was **stopped**. The encrypted 8 GiB gp3 root volume remains allocated. The next test must reproduce the same request after a single routing change, compare the downloaded bytes and stop the instance again. The ticket remains open.

[EC2 credentials](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-metadata-security-credentials.html) · [EC2 user data](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html) · [Gateway routing](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html) · [Auto Scaling health checks](https://docs.aws.amazon.com/autoscaling/ec2/userguide/health-checks-overview.html)
