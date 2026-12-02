"""POST /{userID}/todos/{todoID}/reminder   body: {"remindAt": "2026-12-03T09:00", "timezone": "America/Los_Angeles"}

Creates a one-time EventBridge Scheduler schedule that publishes to SNS at the
requested local time, then deletes itself. Setting a reminder again replaces it.

Env vars: TODO_TABLE, REMINDER_TOPIC_ARN, SCHEDULER_ROLE_ARN
"""
import boto3
import datetime
import logging
import os
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from auth import (caller_id, path_user_ok, forbidden, not_found, bad_request,
                  parse_body, log_request, respond)

dynamo = boto3.client('dynamodb', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
scheduler = boto3.client('scheduler', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
logger = logging.getLogger()
logger.setLevel(logging.INFO)

MAX_AHEAD = datetime.timedelta(days=365)


def schedule_name(todoID):
    # Scheduler names: max 64 chars, [0-9a-zA-Z-_.]
    return re.sub(r"[^0-9A-Za-z_.-]", "-", f"todo-{todoID}")[:64]


def lambda_handler(event, context):
    log_request(logger, event)
    if not path_user_ok(event):
        return forbidden()
    userID = caller_id(event)
    todoID = event["pathParameters"]["todoID"]

    body, err = parse_body(event)
    if err:
        return err

    tz_name = body.get("timezone", "America/Los_Angeles")
    remind_at = body.get("remindAt")
    if not isinstance(tz_name, str) or not isinstance(remind_at, str):
        return bad_request("remindAt and timezone must be strings")
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        return bad_request("unknown timezone")
    try:
        local_naive = datetime.datetime.fromisoformat(remind_at).replace(tzinfo=None, second=0, microsecond=0)
    except ValueError:
        return bad_request("remindAt must be ISO 8601, e.g. 2026-12-03T09:00")

    local = local_naive.replace(tzinfo=tz)
    now = datetime.datetime.now(datetime.timezone.utc)
    if not (now < local < now + MAX_AHEAD):
        return bad_request("remindAt must be in the future and within 1 year")

    item = dynamo.get_item(TableName=os.environ['TODO_TABLE'],
                           Key={'todoID': {'S': todoID}}).get("Item")
    if not item or item["userID"]["S"] != userID:
        return not_found()

    title = item.get("title", {}).get("S") or "your task"
    params = dict(
        Name=schedule_name(todoID),
        ScheduleExpression=f"at({local_naive.strftime('%Y-%m-%dT%H:%M:%S')})",
        ScheduleExpressionTimezone=tz_name,
        FlexibleTimeWindow={"Mode": "OFF"},
        ActionAfterCompletion="DELETE",
        Target={
            "Arn": os.environ["REMINDER_TOPIC_ARN"],
            "RoleArn": os.environ["SCHEDULER_ROLE_ARN"],
            "Input": f"CloudTask reminder: {title}",
        },
    )
    try:
        scheduler.create_schedule(**params)
    except scheduler.exceptions.ConflictException:
        scheduler.update_schedule(**params)

    return respond(201, {"status": "success", "todoID": todoID,
                         "remindAt": local.isoformat()}, methods='POST')
