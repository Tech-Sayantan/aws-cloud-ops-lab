# OPS-015 · How can a reply get through zero inbound rules?

[Incident #16](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16) · [Public routing and network ACLs](03-internet-gateway-and-acl.md)

We verified `northstar-ssm-sg` in the Mumbai lab VPC. It had zero inbound rules and an outbound rule for TCP port 443 to `0.0.0.0/0`. That destination covers all IPv4 addresses. The rule does not restrict HTTPS to Systems Manager alone.

## Trace one connection

Suppose the agent on EC2 picks temporary local port 51000 to contact an AWS endpoint. The port is an example. We inspected the configuration and have yet to test a live session.

| Packet | What the security group does |
| --- | --- |
| EC2 port 51000 → AWS port 443 | Allows the connection because the destination port matches the outbound rule. |
| AWS port 443 → EC2 port 51000 | Allows the return traffic because it belongs to the tracked connection. |
| A new connection from another host → EC2 port 51000 | Blocks it if this is the only security group. No inbound rule allows a new connection. |

A security group uses allow rules. A new incoming connection needs an applicable allow rule. The reason a reply gets through is **stateful connection tracking**. Opening inbound port 443 or 51000 would be unnecessary for that reply. [AWS security group rules](https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html) · [Connection tracking](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-connection-tracking.html)

## Interview follow-up

**Could a network ACL still block the reply?** Yes. A stateless ACL checks it separately. The incoming packet in this example is addressed to port 51000. An ACL permitting inbound TCP only to port 443 would drop it. Our lab’s default ACL allowed both directions at the previous checkpoint.

An allowed network connection is one prerequisite. We still need a running agent, a working path to the AWS endpoints and appropriate credentials before a session can succeed. [SSM Agent troubleshooting](https://docs.aws.amazon.com/systems-manager/latest/userguide/troubleshooting-ssm-agent.html)
