# PrivateLink · The endpoint says Available. Why does the build still time out?

[Course index](../../README.md) · [Original ticket #96](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/96) · **Interview study** · No AWS setup required

[Request path](#1-why-would-a-partner-need-privatelink) · [Find the failure](#2-which-step-failed) · [Console and CLI](#3-compare-the-two-accounts) · [Terraform fix](#4-fix-one-rule-and-prove-the-boundary) · [Run the code](#5-read-the-same-evidence-with-python) · [Interview](#6-interview-follow-ups)

A partner's release is stuck. Their build server needs a package from Northstar's internal catalog. Your colleague says, “I accepted the connection. AWS shows Available.” The partner says, “We still can't download anything.”

Both people can be right. The quickest way to understand why is to follow the **first connection from the build machine**, before thinking about the package or its permissions.

All names, addresses, rules and observations below are simulated. The Python example runs offline.

## 1. Why would a partner need PrivateLink?

Northstar owns a VPC containing a catalog, payroll and internal admin tools. A partner needs one HTTPS service. Security wants to avoid maintaining routes between the two companies' networks. How could the build server connect to the catalog without even knowing the provider's server addresses?

[AWS PrivateLink](https://docs.aws.amazon.com/whitepapers/latest/aws-vpc-connectivity-options/aws-privatelink.html) gives the partner a private connection to a **published service**. The partner's application connects to an IP in its own VPC. AWS carries that connection to the service on the other side. The partner needs no route to Northstar's VPC address range.

```text
Partner account · consumer                         Northstar account · provider

build server 10.20.1.8
    │ HTTPS to catalog.northstar.example
    ▼
endpoint interface 10.20.2.14  ── PrivateLink ──►  endpoint service
security group sg-endpoint                                │
                                                         ▼
                                                  internal NLB on 443
                                                         │
                                                         ▼
                                                  catalog server on 443
```

Start on the right when **building** this arrangement. Start on the left when **investigating this client's failure**.

1. **Northstar publishes.** A Network Load Balancer (NLB) has a listener for incoming connections and a target group containing the servers it can forward to. We choose a [TCP listener on 443](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-listeners.html). It passes the encrypted traffic through. The catalog server presents the TLS certificate. With a TLS listener the NLB would present it instead.
2. **Northstar controls who connects.** An [endpoint service](https://docs.aws.amazon.com/vpc/latest/privatelink/create-endpoint-service.html) publishes that NLB under an AWS service name. Northstar allows the intended partner principal to request a connection and requires manual acceptance. The partner also needs IAM permission to create its endpoint. A permitted request can still sit in `pendingAcceptance` until Northstar checks the requesting account and accepts it.
3. **The partner creates an interface endpoint.** The partner selects the service, supported Availability Zones, subnets and security groups. AWS creates an [endpoint network interface](https://docs.aws.amazon.com/vpc/latest/privatelink/create-interface-endpoint.html) in each chosen subnet. Think of this as a network card with a private address and traffic rules. This pilot has one such address, `10.20.2.14`.
4. **The partner gives the service a name.** A [Route 53 private alias](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-to-vpc-interface-endpoint.html) maps `catalog.northstar.example` to the endpoint's regional DNS name. The private hosted zone is associated with the build VPC. The server certificate must cover the name the client actually uses. Our simulated client trusts the issuing authority.

The service name used during endpoint creation, the endpoint's AWS DNS name and the URL in the application serve different purposes. The provider can also [verify a private DNS name with a TXT record](https://docs.aws.amazon.com/vpc/latest/privatelink/manage-dns-names.html) and offer it through PrivateLink. That is an alternative to managing this alias yourself.

**Available** tells you AWS set up the endpoint connection. No one has yet asked this build server to make a TCP connection, validate a certificate or download a package. Application authentication still matters.

## 2. Which step failed?

Here is what the partner saw from the failing build environment. Running the same test on a laptop outside that VPC could give a completely different answer.

```bash
host=catalog.northstar.example
dig +short "$host" A
curl --noproxy '*' -v --connect-timeout 5 --max-time 10 "https://$host/health"
```

```text
10.20.2.14
* Trying 10.20.2.14:443...
curl: (28) Connection timed out
```

`dig` tells us which address DNS returned. Next, match that IP to the endpoint's interface. `curl` makes a direct connection with a short wait. Here there is **no Connected line**. We have no evidence of a TLS handshake or an HTTP response. A timeout after connecting would be a different incident. Use a non-sensitive probe and keep credentials out of verbose traces.

| If the observation changes | What I would do next |
| --- | --- |
| The name returns no address or a different IP | Check the resolver, private hosted zone association and alias target. |
| The address matches but TCP times out | Check client outbound rules, endpoint inbound rules, subnet ACLs and the provider path. A timeout alone cannot identify which rule dropped traffic. |
| TCP connects but certificate verification fails | Check who terminates TLS, the requested hostname, certificate names and trust chain. |
| HTTPS returns 403 | An HTTP component responded. Correlate its request ID with the service logs and the caller's application permissions. |

An NLB health check starts **on the provider side**. It can reach a target while every connection from the partner is blocked.

## 3. Compare the two accounts

These read-only examples are references for an authorized environment. They assume Mumbai, one endpoint tagged `Name=catalog-endpoint`, one interface, one endpoint group and a provider target group named `catalog-https`. Use the appropriate account session in each terminal. The names in this case do not identify live resources.

**Consumer console.** Open VPC → Endpoints. Select the catalog endpoint. Compare the state, service name, subnets, interface ID and security groups. In EC2 → Network Interfaces, find that interface and compare its private IP with the DNS result. In EC2 → Security Groups, inspect **all** groups on the interface. Also check which group the build machine actually uses.

```bash
export AWS_REGION=ap-south-1
aws sts get-caller-identity --query Account
aws ec2 describe-vpc-endpoints \
  --filters 'Name=tag:Name,Values=catalog-endpoint' \
  --query 'VpcEndpoints[].{ID:VpcEndpointId,State:State,Service:ServiceName,ENIs:NetworkInterfaceIds,SGs:Groups[].GroupId}' \
  --output json
```

The filter narrows the results. The query chooses the fields we need. Confirm one intended endpoint. Enter its interface ID and security group ID when prompted. For several interfaces, inspect the one whose address the client tried and repeat for the others.

```bash
printf 'Endpoint network interface ID > '
read -r eni
aws ec2 describe-network-interfaces --network-interface-ids "$eni" \
  --query 'NetworkInterfaces[].{IP:PrivateIpAddress,Subnet:SubnetId,Groups:Groups[].GroupId}'

printf 'Endpoint security group ID > '
read -r sg
aws ec2 describe-security-group-rules --filters "Name=group-id,Values=$sg" \
  --query 'SecurityGroupRules[?IsEgress==`false`]'
```

**Provider console.** In VPC → Endpoint services → Endpoint connections, match the partner's endpoint ID and owner. In EC2 → Load Balancers, inspect the NLB listener and its target group. Open Target Groups → Targets for health and reason codes.

```bash
export AWS_REGION=ap-south-1
aws sts get-caller-identity --query Account
printf 'Partner endpoint ID > '
read -r vpce
aws ec2 describe-vpc-endpoint-connections \
  --filters "Name=vpc-endpoint-id,Values=$vpce" \
  --query 'VpcEndpointConnections[].{Owner:VpcEndpointOwner,State:VpcEndpointState,Service:ServiceId}'

tg=$(aws elbv2 describe-target-groups --names catalog-https \
  --query 'TargetGroups[0].TargetGroupArn' --output text)
aws elbv2 describe-target-health --target-group-arn "$tg" \
  --query 'TargetHealthDescriptions[].{State:TargetHealth.State,Why:TargetHealth.Reason}'
```

### The clue that changes the decision

| Check | Simulated evidence |
| --- | --- |
| Build server | Uses `sg-build`. Outbound TCP 443 to the endpoint is allowed. |
| Endpoint | Available. Its single interface owns `10.20.2.14` and has only `sg-endpoint`. |
| Inbound rules on `sg-endpoint` | Empty list `[]`. |
| Both subnet ACLs | Permit the request and return packets. |
| Provider | Correct account accepted, TCP 443 listener present, targets healthy. |

The build server sends the first packet **to** the endpoint. That makes port 443 **inbound at the endpoint**. With no inbound allowance, the endpoint drops the packet. The build machine keeps waiting. That is the missing link between a blank rule list and a hanging release.

[Security groups are stateful](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html). Replies to an allowed connection are tracked. A custom network ACL is stateless, so it must also allow the return traffic to the client's temporary port.

## 4. Fix one rule and prove the boundary

Both security groups belong to the same consumer VPC. Here is the change from [the Terraform example](consumer-rule.tf.example). The file is for review only.

```hcl
resource "aws_vpc_security_group_ingress_rule" "catalog_from_build" {
  security_group_id            = var.endpoint_sg_id
  referenced_security_group_id = var.build_sg_id
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
  description                  = "Approved build hosts to the catalog endpoint"
}
```

- `security_group_id` answers “Which group receives the new rule?” Pick the endpoint's.
- `referenced_security_group_id` answers “Who may initiate the connection?” [Referencing the build group](https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html) follows its member interfaces as build machines are replaced. Check who else uses it.
- `tcp` and the two equal port numbers permit one destination port. Opening the entire VPC would admit unrelated clients.

Review the plan for one added rule. Keep the change in the configuration that already owns those rules. Confirm the release host gets a trusted HTTPS connection, the expected catalog version and a verified package. Test an approved negative control from a machine outside `sg-build`. It should remain blocked. Confirm there is still no new path to an unrelated provider service.

If unintended clients gain access, revert the change through the same workflow and inspect all attached groups for broader allowances. Retest with fresh connections. If the approved client still fails, check [NLB inbound enforcement for PrivateLink traffic](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-security-groups.html), the target security group, target listener and health check port.

## 5. Read the same evidence with Python

A team with many endpoints could check for the expected rule before a release. The included [Python checker](check_endpoint.py) asks a deliberately small question. *Does an attached group contain an explicit inbound TCP 443 rule referencing the approved client group?*

Try this optional exercise from the repository root. It needs only Python 3.

```bash
cd study/ops-094
python3 -B check_endpoint.py
python3 -B -m unittest -v test_check_endpoint
```

```text
Before change    EXACT_RULE_MISSING
After change     EXACT_RULE_FOUND
Unapproved host  EXACT_RULE_MISSING
```

Follow [`check()`](check_endpoint.py) with the table above.

1. It checks the endpoint type and connection state first. A pending request takes us back to provider approval.
2. It collects the IDs of every group attached to the endpoint. A correct rule on an unrelated group does nothing for the build.
3. It skips outbound rules. The `ReferencedGroupInfo` field can be absent when the source is an IP range. Using `.get()` handles that case without a Python exception.
4. It checks the source, protocol and exact start and end ports. The separate `read_from_ec2()` adapter accepts an authorized Boto3 EC2 client and uses a [paginator](https://docs.aws.amazon.com/boto3/latest/reference/services/ec2/paginator/DescribeSecurityGroupRules.html) to look beyond the first page. The demo uses simulated dictionaries only.

**Quick prediction.** Someone adds a rule allowing TCP 443 from the whole client subnet. Will the checker find an exact match?

**Answer.** No. The request might succeed via that broader rule. A missing exact match cannot prove isolation. A match cannot prove the provider works. See the [offline tests](test_check_endpoint.py) for this distinction and the second-page case.

## 6. Interview follow-ups

**Why would you choose this over VPC peering?** “We need the partner to initiate connections to one published service. The local endpoint gives us that boundary even if the companies have overlapping address ranges. [Peering](https://docs.aws.amazon.com/vpc/latest/peering/vpc-peering-basics.html) requires non-overlapping ranges and routes. For many networks needing routed access, I'd evaluate [Transit Gateway](../ops-095/README.md).”

**Why did the S3 endpoint exercise involve a route table?** “The [S3 gateway endpoint](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html) uses a route for a service prefix list. Here DNS points to an interface with a private address and a security group. I'd inspect the resolved address and the group before adding routes.”

**Why can a private ECS task reach ECR but fail to download layers?** “For a Fargate Linux 1.4+ task using private endpoints, I'd check both [ECR API and Docker registry endpoints](https://docs.aws.amazon.com/AmazonECR/latest/userguide/vpc-endpoints.html). Image layers come from S3, so I'd also check the S3 gateway endpoint route and policy.” [Practise the stopped task case](../../interview/delivery.md#ops-038).

**Only one Availability Zone fails. What changes?** “I'd map every DNS answer to an endpoint interface and repeat the request per address while keeping the same TLS hostname. I'd check the failing subnet's ACLs, the provider's supported zones and healthy targets per zone. Across accounts I compare [AZ IDs](https://docs.aws.amazon.com/vpc/latest/privatelink/create-endpoint-service.html) because zone letters can map differently.”

**We removed the partner from allowed principals. Is access gone?** “That stops future requests subject to the remaining permissions. [Previously accepted connections can remain](https://docs.aws.amazon.com/vpc/latest/privatelink/configure-endpoint-service.html). I'd identify the exact connection, coordinate revocation on the service, revoke application access and verify a fresh partner request fails while other tenants still work.”

**How would you summarise this incident?** “Available confirmed the endpoint was set up. DNS pointed to its interface, yet the client never completed TCP. That interface's only security group had no inbound rules. I'd allow TCP 443 from the approved build group, then verify the actual download and the denied path.”
