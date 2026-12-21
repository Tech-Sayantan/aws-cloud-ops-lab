# OPS-015 · What did AWS create with the VPC?

[Session Manager incident #16](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/16) · Network setup in Mumbai

## Start with one question

**If outbound traffic is allowed, can a server reach AWS Systems Manager?** We need to check both permission and a network path. The initial VPC gives us a way to see the difference before we launch a server.

The first inventory was empty. After creating `northstar-lab-vpc` with **VPC only**, we verified the following in `ap-south-1`. Its state was `available`, its IPv4 range was `10.15.0.0/16`, and it was a custom VPC tagged `Lab=OPS-015`. That range runs from `10.15.0.0` through `10.15.255.255`.

| Console view | What we found | How to read it |
| --- | --- | --- |
| Route tables | One main table. Its only active route was `10.15.0.0/16 → local`. | An address inside the VPC has a local route. There is no route for an external IPv4 destination. |
| Security groups | One default group. Its inbound source was its own group ID. Outbound allowed all IPv4 destinations. | A network interface using this group can receive traffic from another interface using the same group. Being in the same VPC alone does not meet that rule. |
| Network ACLs | One default ACL. Rule 100 allowed IPv4 traffic in both directions. | AWS checks the lowest rule numbers first. The final deny applies only if no earlier rule matches. |
| Subnets and gateways | Zero subnets, zero attached internet gateways and zero NAT gateways. | We still need a subnet for the instance. We also need a path to the AWS service endpoints. |

The VPC was associated with DHCP options. DNS resolution was enabled and DNS hostnames were disabled. These are separate settings. Successful name resolution by itself cannot establish a connection.

## Read the route table

In **VPC → Your VPCs**, select the lab VPC. Follow the main route table link and open **Routes**. To inspect the same entry from the terminal, use the existing lab profile in the same Region.

```bash
vpc_id=$(aws ec2 describe-vpcs --profile sandbox --region ap-south-1 \
  --filters Name=tag:Name,Values=northstar-lab-vpc Name=tag:Lab,Values=OPS-015 \
  --query 'Vpcs[0].VpcId' --output text)

aws ec2 describe-route-tables --profile sandbox --region ap-south-1 \
  --filters "Name=vpc-id,Values=$vpc_id" Name=association.main,Values=true \
  --query 'RouteTables[].Routes[].{Destination:DestinationCidrBlock,Target:GatewayId,State:State}' \
  --output table
```

The first command finds the VPC. The second selects its main table. Read the destination as “where is the packet going?” and the target as “where should AWS send it?” A future subnet will use the main table unless explicitly associated with a different one.

## Interview check

**Would opening inbound SSH on port 22 fix a missing route to Systems Manager?**

No. A standard Session Manager session relies on SSM Agent initiating outbound HTTPS connections. I would check DNS, routing and outbound access to the service endpoints. I would also check the agent and its AWS credentials. Opening inbound SSH cannot supply that path.

This checkpoint establishes the network baseline. No EC2 or Session Manager failure has been reproduced yet.

[AWS route tables](https://docs.aws.amazon.com/vpc/latest/userguide/RouteTables.html) · [Default security group](https://docs.aws.amazon.com/vpc/latest/userguide/default-security-group.html) · [Default network ACL](https://docs.aws.amazon.com/vpc/latest/userguide/default-network-acl.html) · [SSM Agent troubleshooting](https://docs.aws.amazon.com/systems-manager/latest/userguide/troubleshooting-ssm-agent.html)
