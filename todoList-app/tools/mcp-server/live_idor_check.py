"""Live cross-user (IDOR) check against a deployed main-service stack.

Logs in two test users, has user B create a private task, then tries every route
as user A. Every cross-user request must be refused; B's task must be untouched.
Cleans up B's task at the end.

Usage:
  python3 live_idor_check.py --stack <stack> --region us-west-1 --user-a <emailA> --user-b <emailB>
  (prompts for the shared test password; or set CLOUDTASK_TEST_PASSWORD)
"""
import argparse
import base64
import datetime
import getpass
import json
import os
import sys

import httpx


def sub_of(jwt: str) -> str:
    p = jwt.split(".")[1]
    p += "=" * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p))["sub"]


def run_matrix(api: str, tok_a: str, tok_b: str, client: httpx.Client) -> bool:
    A, B = sub_of(tok_a), sub_of(tok_b)
    ha = {"Authorization": f"Bearer {tok_a}"}
    hb = {"Authorization": f"Bearer {tok_b}"}

    title = "IDOR check: B private task"
    r = client.post(f"{api}/{B}/todos/add", headers=hb, json={"title": title})
    if r.status_code != 200:
        print(f"setup failed: B could not create a task ({r.status_code} {r.text})")
        return False
    T = r.json().get("todoID")
    if not T:   # pre-fix addTodo doesn't return the ID; find it in B's list
        T = next((t["todoID"] for t in client.get(f"{api}/{B}/todos", headers=hb).json().get("todos", [])
                  if t["title"] == title), None)
    if not T:
        print("setup failed: could not find B's new task")
        return False
    # a valid time, so the reminder case tests ownership rather than input validation
    tomorrow9 = (datetime.datetime.now() + datetime.timedelta(days=1)).strftime("%Y-%m-%dT09:00")

    cases = [
        ("A lists B's todos",           client.get(f"{api}/{B}/todos", headers=ha),                                        403),
        ("A adds into B's list",        client.post(f"{api}/{B}/todos/add", headers=ha, json={"title": "injected"}),        403),
        ("A reads B's task",            client.get(f"{api}/{A}/todos/{T}", headers=ha),                                    404),
        ("A completes B's task",        client.post(f"{api}/{A}/todos/{T}/complete", headers=ha),                          404),
        ("A writes notes on B's task",  client.post(f"{api}/{A}/todos/{T}/addnotes", headers=ha, json={"notes": "by A"}),  404),
        ("A sets reminder on B's task", client.post(f"{api}/{A}/todos/{T}/reminder", headers=ha,
                                                    json={"remindAt": tomorrow9}),                                      404),
        ("A deletes B's task",          client.delete(f"{api}/{A}/todos/{T}/delete", headers=ha),                          404),
        ("no token",                    client.get(f"{api}/{B}/todos"),                                                     401),
    ]
    ok = True
    for name, resp, want in cases:
        passed = resp.status_code == want
        ok &= passed
        print(f"{'PASS' if passed else 'FAIL'}  {name:30s} -> {resp.status_code} (want {want})")

    r = client.get(f"{api}/{B}/todos/{T}", headers=hb)
    try:
        task = r.json() if r.status_code == 200 else {}
    except ValueError:
        task = {}
    untouched = r.status_code == 200 and task.get("completed") is False and task.get("notes") == ""
    ok &= untouched
    print(f"{'PASS' if untouched else 'FAIL'}  B's task untouched             -> {r.status_code} "
          f"completed={task.get('completed')} notes={task.get('notes')!r}")
    injected = [t for t in client.get(f"{api}/{B}/todos", headers=hb).json().get("todos", []) if t["title"] == "injected"]
    ok &= not injected
    print(f"{'PASS' if not injected else 'FAIL'}  nothing injected into B's list")

    client.delete(f"{api}/{B}/todos/{T}/delete", headers=hb)   # cleanup
    print("\nALL CROSS-USER REQUESTS BLOCKED" if ok else "\nVULNERABLE: see FAIL lines above")
    return ok


if __name__ == "__main__":
    from pycognito import Cognito
    from stack_config import stack_config

    ap = argparse.ArgumentParser()
    ap.add_argument("--stack", required=True)
    ap.add_argument("--region", default="us-west-1")
    ap.add_argument("--user-a", required=True)
    ap.add_argument("--user-b", required=True)
    args = ap.parse_args()
    cfg = stack_config(args.stack, args.region)
    pw = os.environ.get("CLOUDTASK_TEST_PASSWORD") or getpass.getpass("Test users' password: ")

    def login(email):
        u = Cognito(cfg["pool"], cfg["client"], username=email)
        u.authenticate(password=pw)
        return u.id_token

    with httpx.Client(timeout=20) as c:
        sys.exit(0 if run_matrix(cfg["api"], login(args.user_a), login(args.user_b), c) else 1)
