# OPS-007 · Can a private server resolve S3 and still time out?

[Ticket 8](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/8) · Checkpoint 1 · Mumbai

Our application will eventually download a private object from S3. Before adding a server, we want to know which destinations its subnet can reach. Think of two questions. DNS answers “What address belongs to this name?” Routing answers “Where can I send a packet for that address?”

## What we verified

Tan applied the network and checked it in the console and CLI. We ran Terraform formatting and validation checks and compared the four managed resource IDs with AWS. All four matched, including the route table association. The lab contained no application network interface or endpoint at this checkpoint.

| Component | Finding |
| --- | --- |
| VPC | `10.7.0.0/16` in Mumbai with DNS resolution and DNS hostnames enabled |
| App subnet | `10.7.1.0/24` in `ap-south-1a` with 251 free IPv4 addresses and public IPv4 assignment off |
| App route table | The only active entry was `10.7.0.0/16 → local` |
| Association | The app subnet explicitly used the custom table. The main table also had only the local route. |
| Other paths | No Internet Gateway, NAT Gateway or VPC endpoint in this VPC |
| Filters | The default network ACL allowed IPv4 traffic in both directions at rule 100. The default security group allowed inbound traffic from itself and all IPv4 egress. |

The main and custom tables happened to have identical routes. Looking at the routes alone would have been insufficient to verify which table the subnet used. Once the two tables diverge, an endpoint on the wrong table could leave the application isolated.

## How to inspect the actual subnet

In the VPC console open **Subnets → ops007-app → Route table**. Follow the route table link and inspect **Routes** and **Subnet associations**. In the Terraform directory, run the same check against the table exported by the configuration.

```bash
RT_ID=$(terraform output -raw app_route_table_id)
aws ec2 describe-route-tables \
  --profile sandbox --region ap-south-1 \
  --route-table-ids "$RT_ID" \
  --query 'RouteTables[0].{Routes:Routes,Associations:Associations}' \
  --output json
```

The local route covers the VPC address range. A public IPv4 address on a server would not add an internet route. An isolated subnet is enough for this first exercise.

## Six interview takeaways

1. Moving from a /16 to a /24 adds eight network bits, which gives 256 possible /24 subnets before service quotas. A single /24 also contains 256 addresses. AWS reserves the first four and last address in each ordinary subnet, leaving 251 assignable addresses. These are two different counts that happen to start with the same number.
2. Direct IPv4 internet access requires a usable route to an Internet Gateway, a public IPv4 mapping and appropriate traffic controls.
3. Without an explicit subnet association, the VPC's main route table applies. Always check its actual routes.
4. For a destination of `10.20.5.10`, an active `10.20.0.0/16` peering route wins over `0.0.0.0/0` by longest prefix match. The peer also needs a return path.
5. A permission to read S3 does not install a route. For timeouts, investigate DNS, routing and filters. For a response from S3 such as HTTP 403, investigate the identity, requested action and resource, and applicable policies.
6. The built-in Route 53 Resolver is reachable at `10.7.0.2` in this VPC and at `169.254.169.253`. An instance can ask it for S3 addresses without an internet route. HTTPS to those addresses is a separate connection. A regional S3 gateway endpoint can later add the matching route while S3 still resolves to public addresses.

## Evidence boundary

The network configuration is verified. DNS resolution, TCP connectivity, and a signed GetObject request still need tests from the workload. An S3 test from a developer's laptop would exercise a different network path. Keep the same subnet, instance, role, object and test command across the eventual route change.

[AWS subnet sizing](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html) · [Subnet route tables](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-route-tables.html) · [Amazon DNS](https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html) · [S3 gateway endpoints](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html)
