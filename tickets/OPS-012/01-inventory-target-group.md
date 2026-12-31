# OPS-012 · Checkpoint 1 · What does an empty target group tell us?

A developer says the inventory service works on the server. Support reports reduced availability. The first question to ask is which request the developer tested, from which machine and on which port. A process check, a local HTTP response, a load balancer health check and a successful customer request are different pieces of evidence.

## What we verified in Mumbai

Tan provisioned the VPC and target group and reported matching console and CLI results. A separate review compared Terraform state with EC2 and Elastic Load Balancing APIs. Formatting and validation passed. A refreshed plan found no changes.

| Property | Observed value |
| --- | --- |
| VPC | `ops012-vpc`, `10.12.0.0/16`, available |
| Target group | `ops012-inventory`, instance targets in the expected VPC |
| Traffic | HTTP on port 8080 by default |
| Health check | HTTP GET on `/` with the target's traffic port and a 200 matcher |
| Timing | 15-second interval, 5-second timeout, two consecutive failures or two recovery successes |
| Registration | Zero registered targets and zero attached load balancers |
| Network | Default security group, main route table with the local route, default ACL. No subnets, internet gateway or network interfaces. |

The exercise is still open. We have verified the configuration. There is no live load balancer or application to test at this point. The earlier redirect and database examples were simulations.

## Read it yourself

From `terraform/ops-012` on the Mac, use the same sandbox and region as Terraform.

```bash
export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
terraform fmt -check
terraform validate
terraform plan -detailed-exitcode
TG_ARN=$(terraform output -raw target_group_arn)
aws elbv2 describe-target-groups --target-group-arns "$TG_ARN" \
  --query 'TargetGroups[0].{Port:Port,Path:HealthCheckPath,CheckPort:HealthCheckPort,Success:Matcher.HttpCode,Attached:length(LoadBalancerArns)}'
aws elbv2 describe-target-health --target-group-arn "$TG_ARN" \
  --query 'TargetHealthDescriptions' --output json
```

An empty array means there are no registered targets in the selected group. First check the account, region and target group ARN. Then inspect registration, the deployment controller and which group the listener forwards to. A security group change cannot register a missing target.

## Interview reasoning

**Can an HTTPS listener on 443 forward to port 8080?** Yes. The client connects to the ALB listener. A listener rule chooses a target group. The ALB makes a separate connection to the registered target using its configured backend protocol and port. In the HTTPS example TLS terminates at the ALB. A backend using HTTP receives plaintext traffic within the VPC.

**What if the root path returns 301?** A redirect proves an HTTP server replied. Check what the root path is meant to do. If it intentionally redirects, confirm that the application's readiness path represents its ability to serve requests and use that path. A broader matcher could accept a redirect to a login page during an outage.

**How can healthy targets fail customers?** A liveness check can pass while the inventory database is unavailable. Compare the probe with a safe customer request through the same hostname and listener the customer uses. Check status, response body and latency. Use logs to identify which request failed. A shared dependency outage can affect every target, so consider the impact of making it a hard health-check dependency.

**Would a 30-second timeout fix occasional 6-second responses?** First measure the health endpoint itself. A slow business request may be unrelated. Check the target reason, logs, saturation and dependency latency. A 5-second timeout already allows one isolated miss with our two-failure threshold. Choose a timeout and thresholds against the measured distribution and the required failure detection time. A larger timeout can keep a stalled server in rotation longer.

**How do I distinguish a timeout from an error status?** A timeout means the check failed to receive a timely response. Inspect the network path, listening socket and application latency. A response-code mismatch means the target returned HTTP outside the matcher. Inspect the actual status, path, redirects and application logs.

[Health check behaviour](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html) · [Target reason codes](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/check-target-health.html) · [Target groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html)
