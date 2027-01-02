"""Reference handler for a synthetic HTTP API v2 Lambda proxy integration."""

import json


# Fake inventory for one training tenant. No customer data or network calls.
ORDERS = {"A17": "shipped", "B20": "packing"}


def response(status, payload):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(payload),
    }


def handler(event, context):
    request = event["requestContext"]
    if event.get("version") != "2.0":
        raise ValueError("Expected HTTP API payload format 2.0")
    method = request["http"]["method"]
    route = event["routeKey"]
    # Log the route template and correlation IDs. Keep raw headers and bodies out.
    print(json.dumps({
        "gateway_id": request["requestId"],
        "lambda_id": getattr(context, "aws_request_id", "offline"),
        "route": route,
        "method": method,
    }))
    if method != "GET":
        return response(405, {"error": "method not allowed"})
    if route == "GET /health":
        return response(200, {"ready": True})
    if route != "GET /orders/{id}":
        return response(404, {"error": "unknown route"})

    order_id = (event.get("pathParameters") or {}).get("id")
    if not order_id:
        return response(400, {"error": "missing order ID"})
    if order_id not in ORDERS:
        return response(404, {"error": "unknown order"})
    return response(200, {"id": order_id, "status": ORDERS[order_id]})
