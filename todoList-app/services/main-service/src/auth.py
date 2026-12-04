"""Shared auth helpers for the main-service handlers.

Rule: the caller's identity comes ONLY from the JWT that API Gateway already
verified (claims["sub"]). The {userID} in the URL is checked against it, never
trusted on its own.
"""
import json
import logging
import os

CORS_HEADERS = {
    'Access-Control-Allow-Origin': os.environ.get('ALLOWED_ORIGIN', '*'),
    'Access-Control-Allow-Headers': 'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token',
    'Content-Type': 'application/json',
}


def caller_id(event):
    """Cognito sub of the caller, from the verified JWT."""
    return event["requestContext"]["authorizer"]["jwt"]["claims"]["sub"]


def path_user_ok(event):
    """True only if the {userID} path parameter is the caller's own sub."""
    return (event.get("pathParameters") or {}).get("userID") == caller_id(event)


def log_request(logger, event):
    """Log the route without the full event: the raw event contains the
    Authorization header (a bearer token), which must not land in CloudWatch."""
    ctx = event.get("requestContext") or {}
    logger.info("route=%s requestId=%s", event.get("routeKey"), ctx.get("requestId"))


def respond(code, body, methods="GET, POST, DELETE"):
    headers = dict(CORS_HEADERS, **{'Access-Control-Allow-Methods': methods})
    return {"statusCode": code, "headers": headers,
            "body": body if isinstance(body, str) else json.dumps(body)}


def error(code, message):
    return respond(code, {"status": "error", "message": message})


def forbidden():
    return error(403, "forbidden")


def not_found():
    # Same answer for "does not exist" and "belongs to someone else",
    # so callers can't probe which todoIDs exist.
    return error(404, "todo not found")


def bad_request(message):
    return error(400, message)


def parse_body(event):
    """Return (dict, None) or (None, error_response)."""
    try:
        body = json.loads(event.get("body") or "{}")
    except (json.JSONDecodeError, TypeError):
        return None, bad_request("invalid JSON body")
    if not isinstance(body, dict):
        return None, bad_request("JSON body must be an object")
    return body, None
