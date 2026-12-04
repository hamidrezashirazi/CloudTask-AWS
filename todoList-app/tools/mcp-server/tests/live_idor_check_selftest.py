"""Self-test for live_idor_check.run_matrix: a fake API Gateway (httpx MockTransport) routes requests
to the real main-service Lambda handlers on mocked AWS. Usage: python3 live_idor_check_selftest.py [src_dir]"""
import base64, importlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "services", "main-service", "src")
os.environ.update(AWS_DEFAULT_REGION="us-west-1", AWS_REGION="us-west-1", AWS_ACCESS_KEY_ID="x", AWS_SECRET_ACCESS_KEY="x",
                  TODO_TABLE="TodoTable", TODOFILES_TABLE="Files", TODOFILES_BUCKET="files-bkt",
                  REMINDER_TOPIC_ARN="arn:aws:sns:us-west-1:123456789012:rem", SCHEDULER_ROLE_ARN="arn:aws:iam::123456789012:role/s")
sys.path.insert(0, os.path.join(HERE, ".."))
import httpx
from moto import mock_aws
import boto3

def b64(d): return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
def jwt(sub): return f"{b64({'alg': 'none'})}.{b64({'sub': sub})}.x"

with mock_aws():
    ddb = boto3.client("dynamodb")
    ddb.create_table(TableName="TodoTable", BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[{"AttributeName": "todoID", "AttributeType": "S"}, {"AttributeName": "userID", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "todoID", "KeyType": "HASH"}],
        GlobalSecondaryIndexes=[{"IndexName": "userIDIndex", "KeySchema": [{"AttributeName": "userID", "KeyType": "HASH"}, {"AttributeName": "todoID", "KeyType": "RANGE"}], "Projection": {"ProjectionType": "ALL"}}])
    ddb.create_table(TableName="Files", BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[{"AttributeName": "fileID", "AttributeType": "S"}, {"AttributeName": "todoID", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "fileID", "KeyType": "HASH"}],
        GlobalSecondaryIndexes=[{"IndexName": "todoIDIndex", "KeySchema": [{"AttributeName": "todoID", "KeyType": "HASH"}], "Projection": {"ProjectionType": "ALL"}}])
    boto3.client("s3").create_bucket(Bucket="files-bkt", CreateBucketConfiguration={"LocationConstraint": "us-west-1"})

    sys.path.insert(0, SRC)
    mods = {}
    for n in ["getTodos", "getTodo", "addTodo", "completeTodo", "addTodoNotes", "deleteTodo", "setReminder"]:
        if os.path.exists(os.path.join(SRC, n + ".py")):
            mods[n] = importlib.import_module(n)

    routes = [("GET", r"^/dev/([^/]+)/todos$", "getTodos"), ("POST", r"^/dev/([^/]+)/todos/add$", "addTodo"),
              ("GET", r"^/dev/([^/]+)/todos/([^/]+)$", "getTodo"), ("POST", r"^/dev/([^/]+)/todos/([^/]+)/complete$", "completeTodo"),
              ("POST", r"^/dev/([^/]+)/todos/([^/]+)/addnotes$", "addTodoNotes"),
              ("POST", r"^/dev/([^/]+)/todos/([^/]+)/reminder$", "setReminder"),
              ("DELETE", r"^/dev/([^/]+)/todos/([^/]+)/delete$", "deleteTodo")]

    def gateway(req):
        for method, pat, fn in routes:
            m = re.match(pat, req.url.path)
            if req.method == method and m and fn in mods:
                auth = req.headers.get("authorization", "")
                if not auth.startswith("Bearer "):
                    return httpx.Response(401, json={"message": "Unauthorized"})
                p = auth[7:].split(".")[1]; p += "=" * (-len(p) % 4)
                sub = json.loads(base64.urlsafe_b64decode(p))["sub"]
                path = {"userID": m.group(1)}
                if m.lastindex == 2: path["todoID"] = m.group(2)
                ev = {"routeKey": f"{method} x", "pathParameters": path, "rawQueryString": req.url.query.decode(),
                      "queryStringParameters": None, "body": req.content.decode() or None,
                      "requestContext": {"requestId": "r", "authorizer": {"jwt": {"claims": {"sub": sub}}}}}
                try:
                    out = mods[fn].lambda_handler(ev, None)
                except Exception:
                    return httpx.Response(500, json={"message": "Internal Server Error"})
                return httpx.Response(out["statusCode"], content=out["body"], headers={"content-type": "application/json"})
        return httpx.Response(404, json={"message": "Not Found"})

    import live_idor_check
    with httpx.Client(transport=httpx.MockTransport(gateway)) as c:
        ok = live_idor_check.run_matrix("https://api.test/dev", jwt("aaaa-sub"), jwt("bbbb-sub"), c)
    print("RESULT:", "blocked" if ok else "vulnerable")
    sys.exit(0 if ok else 1)
