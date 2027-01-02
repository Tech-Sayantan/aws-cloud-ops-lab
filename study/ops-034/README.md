# API Gateway · The Lambda test passed. Why did the customer get 502?

[Course index](../../README.md) · [OPS-034 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/35) · [Companion code](order_api.py)

[Trace the request](#1-follow-one-request) · [Read the evidence](#2-find-the-last-thing-you-know-worked) · [Understand the error](#3-read-the-event-like-a-python-dictionary) · [Run the code](#4-see-the-failure-and-fix-in-code) · [Console and CLI](#5-where-to-look-on-call) · [Recovery](#6-make-one-correction-then-challenge-it) · [Interview](#7-interview-practice)

**Interview study.** No AWS setup is required. The incident and logs are simulated. The Python example reproduces the input mismatch locally. It does not produce an actual API Gateway response.

At 09:10 the release engineer changes an integration and publishes a Lambda version. At 09:14 support says customers cannot see the shipping status of an order. A developer runs the Lambda test in the console. Green. They ask you to check the network.

Before opening the VPC console, ask **what exact request did the green test send?** By the end you'll be able to explain why the answer changes the entire investigation.

## 1. Follow one request

Suppose the customer taps *Track order*. The client sends `GET /staging/orders/A17` to the API's standard AWS hostname.

```text
Client with an access token
  → API Gateway selects the staging stage
  → route GET /orders/{id} matches, id becomes A17
  → the route's authorizer checks the token and required scope
  → the integration constructs an event and invokes a Lambda alias
  → the handler looks up A17 and returns a result
  → API Gateway turns the result into an HTTP response
```

A **stage** names the deployed version of an API configuration. Two stages can point to different deployments. If automatic deployment is disabled, a saved configuration change may still be waiting for [deployment to that stage](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-stages.html). A custom domain can also map a path to a stage. Check that mapping before deciding which route was called.

A **route** pairs a method with a path. A GET for an order and a POST to create one can have different handlers and permissions. An **integration** tells API Gateway what to call and how to package the request. A Lambda **alias** such as `staging` points at a function version, possibly with weighted routing during a rollout. Deploying the API and publishing the function are separate changes. You can get one right and the other wrong.

This lesson uses an **HTTP API** with Lambda proxy integration and payload format `2.0`. AWS also has a REST API product, with different configuration and [feature choices](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-vs-rest.html). Check which one you have before copying commands. The `apigatewayv2` CLI commands here are for the HTTP API. We use HTTP API access logs and Lambda logs.

## 2. Find the last thing you know worked

These are the observations from the fictional incident. Both requests used the same client identity, stage and time window. Both routes require a valid token in this case.

| Observation | What it proves | What remains open |
| --- | --- | --- |
| `GET /health` returns 200 | The client reached the API and this route worked. | A different route can use another integration. |
| `GET /orders/A17` returns 502 | The customer saw a gateway failure. | The status alone does not identify the faulty line. |
| The access log has `routeKey=GET /orders/{id}`, `status=502` and `requestId=gw-7f` | The intended route matched. | Did this request enter Lambda? |
| A matching function invocation logged `gateway_id=gw-7f`, then `KeyError: 'httpMethod'` | The handler ran and tried to read a missing key. | Which side changed the event format? |

How could we match these IDs? The old function logged `event["requestContext"]["requestId"]` when it entered the handler. That value came from the gateway. Lambda has its own invocation ID. They are different. If the application never logged the gateway ID, use the integration request ID and available trace data. A similar timestamp alone is weaker evidence.

A thrown function error or malformed proxy response can result in [HTTP 502](https://docs.aws.amazon.com/lambda/latest/dg/services-apigateway-errors.html). A function can also intentionally return its own status. The reason we blame the input contract here is the matching exception and the release diff.

## 3. Read the event like a Python dictionary

The console test supplied this tiny input.

```json
{"version": "1.0", "httpMethod": "GET"}
```

The request that failed looked like this abbreviated version of [order-v2.json](order-v2.json).

```json
{
  "version": "2.0",
  "routeKey": "GET /orders/{id}",
  "pathParameters": {"id": "A17"},
  "requestContext": {"requestId": "gw-7f", "http": {"method": "GET"}}
}
```

Look for the word `GET` in both. It still exists. Its address changed. The integration was switched to [payload format 2.0](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-develop-integrations-lambda.html), while the released code still read a version 1 field.

```python
# Old expression
method = event["httpMethod"]

# Expression for the version 2 event above
method = event["requestContext"]["http"]["method"]
```

Each pair of brackets opens one level. Start at `event`, enter `requestContext`, enter `http`, then read `method`. Reading a missing key raises `KeyError`. A manual Lambda test bypasses the stage, authorization and real event construction, so an old test can stay green indefinitely.

**Would you default a missing method to GET?** That could silently reinterpret a request. Choose the supported format explicitly, validate the contract and alert on unexpected inputs. Keep a sample of the actual gateway event shape in CI, stripped of private data.

## 4. See the failure and fix in code

Optional, from the repository root. Python 3 only. No credentials or network access.

```bash
cd study/ops-034
python3 -B replay.py
python3 -B -m unittest -v
```

[replay.py](replay.py) isolates the old line, catches the expected exception for demonstration, then calls the corrected handler. The output includes these three lines, with a correlation log just before the last one.

```text
Old fixture -> GET
Old code with v2 input -> KeyError: 'httpMethod'
Fixed handler -> 200 {"id": "A17", "status": "shipped"}
```

Now open [order_api.py](order_api.py). Here is the part that decides what to return once the route has matched.

```python
order_id = (event.get("pathParameters") or {}).get("id")
if not order_id:
    return response(400, {"error": "missing order ID"})
if order_id not in ORDERS:
    return response(404, {"error": "unknown order"})
return response(200, {"id": order_id, "status": ORDERS[order_id]})
```

- `pathParameters` holds the values captured from the URL. `or {}` handles a missing or null dictionary. We can now return a deliberate error instead of crashing on `None.get`.
- A missing ID is invalid input to this handler. An ID that exists in the URL but has no order is a different problem. A URL missing the whole segment can fail at route matching before this code runs.
- `ORDERS` is a tiny dictionary of fictional records. A real handler must check that this caller is entitled to this particular order. A valid token alone cannot establish ownership.
- `response()` sets the HTTP status and content type, then uses `json.dumps` to turn the payload into a string for the explicit proxy response. The caller should receive a JSON object after one decode. Returning an application error as HTTP 200 can hide failures on the dashboard.

[Seven tests](test_order_api.py) cover the old assumption, success, the control route, missing and unknown IDs, the wrong method and a mismatched event version. A handler test cannot prove that AWS has deployed the right version, accepted a token or granted invoke permission.

## 5. Where to look on call

In **API Gateway → APIs**, select the HTTP API in the incident Region. Match the stage, deployment, route and integration target. Check which authorizer and scopes apply. Under **Monitor → Logging** inspect the stage's access-log destination and format. In CloudWatch Logs, search the incident window for the request ID. Log the [gateway fields](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-logging-variables.html) you will need, including request ID, route, status and integration error. Avoid raw tokens and customer payloads. Enabling logging today cannot reconstruct yesterday's missing records.

These optional **read-only** commands are for an existing authorized environment. Run in Bash. They discover the actual API ID and stop if it is ambiguous. The case uses the name `northstar-orders` in Mumbai. A missing API is expected in an empty sandbox.

```bash
(
  set -eu
  export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
  aws sts get-caller-identity --query Arn --output text
  ids=$(aws apigatewayv2 get-apis \
    --query "Items[?Name=='northstar-orders' && ProtocolType=='HTTP'].ApiId" \
    --output text)
  set -- $ids
  if [ "$#" -ne 1 ] || [ "$1" = "None" ]; then
    echo "Expected one authorized orders HTTP API. Stopping."
    exit 1
  fi
  api=$1
  aws apigatewayv2 get-stage --api-id "$api" --stage-name staging \
    --query '{Auto:AutoDeploy,Deployment:DeploymentId,Log:AccessLogSettings.DestinationArn}'
  aws apigatewayv2 get-routes --api-id "$api" \
    --query 'Items[].[RouteKey,AuthorizationType,Target]' --output table
  aws apigatewayv2 get-integrations --api-id "$api" \
    --query 'Items[].[IntegrationId,PayloadFormatVersion,IntegrationUri]' --output table
)
```

The route target looks like `integrations/abc123`. Match its suffix to the integration ID, then check the payload version and function alias. Those listings describe the current configuration. Compare the stage deployment ID, release record and a fresh request to establish what is actually serving traffic. Keep identifiers private.

## 6. Make one correction, then challenge it

If customers are affected and the previous pair of gateway deployment and Lambda version is still safe, restore that tested combination. If the new format is intentional, ship the corrected handler behind a reviewed version and move traffic gradually. Watch integration errors, function errors and end-to-end latency. Stop the rollout if errors increase. Preserve the previous compatible pair for rollback.

A fresh request for A17 must return **200 and the expected order status**. The control route must stay healthy. An unknown order must give the intended 404. A request without authorization must still fail. Confirm the same request in both logs. That last negative check protects against a tempting shortcut, disabling the authorizer.

## 7. Interview practice

**Why does a direct Lambda invocation work while the API fails?**

“I'd compare the exact event formats and versions. The manual test used a top-level method. The deployed integration sent a nested method. A correlated exception identified the mismatch. I'd recover a compatible pair, then test through the actual stage.”

**What if there is no invocation log?**

“I'd verify log delivery, Region, time window and alias first. Next I'd check the route, [JWT authorizer](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-jwt-authorizer.html) and integration error. An expired token can be rejected before invocation. A denied invoke can also leave the handler untouched. Missing logs alone cannot separate those cases.”

**Which IAM permission would you change?**

“Only after seeing a permission error. For the usual Lambda proxy setup I'd inspect the [Lambda resource policy](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-troubleshooting-lambda.html) for API Gateway, the correct source ARN and the intended alias. The function execution role governs what code can call after it starts. Giving it broad permissions won't repair a denied invocation.”

**What changes if users report 429 during a sale?**

“I'd check [gateway throttling](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-throttling.html), request bursts, the route settings and downstream capacity. I'd compare gateway rejections with Lambda throttles before raising limits. Clients should back off with jitter. Retrying a write needs an idempotency strategy.”

**What would you add to the next deployment?**

“A versioned fixture for each supported payload, a response-format assertion and an authenticated smoke test through the deployed URL. I'd keep a negative authorization check and compare the release against a working control route.”

**Recall test.** Close this page. Explain why an HTTP 502 and a passing Lambda test can coexist. Give the one observation that proves the handler ran. Then say what you would check if that observation were missing.
