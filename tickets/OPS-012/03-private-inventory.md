# OPS-012 · Private inventory service

The developer says the inventory API works. Before accepting that claim, ask which URL they tested and where the request started. A service can answer a request from its own server and still fail the load balancer’s health check.

## What we verified

- Terraform formatting and validation passed. A refreshed plan found no changes across 18 managed resources using the existing client address.
- In Mumbai, the t3.micro was stopped in the application subnet, with no public IPv4 address. Its only security group was the application group. IMDSv2 tokens were required. The encrypted 8 GiB gp3 root disk was attached and set to delete on termination.
- The deployed EC2 user data matched the script rendered from the learner’s files. Bash syntax passed. The script enables the systemd service for future boots. Its 30-minute shutdown command runs in the first-boot script, so manually manage costs on later starts.
- Tan reported the expected first-boot output before stopping EC2. Both console output queries returned an empty buffer on review. The following results came from a separate local test of the actual Python handler.
- At this point the target group still probes HTTP on the traffic port, path `/`, expecting 200. There were no load balancers or registered targets in the lab. A live target-health diagnosis is still pending.

| Local GET request | Observed result |
| --- | --- |
| `/` | 301 with Location set to `/inventory` |
| `/inventory` | 200, keyboard, stock 12, release v2.3 |
| `/inventory?item=keyboard` | 200, same body |
| `/ready` | 200 with ready true |
| `/missing` | 404 |

## Five interview answers

**1. Does a successful localhost request prove that the ALB can connect?** No. Run `ss -lntp` on the host. A bind to `127.0.0.1:8080` accepts only local loopback connections. Our process binds to `0.0.0.0:8080`. Next check the private address, the registered port and the ALB-to-instance security group rules. A request to the host’s own IP still does not test the path from the ALB.

**2. How did the code reach an isolated server?** Terraform read the Python file on the operator’s machine. It rendered the file into a shell script and supplied the script as EC2 user data. Cloud-init ran the script on first boot. The AMI already contained Python. The service manager starts the installed application on later boots. Keep credentials out of user data and state.

**3. Can an EC2 launch succeed while the application fails?** Yes. An instance can pass infrastructure checks while a Python process crashes. Check the boot log for script errors, the service state, the listening socket and a real GET request. If host access is available, use `systemctl status inventory` and `journalctl -u inventory -b`. In this isolated lab, boot diagnostics go to the EC2 system console.

**4. What happens when the application changes?** With `user_data_replace_on_change = true`, changing the embedded application changes the user data and plans a replacement. A one-instance service can go down during that operation. For production, start new capacity, confirm readiness, shift traffic, drain old connections and keep a rollback option.

**5. Will a 301 pass the current probe?** No. The application redirects the root path. The configured probe accepts only 200, so a 301 would explain a response-code mismatch. Confirm the target reason before changing the probe. A readiness path should reflect the service’s ability to take work. This lab’s readiness response is static and cannot detect database failures. Always check a real customer request as well.

[AWS user data and first boot](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html) · [ALB health checks](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html) · [Target health reason codes](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/check-target-health.html)
