"""Exercise the MCP server's tools through the real MCP protocol, against a fake API."""
import asyncio, base64, json, os, sys

os.environ.update(CLOUDTASK_API_URL="https://fake.example/dev", COGNITO_USER_POOL_ID="us-west-1_x",
                  COGNITO_CLIENT_ID="c", COGNITO_REFRESH_TOKEN="r")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import httpx
import cloudtask_mcp_server as srv

def text(r):
    # SDK 2.x returns CallToolResult; 1.x returns (content, structured)
    content = r.content if hasattr(r, "content") else r[0]
    return content[0].text

SUB = "79e9a9de-20c1-70db-465f-6070a097a833"
def b64(d): return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
FAKE_JWT = f"{b64({'alg':'none'})}.{b64({'sub': SUB, 'exp': 9999999999})}.sig"
srv._token = lambda: FAKE_JWT

seen = []
def handler(req: httpx.Request):
    seen.append((req.method, req.url.path, req.url.query.decode(), req.headers.get("authorization"),
                 json.loads(req.content) if req.content else None))
    if req.url.path.endswith("/reminder"):
        return httpx.Response(404, json={"message": "Not Found"})
    if req.url.path.endswith("/add"):
        return httpx.Response(200, json={"status": "success", "todoID": "t-new"})
    return httpx.Response(200, json={"todos": [{"todoID": "t1", "title": "x"}]})

orig = httpx.request
httpx.request = lambda m, u, **kw: httpx.Client(transport=httpx.MockTransport(handler)).request(m, u, **kw)

async def main():
    tools = sorted(t.name for t in await srv.mcp.list_tools())
    print("tools:", tools)
    assert tools == ["complete_task", "create_task", "current_time", "list_tasks", "set_reminder"]
    print("current_time:", text(await srv.mcp.call_tool("current_time", {})))
    await srv.mcp.call_tool("list_tasks", {})
    await srv.mcp.call_tool("list_tasks", {"search": "report"})
    r = await srv.mcp.call_tool("create_task", {"title": "Finish report", "date_due": "2026-12-03"})
    print("create_task ->", text(r))
    await srv.mcp.call_tool("complete_task", {"todo_id": "t1"})
    r = await srv.mcp.call_tool("set_reminder", {"todo_id": "t1", "remind_at": "2026-12-03T09:00"})
    print("set_reminder (route not deployed yet) ->", text(r))
    for s in seen: print("  ", s[0], s[1], s[2] or "", "| auth ok" if s[3] == f"Bearer {FAKE_JWT}" else "| AUTH WRONG", s[4] or "")
    assert all(s[1].startswith(f"/dev/{SUB}/") for s in seen)
    assert seen[1][2] == "search=report"
    assert seen[2][4] == {"title": "Finish report", "description": "", "dateDue": "2026-12-03"}
    assert seen[4][4] == {"remindAt": "2026-12-03T09:00", "timezone": "America/Los_Angeles"}
    print("ALL OK")

asyncio.run(main())
