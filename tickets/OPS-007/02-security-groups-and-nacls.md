# OPS-007 · Why two HTTPS downloads can behave differently

[Ticket 8](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/8) · Checkpoint 2 · [Previous checkpoint](01-isolated-vpc.md)

Suppose a developer says, “I can download a release from S3. Why does pip time out? Both use HTTPS.” Ask where the packets are going. Port 443 is just one part of the rule. The destination also has to match.

## What we checked in Mumbai

Terraform formatting and validation passed. State contained six managed resources and one existing AWS-managed prefix list lookup. The security group, TCP rule and prefix list IDs in state matched AWS. The Terraform output identified the same group.

- The application group had zero inbound rules. Its only outbound rule allowed TCP destination port 443 to the AWS-managed IPv4 prefix list `com.amazonaws.ap-south-1.s3`.
- The app subnet still used the default network ACL. In each direction, rule 100 allowed all IPv4 traffic before the final deny.
- The custom route table was still associated with the app subnet and contained only the VPC local route. No gateway endpoint, Internet Gateway, NAT gateway or workload network interface was present.

This checkpoint proves how the filters are configured. An EC2 download has not been tested yet. A group can exist before there is an instance to use it.

## Trace a single connection

Assume a working S3 route and a client that chose temporary port 51000. Follow the destination port on each leg.

| Direction | Packet | What the subnet ACL must allow |
| --- | --- | --- |
| Request | EC2 port 51000 → S3 port 443 | Outbound TCP destination 443 to the S3 addresses |
| Reply | S3 port 443 → EC2 port 51000 | Inbound TCP destination 51000 from the S3 addresses |

A security group tracks the connection and permits its reply with no inbound rule. A network ACL checks each direction separately. An inbound rule for 443 misses this reply because 443 is now the source port. A working rule for exactly 51000 might fail on the next request. Size the inbound range for the clients in use. On Linux, check `cat /proc/sys/net/ipv4/ip_local_port_range` on the actual client. NACL rules use CIDRs and cannot reference an S3 prefix list.

## Interview corrections

**Can a second security group cancel an SSH grant?** A group with no inbound rules contributes no grants. AWS combines the allow rules on the same interface. If another group allows TCP 22 from any IPv4 address, SSH can reach the listener when the network and host permit it. The user still has to authenticate. Review every attached group before saying a server is private.

**Where could I block one source?** For direct traffic, a lower-numbered inbound NACL deny for the specific IPv4 /32 can precede the wider allow. Check which source address reaches that subnet and which other workloads share the ACL. With a proxy or load balancer, the backend may see the intermediary. Apply the control where the client address is visible.

**Does a regional prefix list grant access to every bucket?** The list holds ranges of IP addresses. It contains no bucket names, object keys or IAM grants. For an ordinary current-version download, a signed request must reach S3 and have effective `s3:GetObject` authorization on the object. Check relevant identity, bucket and endpoint policies, plus KMS decryption permission for SSE-KMS. A bucket listing is a separate operation.

## Walk through the pip incident

1. Identify the actual package index and file URLs. With public PyPI, pip can query `pypi.org` and then follow a distribution link to `files.pythonhosted.org`. Test both from the affected workload.
2. Compare DNS results, effective security groups, subnet routes and NACL return traffic. A route for Mumbai S3 does not provide a path to the public package hosts. Adding a NAT route alone would also leave the S3-only outbound rule in place.
3. For a workload that should remain isolated, build and scan dependencies in CI. Store the approved package bundle in a private artifact repository or retrieve a known bundle from an approved S3 key. Keep credentials and private package URLs out of logs.

Our lab is still one step earlier than this hypothetical interview scenario. Even Mumbai S3 lacks a matching route today.

## Verify before changing anything

In the console, distinguish the **Security group name** from the **Name tag**. We saw `ops007-app-sg` as the group name and `ops-app-sg` as the tag. The group description also had a spelling error. A tag can be edited in place. Changing the group description can force Terraform to replace the security group. Inspect the plan before correcting a cosmetic issue.

From the Terraform directory, compare the actual outbound destination with the prefix list lookup. The two IDs should match.

```bash
SG_ID=$(terraform output -raw app_sg_id)
aws ec2 describe-security-groups \
  --profile sandbox --region ap-south-1 --group-ids "$SG_ID" \
  --query 'SecurityGroups[0].{Inbound:IpPermissions,Outbound:IpPermissionsEgress}' \
  --output json

aws ec2 describe-managed-prefix-lists \
  --profile sandbox --region ap-south-1 \
  --filters "Name=prefix-list-name,Values=com.amazonaws.ap-south-1.s3" \
  --query 'PrefixLists[].{Name:PrefixListName,ID:PrefixListId,Owner:OwnerId}' \
  --output table
```

[Security group rules](https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html) · [NACL return traffic](https://docs.aws.amazon.com/vpc/latest/userguide/custom-network-acl.html) · [S3 endpoint networking](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html) · [PyPI index examples](https://docs.pypi.org/api/index-api/) · [Terraform security groups](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/security_group)
