"""Authorizer check: Tasko must identify users by JWT sub (same as the REST API). Usage: python3 authorizer_check.py [src dir]"""
import datetime, importlib, importlib.util, json, os, sys, time
from zoneinfo import ZoneInfo

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
REGION, POOL, CLIENT = "us-west-1", "us-west-1_TEST", "client123"
CDN = "cdn.example.net"
os.environ.update(AWS_DEFAULT_REGION=REGION, AWS_REGION=REGION, AWS_ACCESS_KEY_ID="x", AWS_SECRET_ACCESS_KEY="x",
                  TODO_TABLE="TodoTable", TODO_TABLE_REGION=REGION, FILES_TABLE="Files", FILES_BUCKET="files-bkt",
                  FILES_BUCKET_CDN=CDN, COGNITO_USER_POOL_ID=POOL, COGNITO_CLIENT_ID=CLIENT, COGNITO_REGION=REGION,
                  REMINDER_TOPIC_ARN="arn:aws:sns:us-west-1:123456789012:rem", SCHEDULER_ROLE_ARN="arn:aws:iam::123456789012:role/s")
res = []
def check(n, got, want):
    res.append(got == want); print(f"{'PASS' if got == want else 'FAIL'}  {n}: got {got!r}, want {want!r}")

def load(sub, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SRC, sub, "handler.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

# ---------------- authorizer ----------------
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
jwk = json.loads(RSAAlgorithm.to_jwk(key.public_key())); jwk["kid"] = "k1"
auth = load("authorizer", "auth_mod")
auth._get_jwks = lambda: {"keys": [jwk]}
ISS = f"https://cognito-idp.{REGION}.amazonaws.com/{POOL}"
SUB = "79e9a9de-20c1-70db-465f-6070a097a833"
def tok(signer=key, **over):
    c = {"sub": SUB, "email": "a@example.com", "cognito:username": SUB, "aud": CLIENT, "iss": ISS,
         "token_use": "id", "exp": int(time.time()) + 600}
    c.update(over); c = {k: v for k, v in c.items() if v is not None}
    return jwt.encode(c, signer, algorithm="RS256", headers={"kid": "k1"})
def authz(t):
    r = auth.lambda_handler({"methodArn": "arn:x", "queryStringParameters": {"token": t} if t else None}, None)
    return r["policyDocument"]["Statement"][0]["Effect"], (r.get("context") or {}).get("userID")

check("valid token -> Allow", authz(tok())[0], "Allow")
check("userID is sub (matches REST API)", authz(tok())[1], SUB)
check("no token -> Deny", authz(None)[0], "Deny")
check("forged signature -> Deny", authz(tok(signer=other))[0], "Deny")
check("expired -> Deny", authz(tok(exp=int(time.time()) - 10))[0], "Deny")
check("wrong audience -> Deny", authz(tok(aud="other-client"))[0], "Deny")
check("access token -> Deny", authz(tok(token_use="access"))[0], "Deny")
check("wrong issuer -> Deny", authz(tok(iss="https://cognito-idp.us-west-1.amazonaws.com/us-west-1_EVIL"))[0], "Deny")

print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
