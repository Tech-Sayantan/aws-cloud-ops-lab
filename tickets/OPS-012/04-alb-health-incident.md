# OPS-012 · Why did an unhealthy target still serve inventory?

[Ticket #13](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/13) · [Target groups](01-inventory-target-group.md) · [Routes and security groups](02-network-and-security-groups.md) · [Python and systemd](03-private-inventory.md)

**The puzzle.** You are on call for Northstar. The AWS console shows one registered target, zero healthy targets and a red status. You send a request through the load balancer and get the correct inventory. Would you close the incident?

Keep that question in mind. A status of 200 is meaningful only when you know which request produced it.

## What actually happened in the AWS lab

The following observations came from the running lab in Mumbai. Both HTTP tests used the public ALB hostname from the permitted client. The requests did not automatically follow redirects. The AWS target-health query was a separate source of evidence.

| Evidence | Before the change | After the change |
| --- | --- | --- |
| Registered target | One private EC2 instance on TCP 8080 | Same instance and port |
| Health probe | HTTP GET `/`, accept 200 | HTTP GET `/ready`, accept 200 |
| Target health | `unhealthy`, `Target.ResponseCodeMismatch`, response 301 | `healthy` |
| Customer GET `/` | 301, Location `/inventory` | Same redirect |
| Customer GET `/ready` | 200, `{"ready": true}` | Same response |
| Customer GET `/inventory` | 200, keyboard, stock 12, release v2.3 | Same response |

The target-health service reported `Health checks failed with these codes: [301]`. The customer request returned this actual response body before and after recovery.

```json
{"item": "keyboard", "stock": 12, "release": "v2.3"}
```

The incident we demonstrated was a **false unhealthy classification**. We saw no failed inventory request in these samples. We did not measure historical error rates or establish a customer outage.

## 1. Follow one customer request

An Application Load Balancer (ALB) understands HTTP. Think of the three decisions it needs to make on a request. Where do I accept the connection? Which group should receive the request? Which registered server in that group can handle it?

```text
Allowed client
    │  HTTP GET /inventory on port 80
    ▼
Internet-facing ALB in two public subnets
    │  Listener on 80 → default forward action
    ▼
Inventory target group, type instance
    │  ALB node opens a backend connection to private IP on port 8080
    ▼
Python service on EC2 in an isolated subnet
    └── JSON with release v2.3 and stock 12

Separate probe from each ALB node
    └── HTTP GET / on the registered traffic port → 301
```

**Listener.** This is the front door of the ALB. Our HTTP listener accepted traffic on port 80. In a production HTTPS design, a listener on 443 could terminate TLS using an ACM certificate. The backend protocol and port are a separate choice.

**Listener rule.** A rule selects an action. Ours forwarded requests to the inventory target group. A larger application might select a different group for an orders hostname or path. A listener can also redirect or send a fixed response. That matters when deciding which component generated a redirect.

**Target group.** This is configuration and a collection of registered destinations. It describes how to reach the targets and how to check their health. It is not another server that the packet passes through. The ALB node makes the network connection to the selected target.

**Registration.** Creating a target group leaves it empty. Registering an EC2 instance ID tells the ALB where to send traffic. Our registered port was 8080. The health check used `traffic-port`, which follows the port chosen for that registration.

**Availability.** Two ALB subnets in different Availability Zones allowed the load balancer to operate in two zones. We had only one application instance. If that process stopped, there would be no second copy to answer. A multi-zone load balancer alone cannot give a single backend redundancy.

## 2. Separate the network from the HTTP decision

The browser opens one connection to the ALB. The ALB opens another to the instance. Ask who initiated each connection before describing security group rules.

| Connection | Required permission in our lab |
| --- | --- |
| Browser → ALB | ALB group permits inbound TCP 80 from the approved client /32 |
| ALB → application | ALB group permits outbound TCP 8080 to the app group |
| Application receives the request | App group permits inbound TCP 8080 from the ALB group |
| Application replies | Security group connection tracking permits the response |

The app group had zero outbound rules. The service could still reply on the connection the ALB initiated. An application calling a new external API would need an appropriate route and egress permission. A private target does not need a NAT Gateway to reply to an ALB in the same VPC. The VPC local route handles that hop. A custom network ACL is stateless, so check the return direction and ephemeral ports too. [AWS guidance on ALB security groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-update-security-groups.html)

**Why did we leave the firewall alone?** For this target, this port and this probe, AWS received a valid HTTP status. A blocked TCP connection would not have produced that 301. That single fact moved the investigation toward the URL and response contract. It does not prove every client, port and path is reachable.

## 3. Why the health decision failed

An ALB periodically contacts each target directly. This check does not enter through the public listener and follow the customer's listener rules. The target group defines the probe.

| Setting | Lab value | What it means |
| --- | --- | --- |
| Protocol and port | HTTP, traffic port | Speak HTTP to the target on 8080 |
| Path | `/` initially | Ask for the application root |
| Matcher | 200 | Only this status counts as success |
| Interval | 15 seconds | Approximate time between checks from a node |
| Timeout | 5 seconds | Maximum time allowed for a response to that probe |
| Unhealthy threshold | 2 | Consecutive failed checks to remove a previously healthy target from normal selection |
| Healthy threshold | 2 | Consecutive passing checks required for an unhealthy target to recover |

The service deliberately redirects `/` to `/inventory`. A browser follows the Location header and shows inventory. The health check judges the status returned for its configured URL. The first response is 301, and the matcher accepts 200. Increasing the timeout cannot turn a completed 301 into a 200.

For a previously unhealthy target, expect consecutive successful probes before recovery. Do not promise exactly 30 seconds. The update can occur between probes, and nodes do not all probe at the same moment. A newly registered target also has a different initial health transition. [AWS health-check settings and transitions](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html)

### Why did the customer still get 200?

Normally the ALB selects healthy targets. When all registered targets in a target group are unhealthy across enabled zones, the ALB can **fail open** and send traffic to those targets. Our only target could still serve `/inventory`. That combination explains what we saw.

Try three variations aloud.

1. **One healthy target and one unhealthy target.** With the usual settings and the healthy target available, expect normal selection of the healthy target.
2. **Only unhealthy targets, but the applications still work.** Requests can succeed under fail-open routing, as in this lab.
3. **An empty target group.** There is no destination to select. Check registration and listener forwarding when investigating an ALB-generated 503.

Fail-open routing cannot revive an application that has crashed. It also cannot bypass a network block. [AWS fail-open behaviour](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html) · [ALB error diagnosis](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-troubleshooting.html)

## 4. How to investigate this incident yourself

These are repeatable diagnostics for a running copy of the lab. The original stack was destroyed. Its Terraform outputs are empty now. Do not recreate it just to read the notes.

### Begin with the console

1. In **EC2 → Load Balancers**, choose the inventory ALB. Check that it is active, internet-facing and enabled in the expected zones. Under **Listeners and rules**, follow port 80 to the exact target group. Similar names can lead you to the wrong group.
2. In **EC2 → Target Groups → Targets**, confirm the instance and registered port. Read both health status and the description. Record the raw error code before changing anything.
3. Open **Health checks**. Compare the protocol, port, path, success codes and timing to the route the developer actually tested.
4. In **EC2 → Instances**, compare the target ID, subnet and attached group with the intended server. Check the ALB and EC2 security group rules in both directions when there is evidence of a connection problem.
5. For boot problems, use **Actions → Monitor and troubleshoot → Get system log**. Our first-boot script sent diagnostics there. The later console read returned an empty buffer, so we cannot claim a recovered copy of those logs.

### Reproduce the AWS view from the lab directory

```bash
export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
TG_ARN=$(terraform output -raw target_group_arn)
ALB_DNS=$(terraform output -raw alb_dns)

aws elbv2 describe-target-groups --target-group-arns "$TG_ARN" \
  --query 'TargetGroups[0].{Protocol:Protocol,Port:Port,Probe:HealthCheckPath,ProbePort:HealthCheckPort,Success:Matcher.HttpCode,Interval:HealthCheckIntervalSeconds,Timeout:HealthCheckTimeoutSeconds}'

aws elbv2 describe-target-health --target-group-arn "$TG_ARN" \
  --query 'TargetHealthDescriptions[].{Port:Target.Port,State:TargetHealth.State,Reason:TargetHealth.Reason,Detail:TargetHealth.Description}' \
  --output table
```

The first command asks what AWS is supposed to test. The second asks what AWS observed. An empty list means there are no registered targets. An `initial` state means the first assessment might still be underway. When you see `unhealthy`, the reason code determines the next branch of investigation.

### Send three different HTTP requests

```bash
curl -i --max-time 10 "http://$ALB_DNS/"
curl -i --max-time 10 "http://$ALB_DNS/ready"
curl -i --max-time 10 "http://$ALB_DNS/inventory"
```

- `-i` prints headers and the body, including a redirect destination.
- `--max-time 10` bounds each client request. It does not change the ALB probe timeout.
- Leave off `-L` for the first investigation. Following the redirect can make the final response appear successful while hiding the initial mismatch.
- Use GET when reproducing a GET probe. `curl -I` sends HEAD. Our Python handler implements GET, so a HEAD request could mislead you.
- Read the JSON. The correct item, stock and release provide better business evidence than a 200 alone.

These requests test the public listener from the allowed client. A production probe uses a target-specific Host header and can bypass public listener behaviour. To approximate it on an authorised Linux target, first identify the listening interface and inspect the service.

```bash
sudo ss -lntp
systemctl status inventory --no-pager
sudo journalctl -u inventory -b --no-pager -n 40
ip=$(hostname -I | awk '{print $1}')
curl -i --max-time 5 -A 'ELB-HealthChecker/2.0' "http://$ip:8080/"
curl -i --max-time 5 -A 'ELB-HealthChecker/2.0' "http://$ip:8080/ready"
```

On this single-interface lab image, the first address is the private IPv4 address. On a machine with several addresses, use the address the ALB targets. A web server that only recognises the customer hostname may send the probe to its default virtual host. That can return an unexpected 404, 301 or 403. These host commands are diagnostic examples for a server with authorised access. No SSH or Session Manager access was added for this investigation. [AWS probe Host header details](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-troubleshooting.html)

## 5. Choose a correction and prove it

We had three facts. The root redirect was intentional, `/ready` returned 200 and the customer endpoint returned the expected release. Changing the probe URL was the smallest correction consistent with all three.

| Candidate change | Reasoning |
| --- | --- |
| Change the path to `/ready` and keep 200 | Tests an explicit readiness contract and preserves the customer redirect. Selected. |
| Accept the whole range 200–399 | Could classify an unwanted redirect to a login or maintenance page as healthy. Use broader matchers only with a documented contract. |
| Increase the timeout | Useful for a genuinely slow check. Here the server had already answered. |
| Open port 8080 to the internet | Adds exposure. The ALB already received an HTTP response. |
| Restart the instance | A restart would load the same code and reproduce the same redirect. |

**Actual recovery.** The final review changed only the live lab target group's `HealthCheckPath` to `/ready` using the Elastic Load Balancing API. Polling showed the target transition from unhealthy to healthy. We repeated the same three HTTP requests. The application still redirected the root and returned the same stock and release. No change to the listener, application or security groups was required.

**What to put in Terraform for a lasting deployment.** The learner's local `main.tf` still has the original fault for replay. In a retained environment, commit the following change inside `aws_lb_target_group.inventory`, review the in-place update and apply it through the normal deployment path.

```diff
-    path                = "/"
+    path                = "/ready"
     matcher             = "200"
```

A normal Terraform plan can propose undoing a live fix if the configuration still describes the old value. Here the stack was disposable. We refreshed and reviewed a destroy plan after the API change, then removed the stack. No permanent Terraform fix was applied. [Terraform planning and refresh](https://developer.hashicorp.com/terraform/cli/commands/plan)

Use these commands to wait and verify the user journey in a running lab.

```bash
aws elbv2 wait target-in-service --target-group-arn "$TG_ARN"
aws elbv2 describe-target-health --target-group-arn "$TG_ARN" \
  --query 'TargetHealthDescriptions[].{Port:Target.Port,Status:TargetHealth.State}'
curl -i --max-time 10 "http://$ALB_DNS/inventory"
```

If the waiter times out, read target health again. Compare the new reason to the original. A different failure is a new clue. In a production rollout, agree on a rollback condition first. If the new endpoint causes healthy capacity to fall, restore the last known working probe or roll back the incompatible release. The already-broken root check in this lab would be a poor rollback destination.

## 6. What changes in production?

A good readiness endpoint answers a narrow question. Can this particular instance take a useful request now? The response should be quick, predictable and safe to call repeatedly. It should avoid returning credentials, detailed exceptions or customer data.

Our `/ready` always returns true. That makes the exercise easy to reason about. It would miss a stale cache, a broken database connection pool or incorrect stock. A real service could check whether it has loaded configuration and completed local startup. Be careful about making every probe query a shared database. A single shared outage could make all instances fail together and add a burst of extra database work.

A useful way to reason about these checks is to separate liveness, readiness and the customer journey. Liveness asks if the process can make progress. Readiness asks if this copy should receive traffic now. A customer check asks if a particular business operation actually works. During startup a process may be alive while its caches are still loading. During a database outage a process may still be alive while every inventory lookup fails. Restarting all copies in that situation could make recovery slower. An ALB health check affects traffic selection. Replacing an instance requires a separate mechanism, for example an [Auto Scaling group configured to use load balancer health](https://docs.aws.amazon.com/autoscaling/ec2/userguide/health-checks-overview.html).

Separate three questions in monitoring.

| Question | Evidence to inspect |
| --- | --- |
| Does the ALB have serving capacity? | `HealthyHostCount` and `UnHealthyHostCount` by load balancer, target group and zone. Check registered capacity too. |
| Which layer produced errors? | Compare `HTTPCode_ELB_5XX_Count` with `HTTPCode_Target_5XX_Count`. In access logs compare `elb_status_code` and `target_status_code`. A missing target status needs more investigation. |
| Can the customer complete the operation quickly? | Time a synthetic inventory request and check its content. Compare it with `TargetResponseTime` and request volume. Target response time ends when the target starts sending response headers, so the full client experience can take longer. |

If the issue is intermittent, correlate the deployment time with application logs and target health transitions. Optional ALB health check logs can capture individual probe failures in S3. They were not enabled in this exercise. [CloudWatch ALB metrics](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-cloudwatch-metrics.html) · [ALB access log fields](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-access-logs.html) · [Health check logs](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-health-check-logs.html)

## 7. Interview practice

### A one-minute answer in your own words

> In an AWS lab I deployed a Python inventory service on a private EC2 instance behind an internet-facing ALB. The single registered target was unhealthy even though we retrieved the expected inventory through the ALB. The target-health reason showed an HTTP 301 where the check expected 200. The root URL deliberately redirected to the inventory page. We verified that the readiness endpoint returned 200 and changed only the probe path. We confirmed the target recovered and repeated the customer request, including the stock value and release. I learned why all-unhealthy fail-open routing can conceal a bad health check and why an application response and a target-health result answer different questions.

Use the facts you can defend. The live correction and final checks were completed with assistance. This was a lab exercise. We did not establish the impact of a production outage.

### Change one fact at a time

**What if the reason had been `Target.Timeout`?** First check the registered port and `ss -lntp`. A process bound only to loopback will fail remote requests. Compare local and private-IP response times. Check ALB egress, target ingress and network ACLs. A healthy TCP path with a slow application can also time out. Do not increase the timeout until you understand which stage is slow.

**What if the ALB returns a 503?** Identify the responding layer from access logs and metrics. If the ALB generated the 503, follow the listener rule and inspect registration and usable targets. If the target generated it, inspect the application's logs and dependencies. The mere presence of red health indicators does not establish the source of the 503.

**What if a browser gets 200 and the health checker gets 403?** Compare the exact paths, Host header, authentication requirements and virtual host. A browser can carry cookies. An ALB probe will not sign in as a user. Provide a narrowly scoped readiness route that reveals minimal information and keep protected business endpoints protected.

**What if target health is green but checkout is slow?** Compare client latency, request rate and target response latency over the same period. Correlate one slow request with application traces, thread or connection pool waits, database latency and downstream calls. A static readiness result proves very little about those dependencies.

**Why keep the backend private if the ALB is public?** It gives clients one intended entry point. Direct access to port 8080 could bypass listener rules or controls at the ALB. Restrict ingress to a dedicated ALB security group and review which resources can attach it.

**What could have prevented the configuration mismatch?** Build a release test that calls the exact probe path without following redirects and checks the expected status. Separately call the real inventory path and validate its response body. After deployment, inspect target health before shifting customer traffic. Unit tests alone do not exercise the deployed security groups and target registration.

**Which result would change your mind?** If the probe received a 200 but the target remained unhealthy, I would confirm the target ID and port, check the health state across zones and wait for the configured consecutive successes. I would then compare actual probe logs with the request I manually sent. The manual request might have reached a different server.

### Practise without looking

Draw the two TCP connections. Explain how a 301 narrows the diagnosis. Then answer the same problem with a timeout, a 403 and an empty target group. End each answer with the observation that would make you abandon your first hypothesis. [AWS target reason codes](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/check-target-health.html)

## 8. Teardown and evidence

The reviewed Terraform destroy plan selected only the 21 managed resources in OPS-012. The final result was **0 added, 0 changed, 21 destroyed**. Local state held zero managed resources and zero outputs.

Independent AWS checks in Mumbai showed the instance terminated and the ALB, listener and target group absent. The root volume, snapshots of that volume, three recorded interfaces, subnets, internet gateway, route tables, security groups and VPC were absent. No matching NAT gateway, VPC endpoint or tagged Elastic IP remained. The shared course KMS key and other projects were outside the teardown.

A terminated instance can still appear in an EC2 query. Check its state and separately look for retained EBS volumes and load balancers. Stopping EC2 by itself would have left other chargeable resources in place.

[Next ticket · OPS-017, high CPU and slow inventory responses](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/18)
