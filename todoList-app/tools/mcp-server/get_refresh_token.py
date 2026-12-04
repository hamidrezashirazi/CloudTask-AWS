"""Log in once (SRP, password never sent) and write mcp.env for the MCP server (mode 600).

Usage:
  python3 get_refresh_token.py --stack <your-main-service-stack> --region us-west-1 <email>

Reads the API URL / user pool / app client from the stack's outputs (needs your AWS
CLI credentials for that one lookup). The MCP server itself never uses AWS credentials.
"""
import argparse
import getpass
import os

from pycognito import Cognito

from stack_config import stack_config

ap = argparse.ArgumentParser()
ap.add_argument("--stack", required=True, help="main-service stack name, e.g. cloudtask-yourname-test")
ap.add_argument("--region", default="us-west-1")
ap.add_argument("--timezone", default="America/Los_Angeles")
ap.add_argument("email")
args = ap.parse_args()

cfg = stack_config(args.stack, args.region)
u = Cognito(cfg["pool"], cfg["client"], username=args.email)
u.authenticate(password=getpass.getpass(f"Password for {args.email}: "))   # USER_SRP_AUTH

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp.env")
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as f:
    f.write(f"CLOUDTASK_API_URL={cfg['api']}\n"
            f"COGNITO_USER_POOL_ID={cfg['pool']}\n"
            f"COGNITO_CLIENT_ID={cfg['client']}\n"
            f"COGNITO_REFRESH_TOKEN={u.refresh_token}\n"
            f"CLOUDTASK_TZ={args.timezone}\n")
os.chmod(path, 0o600)
print(f"wrote {path} (mode 600) for {args.email} -> {cfg['api']}")
