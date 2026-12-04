"""Token refresh: no AWS profile involvement, correct Cognito request, errors surfaced as data."""
import base64, json, os, sys, time
os.environ.update(CLOUDTASK_API_URL="https://api.example/dev", COGNITO_USER_POOL_ID="us-west-1_AoXUuQPRn",
                  COGNITO_CLIENT_ID="so2vl383o04v98v356c2pligl", COGNITO_REFRESH_TOKEN="REFRESH-123",
                  AWS_PROFILE="this-profile-does-not-exist")          # a broken AWS profile must not matter
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import httpx
import cloudtask_mcp_server as srv

def b64(d): return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
SUB = "79e9a9de-20c1-70db-465f-6070a097a833"
ID_TOKEN = f"{b64({'alg': 'RS256'})}.{b64({'sub': SUB, 'exp': int(time.time()) + 3600})}.sig"
state = {"cognito_ok": True, "cognito_calls": 0, "seen": None}

def handler(req):
    if req.url.host == "cognito-idp.us-west-1.amazonaws.com":
        state["cognito_calls"] += 1
        state["seen"] = (req.headers["x-amz-target"], req.headers["content-type"], json.loads(req.content),
                         "authorization" in req.headers)
        if not state["cognito_ok"]:
            return httpx.Response(400, json={"__type": "NotAuthorizedException", "message": "Refresh Token has expired"})
        return httpx.Response(200, json={"AuthenticationResult": {"IdToken": ID_TOKEN, "ExpiresIn": 3600}})
    assert req.headers["authorization"] == f"Bearer {ID_TOKEN}"
    assert req.url.path == f"/dev/{SUB}/todos"
    return httpx.Response(200, json={"todos": [{"todoID": "t1", "title": "Pick up grocery"}]})

httpx.request = lambda m, u, **kw: httpx.Client(transport=httpx.MockTransport(handler)).request(m, u, **kw)

r = srv.list_tasks()
print("list_tasks ->", r)
assert r == {"todos": [{"todoID": "t1", "title": "Pick up grocery"}]}
tgt, ctype, body, signed = state["seen"]
assert tgt == "AWSCognitoIdentityProviderService.InitiateAuth" and ctype == "application/x-amz-json-1.1"
assert body == {"AuthFlow": "REFRESH_TOKEN_AUTH", "ClientId": "so2vl383o04v98v356c2pligl",
                "AuthParameters": {"REFRESH_TOKEN": "REFRESH-123"}}
assert not signed, "request must be unsigned"
print("OK: works with a broken AWS profile; unsigned InitiateAuth with the right body")

srv.list_tasks(); srv.list_tasks()
assert state["cognito_calls"] == 1, state["cognito_calls"]
print("OK: ID token cached (1 Cognito call for 3 tool calls)")

srv._tok.update(value=None, exp=0); state["cognito_ok"] = False
r = srv.list_tasks()
print("expired refresh token ->", r)
assert r["error"] and r["stage"] == "cognito_login" and "NotAuthorizedException" in r["detail"]
print("OK: login failure reaches the model as a readable error")
print("ALL OK")
