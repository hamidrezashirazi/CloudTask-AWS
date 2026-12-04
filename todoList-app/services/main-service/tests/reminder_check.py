"""Tests setReminder.py with mocked DynamoDB + EventBridge Scheduler."""
import datetime
import importlib
import json
import os
import sys

os.environ.update(AWS_DEFAULT_REGION="us-west-1", AWS_REGION="us-west-1",
                  AWS_ACCESS_KEY_ID="x", AWS_SECRET_ACCESS_KEY="x", TODO_TABLE="TodoTable",
                  REMINDER_TOPIC_ARN="arn:aws:sns:us-west-1:123456789012:cloudtask-reminders",
                  SCHEDULER_ROLE_ARN="arn:aws:iam::123456789012:role/sched")
from moto import mock_aws
import boto3

A, B = "aaaa", "bbbb"
res = []
def check(n, got, want):
    res.append(got == want); print(f"{'PASS' if got == want else 'FAIL'}  {n}: got {got}, want {want}")

def ev(sub, path, body):
    return {"routeKey": "T", "pathParameters": path, "body": json.dumps(body) if isinstance(body, dict) else body,
            "requestContext": {"requestId": "r", "authorizer": {"jwt": {"claims": {"sub": sub}}}}}

with mock_aws():
    ddb = boto3.client("dynamodb")
    ddb.create_table(TableName="TodoTable", BillingMode="PAY_PER_REQUEST",
                     AttributeDefinitions=[{"AttributeName": "todoID", "AttributeType": "S"}],
                     KeySchema=[{"AttributeName": "todoID", "KeyType": "HASH"}])
    ddb.put_item(TableName="TodoTable", Item={"todoID": {"S": "t1"}, "userID": {"S": B}, "title": {"S": "Finish report"}})
    sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
    m = importlib.import_module("setReminder")
    sch = boto3.client("scheduler")
    call = lambda e: (lambda r: (r["statusCode"], json.loads(r["body"])))(m.lambda_handler(e, None))

    la = datetime.datetime.now(datetime.timezone.utc).astimezone(__import__("zoneinfo").ZoneInfo("America/Los_Angeles"))
    future = (la + datetime.timedelta(days=1)).strftime("%Y-%m-%dT09:00")
    past = (la - datetime.timedelta(days=1)).strftime("%Y-%m-%dT09:00")

    s, b = call(ev(B, {"userID": B, "todoID": "t1"}, {"remindAt": future}))
    check("owner sets reminder", s, 201)
    g = sch.get_schedule(Name="todo-t1")
    check("schedule expression", g["ScheduleExpression"], f"at({future}:00)")
    check("schedule timezone", g["ScheduleExpressionTimezone"], "America/Los_Angeles")
    check("target is SNS topic", g["Target"]["Arn"], os.environ["REMINDER_TOPIC_ARN"])
    check("message includes title", g["Target"]["Input"], "CloudTask reminder: Finish report")
    check("self-deletes", g.get("ActionAfterCompletion"), "DELETE")

    later = (la + datetime.timedelta(days=2)).strftime("%Y-%m-%dT10:30")
    check("re-set replaces", call(ev(B, {"userID": B, "todoID": "t1"}, {"remindAt": later}))[0], 201)
    check("updated expression", sch.get_schedule(Name="todo-t1")["ScheduleExpression"], f"at({later}:00)")
    check("still one schedule", len(sch.list_schedules()["Schedules"]), 1)

    check("A via B path -> 403", call(ev(A, {"userID": B, "todoID": "t1"}, {"remindAt": future}))[0], 403)
    check("A via own path -> 404", call(ev(A, {"userID": A, "todoID": "t1"}, {"remindAt": future}))[0], 404)
    check("missing task -> 404", call(ev(B, {"userID": B, "todoID": "nope"}, {"remindAt": future}))[0], 404)
    check("past time -> 400", call(ev(B, {"userID": B, "todoID": "t1"}, {"remindAt": past}))[0], 400)
    check("garbage time -> 400", call(ev(B, {"userID": B, "todoID": "t1"}, {"remindAt": "banana"}))[0], 400)
    check("bad tz -> 400", call(ev(B, {"userID": B, "todoID": "t1"}, {"remindAt": future, "timezone": "Mars/Base"}))[0], 400)
    check("tz path traversal -> 400", call(ev(B, {"userID": B, "todoID": "t1"}, {"remindAt": future, "timezone": "../../etc/passwd"}))[0], 400)
    check("non-string -> 400", call(ev(B, {"userID": B, "todoID": "t1"}, {"remindAt": 123}))[0], 400)
    check("bad JSON -> 400", call(ev(B, {"userID": B, "todoID": "t1"}, "{nope"))[0], 400)
    check("> 1 year -> 400", call(ev(B, {"userID": B, "todoID": "t1"}, {"remindAt": "2030-01-01T09:00"}))[0], 400)
    check("attacks created no schedules", len(sch.list_schedules()["Schedules"]), 1)

print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
