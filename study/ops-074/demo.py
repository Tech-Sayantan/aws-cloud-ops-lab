"""Offline replay of one custom rule and two application decisions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    case: str
    method: str
    path: str
    content_type: str = ""
    authorized: bool = True


CASES = (
    Request("View invoice", "GET", "/invoices"),
    Request("Upload PDF", "POST", "/invoices", "multipart/form-data; boundary=demo"),
    Request("No permission", "POST", "/invoices", "multipart/form-data", False),
    Request("Valid order", "POST", "/api/orders", "application/json; charset=utf-8"),
    Request("Wrong format", "POST", "/api/orders", "text/plain"),
)


def replay(request, *, broad):
    """Return the modeled HTTP status, WAF decision and application result."""
    media_type = request.content_type.partition(";")[0].strip().lower()
    in_scope = request.method == "POST" and (broad or request.path == "/api/orders")
    if in_scope and media_type != "application/json":
        return 403, "BLOCK RequireJson", "never reached"

    if not request.authorized:
        return 403, "ALLOW", "permission denied"
    if request.path == "/invoices" and request.method == "POST":
        if media_type != "multipart/form-data":
            return 415, "ALLOW", "unsupported type"
        return 201, "ALLOW", "invoice saved"
    if request.path == "/api/orders" and request.method == "POST":
        return 201, "ALLOW", "order saved"
    if request.path == "/invoices" and request.method == "GET":
        return 200, "ALLOW", "invoice viewed"
    return 404, "ALLOW", "unknown route"


if __name__ == "__main__":
    for broad in (True, False):
        print("All POSTs" if broad else "Only POST /api/orders")
        for request in CASES:
            status, edge, app = replay(request, broad=broad)
            print(f"{request.case:16} {status}  {edge:19} {app}")
