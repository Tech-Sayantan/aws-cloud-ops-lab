# Where did the request stop?

Four interview walkthroughs. The same customer can report “the site is down” when the failure happens at four different points. Listen for a certificate warning, an HTTP response, a connection timeout or a loss of service across a Region.

## OPS-011

[Full study guide](../study/ops-011/README.md) · [Runnable example](../study/ops-011/demo.py)

### The old address works. The staging address gives a certificate warning.

Imagine renaming a site on Friday. The developer shows you the new DNS record and says the change worked. On Monday a tester sends a screenshot of a certificate warning. The app logs contain no request for the new address. Would you restart the application?

| What we tested on one local HTTPS listener | What happened |
| --- | --- |
| `inventory.northstar.example` | HTTP 200 on `/inventory` |
| `inventory.staging.northstar.example` | Hostname mismatch during TLS verification |

The temporary test certificate covered `*.northstar.example`. The star can stand for **one name between dots**. In the first row it replaces `inventory`. In the second row it would have to replace `inventory.staging`, which contains two names. That explains [the mismatch](https://docs.aws.amazon.com/acm/latest/userguide/acm-certificate-characteristics.html). The client stopped before sending an HTTP request. The reproduction was local. The AWS evidence below is simulated.

**Follow the failed request in AWS.**

1. [Route 53](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-to-elb-load-balancer.html) sends both names to the same Application Load Balancer. That answers “where should I connect?”
2. The browser includes the new name in the TLS handshake using Server Name Indication (SNI). The HTTPS listener on port 443 has only the wildcard certificate. The browser checks the names on the certificate it actually receives.
3. AWS Certificate Manager (ACM) in Mumbai has an issued certificate for the exact staging name. It is missing from the listener. The [ACM validation CNAME](https://docs.aws.amazon.com/acm/latest/userguide/dns-validation.html) proves control of the name and supports renewal. It does not attach a certificate to the load balancer.

**Interviewer — Why would a valid, issued certificate still give a warning?**

“I'd compare the certificate the client received with the certificate attached to the endpoint it reached. Here the staging certificate exists in the right Region, but the listener never offered it. I'd [add it to the listener's certificate list](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/https-listener-certificates.html), keep the old certificate available and verify both names with fresh connections. Each must pass hostname, date and trust checks and return the expected inventory response.”

**Would you accept a successful `curl -k` test?** No. It skips the identity check that failed. A successful request after skipping that check cannot prove the warning is fixed.

## OPS-074

[Full study guide](../study/ops-074/README.md) · [Runnable example](../study/ops-074/demo.py)

**Who rejected the invoice upload?** In this simulated incident, customers can still view invoices. Uploading a PDF to `POST /invoices` started returning 403 after an edge policy change.

CloudFront receives the request. AWS WAF can inspect it there, before CloudFront forwards it to an Application Load Balancer (ALB) and the application. A customer sees a [403 through CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/http-403-permission-denied.html) whether WAF blocked the upload or the application denied access.

**Start with one failed request.** Support gives us its UTC timestamp and request ID. For that same request the [WAF log](https://docs.aws.amazon.com/waf/latest/developerguide/logging-fields.html) shows `httpSourceName=CF`, `action=BLOCK` and `terminatingRuleId=RequireJson`. The change extended a rule requiring JSON from one API to every POST. Invoice uploads legitimately use `multipart/form-data`.

This explains why viewing invoices still works. The new rule checks POST requests. It also tells us why changing the customer's permissions would be wasted effort. The application never got to evaluate them.

**Interview question — How would you fix this safely?**

“I'd restore the JSON rule's intended API scope with security approval. I'd keep the other protections active and confirm a permitted customer can upload and retrieve a test invoice. Then I'd send an approved non-JSON test request to the JSON-only API and confirm that rule still blocks it.”

**What if WAF logged `ALLOW`?** I'd trace the same request through the ALB and application logs. An application authorization denial for that request would move the investigation to the user's permissions. Missing logs alone prove little.

## OPS-093

[Full study guide](../study/ops-093/README.md) · [Runnable example](../study/ops-093/demo.py)

**The package name resolves. Why does installation time out?** In this simulated case, a new EC2 instance at `10.10.1.8` resolves `packages.northstar.internal` to `10.20.2.9`. Its package manager times out connecting to TCP port 443. VPC peering shows `Active`.

DNS supplied an address. Before HTTPS can check the certificate, the client needs a reply to its first TCP packet. Look at the route table actually associated with each subnet.

| Direction | Simulated evidence |
| --- | --- |
| Client to repository | The client subnet routes `10.20.2.0/24` through the peer. The repository receives the connection attempt. |
| Repository to client | The repository subnet has no route covering `10.10.1.8`. Its reply cannot get back. |

**Interview question — How would you distinguish a routing problem from a certificate error?**

“A timeout alone leaves several possibilities. Here the request reached the repository and the return route is missing. I'd restore the [peer route](https://docs.aws.amazon.com/vpc/latest/peering/vpc-peering-routing.html) for the approved client subnet `10.10.1.0/24` in Terraform. If both routes existed, I'd check the security groups and both directions of the subnet ACLs. A certificate trust error would mean we reached the TLS exchange.”

For proof, a fresh private instance should download metadata and install the expected signed package using only the internal repository. Check the bootstrap log, confirm an unrelated service remains blocked and verify no internet route was added. A warm package cache could conceal the failure.

**Can a third VPC use this peer as a shortcut?** No. [Peering is one-to-one](https://docs.aws.amazon.com/vpc/latest/peering/vpc-peering-basics.html). Connecting A to B and B to C gives A no route through B to C.

## OPS-077

[Full study guide](../study/ops-077/README.md) · [Runnable example](../study/ops-077/demo.py)

**The standby homepage loads. Can we declare recovery?** In this simulated regional outage, customers need to create an order and retrieve its receipt. A static homepage could pass while the database rejects every write.

The business sets two [recovery objectives](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/disaster-recovery-dr-objectives.html). RTO limits how long customers can wait for service. RPO limits how far back the recovered data can fall.

| Simulated UTC timeline | Calculation | Decision |
| --- | --- | --- |
| Service fails at 10:00. An external customer check completes at 10:43. | 43 minutes to recover | Within the 60-minute RTO |
| The last verified consistent order and receipt data is from 09:48. | 10:00 minus 09:48 gives 12 minutes of potential data loss | Within the 15-minute RPO |

**Interview question — What must happen before you change Route 53?**

“If the primary cannot recover within our target, the incident lead authorizes failover. I'd have the database owner confirm the recovery point and prevent writes to the old primary before promoting the standby. I'd verify credentials, KMS decryption and S3 receipt access. If these checks fail, I'd hold traffic. After the DNS change I'd place and retrieve a test order through the customer hostname.”

**Why can't you just switch DNS back?** Some clients cache addresses, and the old database now lacks new orders. Keep the recovery Region as the sole writer. Reconcile missing transactions, sync changes back, pause writes for a final consistency check and transfer write ownership once. Then switch traffic back and repeat the order check. If reconciliation fails, stay in the recovery Region. The 12-minute window still needs an order-by-order review.
