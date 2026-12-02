"""Read API URL / Cognito IDs from a deployed main-service stack's outputs."""
import boto3


def stack_config(stack: str, region: str) -> dict:
    cfn = boto3.client("cloudformation", region_name=region)
    outputs = {o["OutputKey"]: o["OutputValue"]
               for o in cfn.describe_stacks(StackName=stack)["Stacks"][0].get("Outputs", [])}
    missing = [k for k in ("MainHttpApi", "TodoUserPool", "TodoUserPoolClient") if k not in outputs]
    if missing:
        raise SystemExit(f"stack {stack} ({region}) is missing outputs: {missing}")
    return {"api": outputs["MainHttpApi"].rstrip("/"),
            "pool": outputs["TodoUserPool"],
            "client": outputs["TodoUserPoolClient"]}
