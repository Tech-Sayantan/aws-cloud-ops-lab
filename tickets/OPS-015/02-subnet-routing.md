# OPS-015 · Is this subnet public yet?

[Incident #16](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16) · [Previous checkpoint](01-vpc-baseline.md)

**The subnet was isolated at this checkpoint.** Its name included `public`, but the effective route table had only `10.15.0.0/16 → local`. There was no attached internet gateway or NAT gateway.

## Why were 251 addresses available?

The subnet `northstar-public-subnet-1a` was available in `ap-south-1a`. Its range was `10.15.1.0/24`. IPv4 uses 32 bits, so 8 bits vary here. That gives 2⁸ = 256 addresses, from `10.15.1.0` to `10.15.1.255`.

| Address | Purpose |
| --- | --- |
| `10.15.1.0` | Identifies the network |
| `10.15.1.1` | VPC router |
| `10.15.1.2` | Reserved by AWS. The Amazon DNS resolver for this VPC is at `10.15.0.2`, calculated from the VPC base. |
| `10.15.1.3` | Reserved for future use |
| `10.15.1.255` | Reserved broadcast address. VPCs do not support broadcast. |

That leaves `10.15.1.4` through `10.15.1.254` for allocation. The observed count was 251. An assigned private IPv4 address consumes one of these slots. [AWS subnet sizing](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html)

## Find the route an instance would use

In **VPC → Subnets**, select the subnet and open **Route table**. The subnet had no explicit route table association, so it inherited the main table. It also used the default network ACL. A CLI search for an explicit association alone can miss this inherited table. [How AWS associates route tables](https://docs.aws.amazon.com/vpc/latest/userguide/WorkWithRouteTables.html)

- Traffic to `10.15.2.20` matches the local route. A successful connection would also require a reachable destination and security rules that permit it.
- Traffic to an external address such as `1.1.1.1` had no matching route. Allowing outbound traffic in a security group cannot supply a missing route.

## Interview exercise

**An engineer attached an internet gateway to the VPC. Why can the EC2 instance still have no internet access?**

First inspect the table the subnet actually uses. A direct route to the attached gateway makes it public. For general IPv4 internet access, the usual route is `0.0.0.0/0 → internet gateway`. A dedicated table limits this routing change to the subnets explicitly associated with it.

Then check the instance. Direct IPv4 internet access through that gateway requires a public IPv4 address and permitted traffic. We observed `MapPublicIpOnLaunch = false`. This launch preference alone cannot tell us whether the subnet is public or whether an individual instance has a public address. [AWS internet gateway guidance](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html)
