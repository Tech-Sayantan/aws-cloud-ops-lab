# OPS-011 · Route 53, ACM and ALB · The staging URL gives a certificate warning

[Course index](../../README.md) · [OPS-011 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/12) · [Quick revision](../../interview/network.md#ops-011) · [Worked example](#5-prove-the-correction-locally) · [Interview practice](#7-interview-practice)

**Study only.** The AWS incident is simulated. We can reproduce the certificate failure and recovery locally without an AWS account, a registered domain or a change to your computer's trust settings.

It's Monday morning. A developer says, “I changed the address on Friday. Both names go to the same load balancer. Why does the browser trust one and reject the other?”

| Address requested | Result |
| --- | --- |
| `https://inventory.northstar.example/inventory` | 200 OK |
| `https://inventory.staging.northstar.example/inventory` | Certificate hostname mismatch |

The application team sees no new request in its logs. A teammate suggests restarting the servers. Before you approve that, ask **did the browser ever send an HTTP request?**

## 1. Follow the browser

Imagine you enter the second URL. Four things need to work, in order, for a new connection in this example.

```text
1. DNS       Which address should I connect to?
2. TCP       Can I reach that address on port 443?
3. TLS       Can the server prove its identity for this hostname?
4. HTTP      Can I ask for /inventory and get the right response?
```

**Route 53** is the DNS service here. An [alias record](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-to-elb-load-balancer.html) points each name to an Application Load Balancer (ALB). The browser gets one or more addresses. A successful lookup has answered only the first question.

An ALB **listener** waits for a connection on a configured port. Here an HTTPS listener accepts traffic on 443. During the TLS handshake the browser supplies the name it wants using **Server Name Indication**, usually shortened to SNI. This lets the listener choose a certificate before it can read an encrypted HTTP request.

A certificate is the server's signed statement of identity. **AWS Certificate Manager (ACM)** holds the certificates in our example. The ALB presents one. The browser checks, among other things, whether it trusts the chain of issuers, whether the certificate is within its validity period and whether the requested name is covered.

Only after those checks succeed does this client send `GET /inventory`. The ALB can then read its HTTP host and path rules, select a target group and forward to the application. You now have a reason to postpone checking Nginx. The error occurred at step 3.

## 2. Read the name one dot at a time

The certificate the client received lists `*.northstar.example` in its **Subject Alternative Name** (SAN) extension. The SAN lists names that a client can match. Start at the right of the hostname and cross out the part that is already fixed.

```text
Certificate     [ one label ] . northstar . example
Old name        [ inventory ] . northstar . example    fits
New name   inventory . staging . northstar . example    two labels remain
```

Your shell might match several dots when you type a file wildcard. [ACM wildcard certificates](https://docs.aws.amazon.com/acm/latest/userguide/acm-certificate-characteristics.html) cover one subdomain level. The star cannot absorb `inventory.staging`. The bare name `northstar.example` has no label in that position, so it fails too.

Two certificates could cover the new URL. One names `inventory.staging.northstar.example` exactly. Another lists `*.staging.northstar.example` and could also serve `billing.staging.northstar.example`. If only inventory needs a new name and a matching certificate is already available, reuse that exact one.

**Predict the result.** Would `*.staging.northstar.example` also cover `staging.northstar.example`? No. The wildcard still needs one label. A certificate can list both names separately as SANs.

## 3. Investigate the endpoint the customer actually reached

In a real incident record the full hostname, timestamp, network location and exact client error. A laptop on a VPN may resolve a different address from a phone. Start where the failure occurred.

The following commands are optional references for a hostname you operate. The training names use the reserved `.example` suffix and cannot be tested through public DNS. Run the blocks in the same Bash terminal.

```bash
printf 'Enter the approved hostname without https or a path > '
read -r host
dig +short "$host" A
dig +short "$host" AAAA
curl -sS -i --connect-timeout 5 --max-time 12 "https://$host/inventory"
```

`dig` shows addresses. Compare both IP families if some clients work and others fail. The ALB's addresses can change. Inspect the actual alias target before blaming two different IP answers. `curl` verifies the hostname by default. Note whether you received any HTTP status at all.

To see the certificate chosen for this name, use OpenSSL 3 with an appropriate trust store.

```bash
openssl s_client -connect "${host}:443" -servername "$host" \
  -verify_hostname "$host" -verify_return_error -showcerts </dev/null
```

- `-connect` selects the network destination. `-servername` supplies the SNI name. Omitting it can make a test exercise a different certificate.
- `-verify_hostname` asks the client to check the name. `-verify_return_error` makes a verification failure stop the handshake.
- `-showcerts` asks for the certificates the server sent. Strict verification can stop before you see the leaf certificate, the one representing the site.

To read the leaf certificate's names even during a mismatch, inspect it separately.

```bash
openssl s_client -connect "${host}:443" -servername "$host" -showcerts </dev/null |
  openssl x509 -noout -subject -issuer -dates -ext subjectAltName
```

The second command decodes the first certificate. Look for the exact name or a matching wildcard in `X509v3 Subject Alternative Name`. This inspection alone cannot establish trust. Use the strict test above to verify the connection. A missing intermediate can produce a trust error even with a correct name. Check the failing client's clock and trust store too.

Here is how to separate common observations.

| Evidence | Most useful next check |
| --- | --- |
| No DNS answer | Check authoritative zone, record and resolver view. |
| Address resolves, TCP times out | Check listener, reachability, security groups and subnet ACLs. |
| TLS hostname mismatch | Compare the requested name with the SANs on the certificate presented. |
| Verification fails on an unknown issuer | Inspect the served chain and client trust anchors. |
| HTTP 503 received over verified HTTPS | TLS worked on this request. Examine the ALB action, target registration and health. |

A browser warning and an HTTP 503 need different investigations even if users describe both as “the site is down.”

## 4. Reconcile the AWS configuration

Our fictional evidence is deliberately awkward. Both Route 53 aliases point to the same Mumbai ALB. Both certificates are valid today. ACM says `ISSUED` for the exact staging name. The listener has only the original wildcard.

**Why isn't ACM helping?** Issuance means the certificate exists. The listener still needs to be configured to present it. There are two DNS records people often mix up. The alias sends users to the ALB. The [validation CNAME](https://docs.aws.amazon.com/acm/latest/userguide/dns-validation.html) demonstrates control of a domain for ACM and supports renewal. Removing that CNAME can break future renewal without immediately breaking traffic.

| Console | Question to answer |
| --- | --- |
| Route 53 → Hosted zones → record | Does the affected name point to the intended ALB, including the correct public or private zone? |
| EC2 → Load Balancers → Listeners and rules → HTTPS 443 → Certificates | Which certificate is the default? Which other certificates can this listener present? |
| Certificate Manager → Certificates | Is the required name listed, is the certificate issued and in date, and is it in the [ALB's Region](https://docs.aws.amazon.com/acm/latest/userguide/acm-regions.html)? |

Read-only CLI equivalents below use Mumbai and a sandbox profile. Paste only identifiers from your authorized environment. Check the identity before continuing. A Route 53 record name ends in a dot.

```bash
export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
aws sts get-caller-identity --query Arn
printf 'Hosted zone ID > '
read -r zone
aws route53 list-resource-record-sets --hosted-zone-id "$zone" \
  --query "ResourceRecordSets[?Name=='$host.'].[Type,AliasTarget.DNSName,ResourceRecords]"
printf 'ALB name > '
read -r lb
alb=$(aws elbv2 describe-load-balancers --names "$lb" \
  --query 'LoadBalancers[0].LoadBalancerArn' --output text)
listener=$(aws elbv2 describe-listeners --load-balancer-arn "$alb" \
  --query 'Listeners[?Port==`443` && Protocol==`"HTTPS"`].ListenerArn | [0]' --output text)
aws elbv2 describe-listener-certificates --listener-arn "$listener" \
  --query 'Certificates[].[IsDefault,CertificateArn]' --output table
printf 'Candidate ACM certificate ARN > '
read -r cert
aws acm describe-certificate --certificate-arn "$cert" \
  --query 'Certificate.{Names:SubjectAlternativeNames,Status:Status,Expires:NotAfter,UsedBy:InUseBy}'
```

The first ARN identifies the load balancer. The second selects its HTTPS listener. If there is no matching listener, stop there. Compare its certificate ARNs with the ACM candidate. A certificate in use on some other listener does nothing for the one serving this request.

## 5. Prove the correction locally

Start at the repository root. The demo and its tests use Python 3.9 or newer. The optional handshake below also needs OpenSSL 3.

```bash
cd study/ops-011
python3 -B demo.py
python3 -B -m unittest -v
```

Read [demo.py](demo.py). Its small model separates **what the server offers** from **what the client accepts**. Here is the key question in the name check.

```python
labels = name.lower().split(".")
allowed = pattern.lower().split(".")
if not all(labels) or "*" in name or len(labels) != len(allowed):
    return False
if allowed[0] == "*":
    return labels[1:] == allowed[1:]
return labels == allowed
```

First make the labels comparable. Reject an empty label, a wildcard in the requested host or a different number of labels. When the certificate starts with a star, `[1:]` skips the first label on each side. All remaining labels must match. Otherwise compare the full names.

`receive` starts with the default wildcard. The corrected scenario supplies the exact staging name in the additional list. These two names have disjoint coverage. Real [ALB selection](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/https-listener-certificates.html) also handles overlapping certificates. Never use our small model to implement certificate verification in an application.

**Optional real handshake.** In the same directory, with the OpenSSL 3 command available, run the following.

```bash
python3 -B handshake.py
```

[handshake.py](handshake.py) generates two temporary certificates. Only the test client trusts them. Two connected local sockets carry real TLS without opening a public port. Before the change the server offers the wildcard. Afterward an SNI callback selects the staging certificate for the new name. The client keeps verification enabled in both runs.

```text
before inventory.northstar.example ('HTTP/1.0 200 OK', True)
before inventory.staging.northstar.example ('hostname mismatch', False)
after inventory.northstar.example ('HTTP/1.0 200 OK', True)
after inventory.staging.northstar.example ('HTTP/1.0 200 OK', True)
```

The Boolean tells you whether the server saw the HTTP request. The failed handshake explains the missing application log. This experiment uses a private test trust store. Public issuance, AWS DNS and ALB configuration are still case evidence.

## 6. Recover without breaking the old URL

For this incident, [add the exact certificate](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/listener-update-certificates.html) to the existing listener's certificate list in the configuration that owns it. Preserve the old default. Review that only the intended attachment changes. Do not delete the previous certificate or turn off verification.

Test both names from the original client network with fresh connections and the normal trust settings. Check the SANs, expiry, expected response body and any unexpected redirects. Watch errors during rollout. If the change has an unintended effect, revert the attachment, keep customers on the working original address and investigate before trying again.

## 7. Interview practice

**ACM says issued. Why do browsers disagree?** “I would check what the browser actually received. A correct certificate might be in another Region, on another listener or simply absent from this listener. The SAN on the served certificate settles the hostname question.”

**Can you just change the HTTP Host header?** “The listener chooses the certificate during TLS, before it can read the HTTP header. I need a client test that preserves the requested hostname and SNI.”

**Why does it work when I add `-k` to curl?** “That suppresses certificate verification. It can help identify which check was bypassed, but it cannot demonstrate that a browser can trust the endpoint.”

**Why might one client still fail after the fix?** “I'd compare DNS answers, SNI support, proxy behavior, client clock and trust store. An older client without SNI receives the default certificate. I would reproduce the failing path before replacing anything.”

**What would you add to deployment checks?** “An HTTPS check for both customer names that checks the certificate and a known response body, plus expiry monitoring. A healthy ALB target can coexist with a broken customer-facing certificate.”

**Close the page and explain it.** Which record gets the browser to the ALB? Which one helps ACM prove domain control? At which step could the browser stop before the app reads a single byte of HTTP?
