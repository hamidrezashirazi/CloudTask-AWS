#!/usr/bin/env bash
# Pre-commit / pre-review check for the mcp-ai-agent branch. No AWS access needed.
#   bash todoList-app/tools/verify_branch.sh          (from anywhere in the repo)
# Creates tools/.venv-verify on first run (needs `uv` or python3 -m venv).
set -uo pipefail

APP="$(cd "$(dirname "$0")/.." && pwd)"          # .../todoList-app
REPO="$(git -C "$APP" rev-parse --show-toplevel)"
FAILS=0; WARNS=0
pass() { printf "  \033[32mPASS\033[0m  %s\n" "$1"; }
fail() { printf "  \033[31mFAIL\033[0m  %b\n" "$1"; FAILS=$((FAILS+1)); }
warn() { printf "  \033[33mWARN\033[0m  %s\n" "$1"; WARNS=$((WARNS+1)); }
section() { printf "\n== %s\n" "$1"; }

section "Git"
BR=$(git -C "$REPO" branch --show-current)
[ "$BR" = "mcp-ai-agent" ] && pass "on branch $BR" || warn "on branch '$BR' (expected mcp-ai-agent)"
STAGED=$(git -C "$REPO" diff --cached --name-only)
BAD=$(printf "%s\n" "$STAGED" | grep -E '(^|/)(samconfig\.toml|\.env\.local|\.env|mcp\.env)$|\.aws-sam/|\.pem$|\.venv' || true)
[ -z "$BAD" ] && pass "no local config / secrets / build output staged" || fail "staged files that must not be committed: $(echo $BAD)"
LEAK=$(git -C "$REPO" diff --cached -U0 -- . ':(exclude)*/tools/verify_branch.sh' | grep -E '^\+' | grep -nE 'AKIA[0-9A-Z]{16}|aws_secret_access_key|COGNITO_REFRESH_TOKEN=[A-Za-z0-9]|eyJ[A-Za-z0-9_-]{80,}' || true)
[ -z "$LEAK" ] && pass "no AWS keys / JWTs / refresh tokens in staged diff" || fail "possible secret in staged diff:\n$LEAK"
git -C "$REPO" check-ignore -q "$APP/tools/mcp-server/mcp.env" && pass "tools/mcp-server/mcp.env is git-ignored" \
  || fail "tools/mcp-server/mcp.env is NOT ignored (needs tools/mcp-server/.gitignore)"

section "Files the deploy needs"
MS="$APP/services/main-service/src"
for f in auth.py setReminder.py getTodos.py getTodo.py addTodo.py completeTodo.py addTodoNotes.py deleteTodo.py; do
  [ -f "$MS/$f" ] || fail "missing services/main-service/src/$f"
done
grep -l "from auth import" "$MS"/{getTodos,getTodo,addTodo,completeTodo,addTodoNotes,deleteTodo,setReminder}.py 2>/dev/null | wc -l | grep -qx 7 \
  && pass "all 7 handlers use the shared auth.py ownership checks" || fail "some handlers don't import auth.py"
TPL="$APP/infra/sam/main-service/template.yaml"
if grep -q "Handler: setReminder.lambda_handler" "$TPL" 2>/dev/null; then
  pass "main-service template has SetReminderFunction"
  git -C "$REPO" ls-files --error-unmatch "$MS/setReminder.py" >/dev/null 2>&1 || [ -n "$(git -C "$REPO" diff --cached --name-only -- "$MS/setReminder.py")" ] \
    && pass "setReminder.py is tracked or staged (else Lambda fails: No module named 'setReminder')" \
    || fail "setReminder.py is not in git: run git add $MS/setReminder.py"
else
  fail "main-service template has no SetReminderFunction (run add_reminders.py)"
fi
grep -q "payload\['sub'\]" "$APP/services/ai-assistant/src/authorizer/handler.py" \
  && pass "ai-assistant authorizer returns sub (matches REST API)" || fail "ai-assistant authorizer does not return sub"

section "Python environment"
VENV="$APP/tools/.venv-verify"
if [ ! -x "$VENV/bin/python" ]; then
  echo "  creating $VENV ..."
  rm -rf "$VENV"
  if command -v uv >/dev/null; then uv venv -q "$VENV" && PIP="uv pip install -q --python $VENV/bin/python"
  else python3 -m venv "$VENV" && PIP="$VENV/bin/pip install -q"; fi
  if [ -z "${PIP:-}" ] || ! $PIP "moto[dynamodb,s3,scheduler]" boto3 httpx "mcp[cli]" pycognito pyjwt cryptography cfn-lint pytest; then
    fail "could not create $VENV (needs uv or python3-venv)"; rm -rf "$VENV"
    printf "\nNOT READY  environment setup failed\n"; exit 1
  fi
fi
PY="$VENV/bin/python"; pass "using $($PY --version)"

section "Compile"
find "$APP/services" "$APP/tools" -name "*.py" -not -path "*/.venv*" -not -path "*/.aws-sam/*" -print0 \
  | xargs -0 "$PY" -m py_compile && pass "all Python files compile" || fail "syntax errors above"

section "Security + feature checks (mocked AWS)"
run() { local name="$1"; shift; local out; out=$(cd /tmp && "$PY" "$@" 2>&1); local rc=$?
  local summary; summary=$(printf "%s\n" "$out" | grep -E "passed$|ALL OK|ALL CROSS-USER|VULNERABLE" | tail -1)
  [ $rc -eq 0 ] && pass "$name: $summary" || { fail "$name (exit $rc)"; printf "%s\n" "$out" | grep -E "FAIL|Error|Traceback" | head -8 | sed 's/^/        /'; }; }
run "main-service IDOR"            "$APP/services/main-service/tests/idor_check.py"
run "main-service reminders"       "$APP/services/main-service/tests/reminder_check.py"
AT="$APP/services/ai-assistant/tests"
[ -f "$AT/authorizer_check.py" ]         && run "ai-assistant authorizer (sub)" "$AT/authorizer_check.py"
[ -f "$AT/assistant_security_check.py" ] && run "ai-assistant full security"    "$AT/assistant_security_check.py"
run "MCP protocol"                 "$APP/tools/mcp-server/tests/mcp_protocol_check.py"
run "MCP token refresh"            "$APP/tools/mcp-server/tests/token_refresh_check.py"
run "live IDOR checker self-test"  "$APP/tools/mcp-server/tests/live_idor_check_selftest.py"

section "Existing team tests (pytest)"
for d in "$APP"/services/*/tests; do
  if ls "$d"/test_*.py >/dev/null 2>&1; then
    out=$(cd "$APP" && "$PY" -m pytest -q "$d" 2>&1); rc=$?
    [ $rc -eq 5 ] && { pass "pytest ${d#$APP/}: no tests collected"; continue; }
    [ $rc -eq 0 ] && pass "pytest ${d#$APP/}: $(echo "$out" | tail -1)" \
      || { fail "pytest ${d#$APP/}: $(echo "$out" | tail -1)"; echo "$out" | grep -E "^FAILED|^ERROR" | head -8 | sed 's/^/        /'; }
  fi
done

section "Templates (cfn-lint vs base branch, offline)"
BASE=$(git -C "$REPO" merge-base HEAD origin/main 2>/dev/null || git -C "$REPO" merge-base HEAD main 2>/dev/null || true)
lint() {  # findings as "RULE message", positions stripped, sorted unique
  "$VENV/bin/cfn-lint" --format parseable --ignore-checks W3697 -- "$1" 2>/dev/null \
    | sed -E 's/^.*:[0-9]+:[0-9]+:[0-9]+:[0-9]+:([EWI][0-9]+):/\1 /' | sort -u; }
for t in "$APP"/infra/sam/main-service/template.yaml "$APP"/infra/sam/ai-assistant/template.yaml; do
  rel="${t#$REPO/}"; now=$(lint "$t"); before=""
  if [ -n "$BASE" ] && git -C "$REPO" cat-file -e "$BASE:$rel" 2>/dev/null; then
    tmp=$(mktemp --suffix=.yaml); git -C "$REPO" show "$BASE:$rel" > "$tmp"; before=$(lint "$tmp"); rm -f "$tmp"
  fi
  new=$(comm -23 <(printf "%s\n" "$now" | sed '/^$/d') <(printf "%s\n" "$before" | sed '/^$/d'))
  old=$(comm -12 <(printf "%s\n" "$now" | sed '/^$/d') <(printf "%s\n" "$before" | sed '/^$/d'))
  newE=$(printf "%s\n" "$new" | grep -E '^E' || true)
  if [ -n "$newE" ]; then fail "${t#$APP/}: new lint errors from this branch"; printf "%s\n" "$new" | sed 's/^/        /'
  elif [ -n "$new" ]; then warn "${t#$APP/}: new lint warnings"; printf "%s\n" "$new" | sed 's/^/        /'
  else pass "${t#$APP/}: no new lint findings"; fi
  [ -n "$old" ] && { warn "${t#$APP/}: pre-existing on base (not from this branch)"; printf "%s\n" "$old" | sed 's/^/        /'; }
done

printf "\n%s\n" "------------------------------------------------------------"
if [ $FAILS -eq 0 ]; then printf "\033[32mREADY\033[0m  (%d warnings)\n" "$WARNS"; exit 0
else printf "\033[31mNOT READY\033[0m  %d failed, %d warnings\n" "$FAILS" "$WARNS"; exit 1; fi
