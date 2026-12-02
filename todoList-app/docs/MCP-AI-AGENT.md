# Branch `mcp-ai-agent`: ownership fixes, task reminders, AI agent (MCP)

This branch does three things:

1. **Fixes an IDOR in the REST API.** Any logged-in user could read, edit or delete any other user's todos by changing `{userID}` in the URL (verified live; evidence in the PR).
2. **Adds task reminders.** `POST /{userID}/todos/{todoID}/reminder` schedules a one-time email through EventBridge Scheduler → SNS.
3. **Adds an AI agent.** An MCP server lets Claude (or any MCP client) list, create and complete tasks and set reminders in plain language.

Tasko (the in-app Bedrock assistant) gets **one required change** so it keeps working with fix 1: its authorizer now returns `sub`. Further Tasko work (two file-attachment IDOR fixes, a `setReminder` tool, a region fix) is ready in a **separate follow-up PR** for Dylan to review and deploy.

All commands below run from the repo root (`CloudTask-AWS/`) unless noted. Examples use region `us-west-1`.

---

## ⚠️ Breaking change: `userID` is now the Cognito `sub`

| | Before | After |
|---|---|---|
| Frontend stores as `userID` | login email | `idToken.payload.sub` (UUID) |
| Backend trusts | `{userID}` from the URL | JWT `sub` only; URL must match or **403** |
| Tasko authorizer returns | email | `sub` |

Todos created before this branch are stored under the email and **won't appear** after the switch. Test stacks start empty, so this only matters for a shared deployment with real data.

---

## What changed

| Area | Files | Change |
|---|---|---|
| REST API auth | `services/main-service/src/auth.py` (new), all 6 handlers | Identity from JWT `sub`; `403` if the path `userID` isn't the caller; `404` for other users' todos; ownership enforced inside the DynamoDB write (`ConditionExpression`) |
| Logging | all main-service handlers | No longer log the raw event (it contained the bearer token) |
| Input validation | `addTodo`, `addTodoNotes` | Type and length checks; bad JSON → `400` (was `500`) |
| Reminders | `services/main-service/src/setReminder.py` (new), `infra/sam/main-service/template.yaml` | Route, SNS topic, optional email subscription, Scheduler role, outputs `ReminderTopicArn` and `SchedulerRoleArn` |
| Frontend | `apps/web/src/auth.ts` | Stores `sub` as `userID` |
| Tasko (required) | `services/ai-assistant/src/authorizer/handler.py` | Returns `sub` instead of email (otherwise Tasko finds no todos after fix 1); adds an issuer check |
| AI agent | `tools/mcp-server/` (new) | MCP server, login helper, live IDOR checker |
| Checks | `services/*/tests/*_check.py`, `tools/verify_branch.sh` | Mocked-AWS security/feature checks (incl. `ai-assistant/tests/authorizer_check.py`) + one-command branch verification |

---

## Prerequisites

- **AWS CLI** with a profile that can deploy (`export AWS_PROFILE=<yours>`; `aws sts get-caller-identity` must work)
- **SAM CLI**
- **Python 3.14** for `sam build` (the runtime is `python3.14`). If `python3 --version` is older:
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh        # if you don't have uv
  uv python install 3.14 && uv venv -p 3.14 ~/.venvs/sam314 && source ~/.venvs/sam314/bin/activate
  ```
  Or use `sam build --use-container` (needs Docker).
- **Node 18+** for the frontend
- **Claude Code** (optional, for the AI agent; needs a Pro/Max plan): `curl -fsSL https://claude.ai/install.sh | bash`

---

## 0. Verify the branch (no AWS needed)

```bash
git fetch origin && git checkout mcp-ai-agent && git pull
bash todoList-app/tools/verify_branch.sh
```

The first run creates `todoList-app/tools/.venv-verify` (about 1 minute). It checks:
- no secrets or local config staged
- every file the deploy needs is in git
- everything compiles
- all security and feature checks against mocked AWS
- the team's existing `pytest` suites
- `cfn-lint` on both templates

It should end with **`READY`**. Run it again before every commit.

---

## 1. Deploy main-service to your own test stack

Use **your own stack name**, and pass settings as flags. Don't edit or commit `samconfig.toml`.

```bash
cd todoList-app/infra/sam/main-service
sam build
ls .aws-sam/build/SetReminderFunction/setReminder.py      # must exist
sam deploy --region us-west-1 \
  --stack-name cloudtask-<yourname>-test --s3-prefix cloudtask-<yourname>-test \
  --parameter-overrides FrontendOrigin=http://localhost:5173 ReminderEmail=<you>@gmail.com
```

- **`FrontendOrigin=http://localhost:5173`** lets the local frontend call the API (CORS). Without it, every browser request fails with a CORS error.
- **`ReminderEmail`** is where reminder emails go. Leave it out to skip the subscription.
- Pass the same `--parameter-overrides` on **every** later deploy. Omitting one resets it.

Then **confirm the SNS subscription** in your inbox ("AWS Notification – Subscription Confirmation"). Check that it's confirmed:

```bash
STACK=cloudtask-<yourname>-test; REGION=us-west-1
out() { aws cloudformation describe-stacks --stack-name $STACK --region $REGION \
        --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
aws sns list-subscriptions-by-topic --topic-arn "$(out ReminderTopicArn)" --region $REGION \
  --query "Subscriptions[].[Endpoint,SubscriptionArn]" --output table     # must not say PendingConfirmation
```

---

## 2. Run the frontend against your stack

```bash
cd todoList-app/apps/web
cat > .env.local <<EOF
VITE_TODO_API_ENDPOINT=$(out MainHttpApi)
VITE_COGNITO_USER_POOL_ID=$(out TodoUserPool)
VITE_COGNITO_CLIENT_ID=$(out TodoUserPoolClient)
VITE_AWS_REGION=$REGION
EOF
npm install && npm run dev            # http://localhost:5173
```

`.env.local` is git-ignored. Attachments and the Assistant panel need their own stacks, so ignore them for this test.

---

## 3. Create two test users

The pool uses **email as username**. Users created this way are confirmed immediately and get no invite email.

```bash
POOL=$(out TodoUserPool); ME=<yourgmailname>        # part before @gmail.com
for U in testa testb; do
  E="$ME+$U@gmail.com"
  aws cognito-idp admin-create-user --user-pool-id $POOL --username "$E" --region $REGION \
    --user-attributes Name=email,Value="$E" Name=email_verified,Value=true --message-action SUPPRESS >/dev/null
  aws cognito-idp admin-set-user-password --user-pool-id $POOL --username "$E" --region $REGION \
    --password 'CloudTask-Test1!' --permanent
done
```

Gmail delivers `+testa` and `+testb` to your normal inbox. Log in to the frontend as either user.

---

## 4. Live security check (IDOR)

```bash
cd todoList-app/tools/mcp-server
uv venv .venv && source .venv/bin/activate          # or: python3 -m venv .venv && source .venv/bin/activate
uv pip install -r requirements.txt                  # or: pip install -r requirements.txt
python3 live_idor_check.py --stack $STACK --region $REGION \
  --user-a $ME+testa@gmail.com --user-b $ME+testb@gmail.com
```

User B creates a private task, then the checker tries every route as user A, including the reminder route. Expected result: every line `PASS` and **`ALL CROSS-USER REQUESTS BLOCKED`**. B's task is deleted afterward. Run it against a deployment of the old code to see the `FAIL`s (the "before" evidence).

---

## 5. AI agent: MCP server + Claude Code

Log in once as the user the agent acts for. This writes `mcp.env` (mode 600, git-ignored), which holds a refresh token valid for about 30 days:

```bash
cd todoList-app/tools/mcp-server          # venv from step 4 active
python3 get_refresh_token.py --stack $STACK --region $REGION $ME+testa@gmail.com
```

Smoke test without an AI client:

```bash
set -a; source mcp.env; set +a
.venv/bin/python -c "import cloudtask_mcp_server as s; print(s.current_time()); print(s.list_tasks())"
```

Register the server with Claude Code. Run this in a normal terminal, not inside `claude`:

```bash
claude mcp add --transport stdio cloudtask -- "$(pwd)/run_mcp.sh"
claude mcp list                           # cloudtask: ✓ Connected
claude
```

Try these prompts:
- "What's on my CloudTask list?"
- "Add 'Submit final report' due 2026-12-07."
- "Remind me about 'Submit final report' 3 minutes from now." The email **"CloudTask reminder: Submit final report"** should arrive about 3 minutes later.

The server exposes five tools: `current_time`, `list_tasks`, `create_task`, `complete_task` and `set_reminder`.

- **Credentials:** it calls the same REST API as the frontend, so every ownership check applies, and it never uses AWS credentials (`run_mcp.sh` strips them).
- **Other MCP clients:** LM Studio, the Claude desktop app and others use the same command, `run_mcp.sh`.

---

## 6. Tasko (in-app assistant)

⚠️ **Amazon Bedrock Agents is now "Agents Classic" and closed to new AWS accounts** (no Agents activity in the last 12 months → `CreateAgent` is denied). **Deploy Tasko only in the account where it already runs.**

Check your own account in 10 seconds. Nothing gets created, because the role doesn't exist:

```bash
aws bedrock-agent create-agent --region us-west-2 --agent-name probe-delete-me \
  --foundation-model amazon.nova-lite-v1:0 \
  --agent-resource-role-arn arn:aws:iam::$(aws sts get-caller-identity --query Account --output text):role/does-not-exist 2>&1 | tail -1
```

- `AccessDeniedException ... Maintenance Mode`: your account can't host Tasko. Use the team account, or test the AI features through the MCP agent (§5).
- `ValidationException` (about the role): your account can create agents.

Tasko also needs:
- a region that supports Bedrock Agents (e.g. `us-east-1`, `us-west-2`; **not** `us-west-1`)
- the main-service stack named `todo-houessou-com` in the **same region**, because the template imports its exports by name

**On this branch, Tasko only changes its authorizer** (`userID` = `sub`). Deploy it **together with** this branch's main-service in the team account. Deploying one without the other leaves Tasko unable to see users' todos.

Reminders inside Tasko (the `setReminder` tool), the file-attachment IDOR fixes and the region fix come in the **follow-up PR**. That PR uses the main-service outputs `ReminderTopicArn` and `SchedulerRoleArn` added here.

---

## 7. Cleanup

```bash
for U in testa testb; do aws cognito-idp admin-delete-user --user-pool-id $POOL --username "$ME+$U@gmail.com" --region $REGION; done
aws scheduler list-schedules --name-prefix todo- --region $REGION --query "Schedules[].Name" --output text \
  | xargs -rn1 aws scheduler delete-schedule --region $REGION --name       # pending reminders aren't stack resources
cd todoList-app/infra/sam/main-service && sam delete --stack-name $STACK --region $REGION
claude mcp remove cloudtask; rm -f todoList-app/tools/mcp-server/mcp.env
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Binary validation failed for python ... python3.14` | No Python 3.14 on PATH | Activate the 3.14 venv (Prerequisites) or `sam build --use-container` |
| `Your session has expired ... aws login` | Default profile expired | `export AWS_PROFILE=<profile with keys>` or `aws login` |
| Browser: `CORS error` on every request | `FrontendOrigin` isn't your Vite origin | Redeploy with `FrontendOrigin=http://localhost:5173` (exact port, no trailing `/`) |
| Login: "Please check your credentials" | `.env.local` points at another stack's pool | Redo step 2, restart `npm run dev` |
| `403 forbidden` on everything after login | Browser still has an old email-based `userID` | Log out, or run `localStorage.clear()` in the console, then log in again |
| Reminder route `500`; logs: `No module named 'setReminder'` | `setReminder.py` wasn't in `src/` at build time | `git pull`, `sam build`, check the `ls` in step 1, deploy |
| Reminder `201` but no email | SNS subscription still `PendingConfirmation` | Click the confirmation email (check Spam) |
| Claude: tools fail with "Error executing tool" | Old MCP server version, or expired refresh token | `git pull`; rerun `get_refresh_token.py`; `/mcp` → reconnect |
| `verify_branch.sh`: pytest `test_authorizer` fails | A test still expects the email-based `userID` | Update the assertion to `sub` (intended change) |

---

## For reviewers: security model

- **Authentication:** API Gateway's JWT authorizer (Cognito) verifies the token. **Authorization** happens in each Lambda: the caller is `claims.sub`, never a URL or body value.
- **Errors:** other users' todos return `404`, the same as a todo that doesn't exist, so IDs can't be probed.
- **Atomic ownership:** writes (`complete`, `addnotes`, `delete`) enforce ownership inside DynamoDB with `ConditionExpression`.
- **Reminders:** schedules are named `todo-{todoID}`, so setting one again replaces the old one. They delete themselves after firing (`ActionAfterCompletion=DELETE`). The Lambda can only create or update schedules named `todo-*`, and Scheduler's role can only publish to the reminder topic.
- **Tasko:** the agent's tools take the user from the **session** (set server-side by the authorizer), never from model-supplied parameters, so prompt injection can't switch users. The authorizer now supplies `sub`, matching the REST API.
- **Known limitation:** one SNS topic is shared by all users, so every subscriber gets every reminder. Fine for a single-user demo; per-user delivery would need a small Lambda that looks up each user's email and sends through SES.
