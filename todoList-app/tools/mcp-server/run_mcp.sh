#!/usr/bin/env bash
# Launcher the AI client runs. Loads secrets from mcp.env so they never sit in the client's config.
# The agent never needs AWS credentials: strip them so your admin keys can't reach this process.
set -euo pipefail
unset AWS_PROFILE AWS_DEFAULT_PROFILE AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN
export AWS_CONFIG_FILE=/dev/null AWS_SHARED_CREDENTIALS_FILE=/dev/null
DIR="$(cd "$(dirname "$0")" && pwd)"
set -a; source "$DIR/mcp.env"; set +a
exec "$DIR/.venv/bin/python" "$DIR/cloudtask_mcp_server.py"
