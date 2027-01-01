# OPS-012 · Checkpoint 2 · Who starts the connection?

Northstar will put an inventory service behind an internet-facing Application Load Balancer (ALB). The team wants a browser to reach the service through the load balancer while keeping the server private. Before deploying either one, we checked both halves of the path.

## What we verified in Mumbai

Tan added 15 Terraform resources to the original VPC and target group. All 17 managed resources were present. Formatting and validation passed. A fresh plan returned exit code 0 using the same client IPv4 address as the deployed rule. That confirms agreement with the saved address. Recheck your public IP after changing Wi-Fi or VPN.

| What we checked | Live result |
| --- | --- |
| Public subnets | `10.12.1.0/24` in ap-south-1a and `10.12.2.0/24` in ap-south-1b. Both explicitly use the public route table with an active default route to the attached internet gateway. |
| Application subnet | `10.12.10.0/24` in ap-south-1a. Its own route table has only `10.12.0.0/16 → local`. |
| Subnet settings | Automatic public IPv4 assignment is off on all three subnets. All three use the default network ACL with allow rules for IPv4 in both directions. |
| ALB security group | One inbound TCP 80 rule from the configured client /32 and one outbound TCP 8080 rule to the application group. |
| Application security group | One inbound TCP 8080 rule from the ALB group. Zero outbound rules. |
| Target group | Instance targets, HTTP 8080, health check on `/` using the traffic port, success code 200. No registrations or associated load balancers. |
| Deployment boundary | Zero instances, load balancers or network interfaces in this VPC at review. The network configuration is verified. End-to-end requests are still untested. |

The 15 additions were three subnets, one internet gateway, two route tables, one internet route, three route table associations, two security groups and three security group rules. The default VPC resources that AWS creates automatically are separate from this Terraform count.

## Think in two connections

```text
Browser starts a connection  → ALB listener TCP 80
ALB starts a new connection  → EC2 private address TCP 8080
ALB starts a health probe    → EC2 private address TCP 8080, GET /
```

A browser's connection ends at the ALB. To reach a backend the ALB starts another connection, so its outbound rules matter. The target's reply belongs to that second connection. Security groups track the connection and allow the reply even when the application group has zero outbound rules. A new connection from the app to an external dependency would need its own permission and network path.

The public subnets have a route to the internet gateway. An EC2 instance with only private IPv4 still lacks the public IPv4 mapping needed to use that gateway directly. The ALB uses private addresses to reach the server through the VPC local route. No NAT is needed for that hop.

## Repeat the checks

In **VPC → Subnets**, select each subnet and compare the Route table tab with its associated table. In **EC2 → Security Groups**, inspect both directions for each group, including the destination or source group. In **EC2 → Target Groups**, compare Health checks with Targets. An empty target list means registration has yet to happen.

Run these read-only commands in the lab directory. The first command gets the VPC from the exact target group tracked by Terraform. The rule query masks the client address by showing only group references. Inspect the client CIDR privately in the console.

```bash
export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
TG=$(terraform output -raw target_group_arn)
VPC=$(aws elbv2 describe-target-groups --target-group-arns "$TG" \
  --query 'TargetGroups[0].VpcId' --output text)
aws ec2 describe-subnets --filters "Name=vpc-id,Values=$VPC" \
  --query 'Subnets[].{Subnet:SubnetId,AZ:AvailabilityZone,Range:CidrBlock,PublicIP:MapPublicIpOnLaunch}'
aws ec2 describe-route-tables --filters "Name=vpc-id,Values=$VPC" \
  --query 'RouteTables[].{Subnets:Associations[].SubnetId,Routes:Routes[].[DestinationCidrBlock,GatewayId,State]}'
aws ec2 describe-security-groups --filters "Name=vpc-id,Values=$VPC" \
  "Name=group-name,Values=ops012-alb-sg,ops012-app-sg" \
  --query 'SecurityGroups[].{Name:GroupName,ID:GroupId,In:IpPermissions[].[FromPort,UserIdGroupPairs[].GroupId],Out:IpPermissionsEgress[].[FromPort,UserIdGroupPairs[].GroupId]}'
aws elbv2 describe-target-health --target-group-arn "$TG" \
  --query 'TargetHealthDescriptions'
```

## Interview follow-ups

**The target permits 8080, but the ALB has no egress. What fails?** The ALB cannot open its connection. Expect a connectivity failure. Check both groups, the port, listening address, routes and ACLs before concluding which one failed. An HTTP response with an unexpected code would be evidence that a server actually answered that probe.

**The health check moves to 9090 while the app still serves on 8080. What changes?** Confirm the service actually listens on 9090 and answers the configured protocol and path there. Keep both traffic rules for 8080. If the change was intentional, allow ALB egress to the app group and app ingress from the ALB group on 9090. With custom stateless ACLs, check the return path too. If the change was accidental, restore the intended probe port.

**Why keep the target private?** Only the ALB needs to receive the browser's request. Referencing its dedicated security group keeps the backend boundary narrow even as ALB node IP addresses change. Review which resources can attach that security group.

[AWS internet gateway requirements](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html) · [Stateful security groups](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html) · [ALB target and health-check rules](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-update-security-groups.html)
