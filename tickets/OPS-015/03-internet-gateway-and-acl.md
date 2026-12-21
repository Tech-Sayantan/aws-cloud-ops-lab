# OPS-015 · Can a server in a public subnet lack internet access?

[Incident #16](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16) · [Before the gateway was attached](02-subnet-routing.md)

## What changed in Mumbai?

The subnet `northstar-public-subnet-1a` now uses `northstar-public-rt` through an explicit association. The main table still has only the local route. Future subnets that use the main table will therefore have no direct internet route unless its configuration changes.

| Destination | Target | Status |
| --- | --- | --- |
| `10.15.0.0/16` | local | Active |
| `0.0.0.0/0` | `northstar-lab-igw`, attached to the VPC | Active |

The direct route to the internet gateway makes the subnet public. Automatic public IPv4 assignment was off. An instance can have its own public address setting, so check the actual instance when diagnosing connectivity.

## Why does the last rule say DENY?

Open **VPC → Subnets → northstar-public-subnet-1a → Network ACL**. We verified these IPv4 rules on the associated default ACL.

| Rule | Traffic | Inbound | Outbound |
| --- | --- | --- | --- |
| 100 | All protocols, `0.0.0.0/0` | Allow | Allow |
| * | Anything left unmatched | Deny | Deny |

Trace an outgoing HTTPS request. The destination matches rule 100 and the protocol is allowed. Evaluation stops there. The final deny applies only to traffic that missed every numbered rule. A network ACL is stateless, so it checks replies separately. Inbound rule 100 also permits the reply.

A new custom ACL starts with only the fallback denies. The default ACL that comes with the VPC starts with allow rules as well. Inspect the live rules because an operator can edit them. [Default ACL](https://docs.aws.amazon.com/vpc/latest/userguide/default-network-acl.html) · [Rule evaluation](https://docs.aws.amazon.com/vpc/latest/userguide/nacl-rules.html)

## Interview exercise

**The instance has only a private IPv4 address. Its subnet has a route to an internet gateway. The security group and ACL permit the traffic. Can it connect directly to a public IPv4 website?**

No. The route determines where packets go. The ACL determines which packets pass. For direct IPv4 internet access, the gateway also needs a public IPv4 address associated with the instance so it can translate between the private and public addresses. An Elastic IP is one way to supply that public address. [How an internet gateway translates addresses](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html)

The routing and ACL observations are live checks. The instance example is hypothetical. No EC2 session was tested in this checkpoint.
