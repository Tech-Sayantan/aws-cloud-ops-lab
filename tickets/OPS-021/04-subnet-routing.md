# OPS-021 · Can a server with a public IP still fail to download packages?

[Ticket 22](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) · [Previous checkpoint](03-root-module-and-providers.md)

**Yes.** A public IP gives the server an address. The route table tells the VPC where to send packets for a destination. A security group decides which traffic the instance can send or receive. The server needs all three pieces for the direct IPv4 internet path in this exercise.

## Trace a single request

Imagine the package manager connecting to a public repository over HTTPS. The server initiates the connection, so the first packet is outbound. Suppose the instance has a public IPv4 address, egress permits TCP 443 and the network ACL allows both directions.

1. The VPC looks up the destination using the route table associated with the server's subnet.
2. If the subnet has no explicit association, the VPC uses the main table. A main table with only a local route for `10.21.0.0/16` has no match for the public repository. The connection cannot reach it.
3. In this module, `aws_route_table_association.web` connects `aws_subnet.web` to `aws_route_table.web`. The table has an IPv4 default route through `aws_internet_gateway.this`, attached to the same VPC.
4. The gateway handles the public IPv4 mapping. A stateful security group allows replies to a permitted, established connection. A custom network ACL is stateless and must allow the return packets as well.

## Questions to expect in an interview

**The console shows a default route to an internet gateway. Why does the download still time out?** Start from the affected instance. Follow its subnet ID to the subnet's Route table tab. Check the effective routes and the gateway attachment, then the instance's IPv4 assignment, security group egress, network ACLs and DNS. Opening inbound port 443 would allow new connections to a listener on the server. It does nothing to give this outbound request a route.

**Can a subnet be public while new instances receive only private addresses?** Yes. A direct route to the internet gateway makes the subnet public. The subnet here has `map_public_ip_on_launch = false`. For this direct IPv4 design a specific instance must also get a public IPv4 address or Elastic IP to use the gateway.

**Why can local services still work?** The VPC's local route for `10.21.0.0/16` is more specific than `0.0.0.0/0`. In this example, traffic to another address in the VPC takes the local route. Reaching that address alone says little about external connectivity.

## What we verified

These checks ran in an isolated copy of the learner's Terraform files.

- Terraform validation passed for the network module and the development root. The three existing mocked tests passed. They cover naming and subnet calculation, a rejected environment typo, and automatic public IP assignment.
- A temporary mocked root plan reported five additions, zero changes and zero deletions. The five resources were the VPC, subnet, internet gateway, route table and association. The default route is a block inside the table.
- An additional temporary test used a mocked AWS provider to generate IDs. It checked the VPC references, the default route target and the subnet association. The test passed. Pointing the association at a different table in the disposable copy made the same test fail.
- The temporary test is separate from the three tests in the learner's module. No AWS resources were deployed. Live connectivity remains unverified.

For a refresher, see [AWS subnet route tables](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-route-tables.html) and [how internet gateways work](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html).
