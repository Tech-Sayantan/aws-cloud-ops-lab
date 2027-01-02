# OPS-074 · CloudFront and AWS WAF · Who rejected the invoice upload?

[Course index](../../README.md) · [OPS-074 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/75) · [Quick revision](../../interview/network.md#ops-074) · [Worked example](#5-replay-the-mistake-and-reason-through-the-fix) · [Interview practice](#7-interview-practice)

A customer can open every invoice in the portal. As soon as she attaches a PDF and clicks **Upload**, she gets **403 Forbidden**. Support has already asked her to log out and back in. The next person suggests giving her more permissions. You are on call. What would you ask for before touching her account?

This is a simulated Northstar incident. The examples use invented request data. You can work the case offline without a distribution, credentials or a real invoice.

## 1. Understand what changed between the two clicks

Imagine watching the browser's Network tab. Find the row for the failing request. The browser can load a page successfully and then make a separate request when you press a button. Reading the first green row can send you in the wrong direction.

| Operation | Method and path | Request content type | Result |
| --- | --- | --- | --- |
| View invoices | `GET /invoices` | No body | 200 |
| Upload a PDF | `POST /invoices` | `multipart/form-data; boundary=demo` | 403 |
| Submit an order | `POST /api/orders` | `application/json` | 201 |

A **method** tells the server what kind of operation you want. The **path** selects where to send it. The **Content-Type** header tells the receiver how to read the body. The order endpoint expects structured JSON. An upload form can send several pieces together, perhaps an invoice number and a PDF. The boundary tells the receiver where one piece ends and the next starts. The PDF part can have its own `application/pdf` type inside the form.

Take a moment to predict the effect of a rule requiring every POST to declare JSON. It would leave both successful rows alone. It would reject precisely the request the customer needs. That's a useful hypothesis. We still need evidence that such a rule actually fired.

## 2. Walk the request from the browser to the code

```text
Browser
   |
   v
CloudFront distribution + AWS WAF web ACL
   |  if the request is permitted and forwarded
   v
Application Load Balancer (ALB)
   |
   v
Invoice application -> user permissions -> storage
```

A CloudFront **distribution** is the configuration for serving your site through AWS edge locations. A **behavior** connects a path pattern to an origin, the server behind CloudFront. It also controls which HTTP methods are accepted. A distribution that serves GET and HEAD successfully may still reject POST. Check which behavior actually matches `/invoices` and review the [method settings for custom origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/RequestAndResponseBehaviorCustomOrigin.html).

A **web ACL** is the set of inspection rules attached to the distribution. AWS WAF evaluates them in [priority order](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-processing-order.html), lowest number first. A matching `BLOCK` ends the evaluation. A matching `COUNT` records a match and lets evaluation continue. A terminating `ALLOW` lets the request through that web ACL and skips later rules. That last point matters when someone proposes an emergency allow rule at the top. [AWS WAF explains the actions here](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-rule-actions.html).

The ALB can return a response from a listener rule or send the request to an application target. The application can deny a user access to another customer's invoices. All these paths can produce the same visible status. Even CloudFront headers on an error only tell us the request passed through CloudFront. [AWS lists several possible sources of a CloudFront 403](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/http-403-permission-denied.html).

## 3. Investigate one failed upload

Ask support for the UTC time, hostname, method, path, status and response request ID. Keep the redacted content type. Leave out tokens, cookies, invoice contents and full browser exports. Our sample failure happened at 09:14:07 UTC on `portal.northstar.example`. Its synthetic CloudFront request ID is `demo-upload-17`.

**Find the right configuration.** In CloudFront, open the distribution for the hostname. Under **Behaviors**, check the path, allowed methods and origin. Find its associated web ACL under **Security**. In AWS WAF choose the CloudFront scope and open that ACL's logging configuration. You want the destination and any filters that discard records.

The following optional, read-only commands make the same comparison in an authorized account. The Python exercise below needs none of them.

```bash
aws cloudfront list-distributions --profile sandbox \
  --query 'DistributionList.Items[].{ID:Id,Hosts:Aliases.Items,ACL:WebACLId}' \
  --output json

aws wafv2 list-web-acls --profile sandbox \
  --scope CLOUDFRONT --region us-east-1 \
  --query 'WebACLs[].{Name:Name,ID:Id,ARN:ARN}' --output table
```

For WAFv2, match the ACL ARN shown by CloudFront to the WAF result. An ARN is AWS's full identifier for the resource. CloudFront is global. [Its WAF API calls use us-east-1](https://docs.aws.amazon.com/cli/latest/reference/wafv2/get-web-acl.html), even when the ALB runs in Mumbai. An ALB can also have a separate regional web ACL. Keep the two investigations distinct.

**Read the decision.** Suppose WAF logging goes to CloudWatch Logs. In Logs Insights choose the ACL's log group, set a short time window around the failure and look up the request. This query assumes JSON fields are available and the sample ID has been replaced with the one being investigated.

```text
fields @timestamp, httpSourceName, httpSourceId, httpRequest.requestId,
       httpRequest.httpMethod, httpRequest.uri, action, terminatingRuleId
| filter httpRequest.requestId = "demo-upload-17"
| sort @timestamp asc
```

Our simulated row reads as follows.

```text
CF  EDEMO  demo-upload-17  POST  /invoices  BLOCK  RequireJson
```

`CF` identifies CloudFront as the protected service. The distribution, request ID, time, method and URI agree. `BLOCK` gives the outcome. `terminatingRuleId` names the rule that ended evaluation. In a managed rule group, inspect the nested group record too to find the matching inner rule. Compare the [WAF log fields](https://docs.aws.amazon.com/waf/latest/developerguide/logging-fields.html) with [CloudFront's request ID fields](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logs-reference.html).

We now have direct evidence that this upload stopped before the origin. A missing application log by itself would have been weak evidence. Log delivery can lag, filters can exclude events, or we could be looking at the wrong target.

## 4. Follow the other branch if the evidence changes

What if the same edge record had said `ALLOW`? First check the matching CloudFront behavior. If the request was forwarded, follow it into the ALB access logs using a deliberately propagated correlation ID where available. Otherwise narrow by time, hostname, method, path and trace information. IDs created independently by different services may differ. If several requests fit, reproduce with one approved test request that you can trace.

| Evidence for the matching request | What I would check next |
| --- | --- |
| ALB `elb_status_code=403`, `target_status_code=-` | Inspect `actions_executed`, fixed responses and regional WAF logs. No target response is recorded. |
| ALB `target_status_code=403` | The target returned 403. Check its reverse proxy and application authorization logs for the exact reason. |
| No edge log found | Check ACL association, logging destination, filters and delivery time. Keep the cause open. |

Read the [ALB access log field definitions](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-access-logs.html) when ownership is unclear. A 403 from a target can be produced by a proxy in front of the code. Granting a database role at this point would still be a guess.

## 5. Replay the mistake and reason through the fix

Security confirms the original requirement. Only `POST /api/orders` requires JSON. A recent change removed the path condition. In plain logic the intended block is this.

```text
method equals POST
AND path equals /api/orders
AND declared media type is missing or different from application/json
```

All three conditions must hold. The path check is what protects the upload workflow from an unrelated rule. In a real policy, review exact path matching, how the application normalizes paths and how missing headers are handled. The application must still parse and validate the body. A header is a claim made by the sender.

From the repository root, run [demo.py](demo.py) and its [tests](test_demo.py) with Python 3.9 or later.

```bash
cd study/ops-074
python3 -B demo.py
python3 -B -m unittest -v test_demo
```

Each `Request` holds the information we need about one click. `replay` splits the header at the first semicolon so an optional parameter such as `charset=utf-8` stays separate from the media type. `broad=True` simulates the broken rule. When it is false, the path must match too. The first `return` ends processing immediately on a block. Only a permitted request reaches the permission check.

Read these selected results from left to right.

```text
All POSTs
Upload PDF       403  BLOCK RequireJson   never reached
No permission    403  BLOCK RequireJson   never reached
Only POST /api/orders
Upload PDF       201  ALLOW               invoice saved
No permission    403  ALLOW               permission denied
Wrong format     403  BLOCK RequireJson   never reached
```

Notice the second user still gets a 403 after the fix. This is the correct outcome for that user. The layer making the decision has changed. The script models a single custom rule and a few application checks. It doesn't parse a multipart upload or implement the WAF matching engine.

## 6. What evidence would close this ticket?

Restore the path condition in the reviewed policy, keep the other protections enabled and test the exact previous failure in staging. Check the deployed rule and priority against the reviewed change. [AWS recommends testing WAF changes](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing.html) before enforcing them. A count-only candidate can help estimate impact while existing protections stay in place.

1. An authorized customer uploads a harmless sample PDF, retrieves it and confirms it belongs to the correct invoice. A success page alone could hide a failed save.
2. An unauthorized account still receives a denial from the application. Confirm it created no file.
3. An approved plain-text test against the JSON-only endpoint still gets blocked by `RequireJson`. A valid JSON order still works.
4. Watch outcomes by route and rule during rollout. If the control weakens or unrelated requests start failing, restore the last known good reviewed policy, repeat the checks and keep the incident open.

## 7. Interview practice

**“The response says CloudFront. Why are you looking at the application?”**

“CloudFront can pass an origin error back to the browser. I'd find the matching WAF decision first. If WAF allowed it, I'd check the CloudFront behavior and follow a forwarded request to the ALB and target logs.”

**“Only some customers complain. Doesn't that prove an IAM issue?”**

“I'd compare what they actually did. Here everyone viewing invoices succeeds and people uploading PDFs fail. The method and content type explain the split. A matching WAF block means those uploads never reached the permission check.”

**“The WAF dashboard shows a spike in matches. Is that proof?”**

“I need the action and request ID. A count rule can match thousands of requests and allow evaluation to continue. I'd identify the terminating decision for one affected upload.”

**“Why avoid an early allow rule for invoices?”**

“An allow action could skip later protections. I'd narrow the JSON requirement to the API that owns it, then test the permitted upload and the protected order endpoint.”

**“Your fix worked, yet total 403s didn't reach zero. Would you roll back?”**

“I'd separate expected denials from failed customer work. If legitimate uploads complete and the remaining denials match deliberate controls, zero would be the wrong target. I'd roll back if the change caused new failures or weakened protection.”

**Self-check.** Hide the output and predict the two decisions for the unauthorized upload before and after the change. If you can explain why the status stays the same while its source changes, you can defend this diagnosis in an interview.
