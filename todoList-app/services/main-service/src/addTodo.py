import boto3
import os
import logging
import uuid
from datetime import datetime

from auth import (caller_id, path_user_ok, forbidden, bad_request,
                  parse_body, log_request, respond)

client = boto3.client('dynamodb', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
logger = logging.getLogger()
logger.setLevel(logging.INFO)

MAX_TITLE = 200
MAX_DESCRIPTION = 2000
MAX_DATE = 32

def _str_field(body, name, max_len):
    value = body.get(name, "")
    if value is None:
        value = ""
    if not isinstance(value, str) or len(value) > max_len:
        return None
    return value

def lambda_handler(event, context):
    log_request(logger, event)
    if not path_user_ok(event):
        return forbidden()
    userID = caller_id(event)   # owner comes from the token, not the URL

    eventBody, err = parse_body(event)
    if err:
        return err

    title = _str_field(eventBody, "title", MAX_TITLE)
    description = _str_field(eventBody, "description", MAX_DESCRIPTION)
    dateDue = _str_field(eventBody, "dateDue", MAX_DATE)
    if title is None or not title.strip():
        return bad_request(f"title is required (string, max {MAX_TITLE} chars)")
    if description is None:
        return bad_request(f"description must be a string (max {MAX_DESCRIPTION} chars)")
    if dateDue is None:
        return bad_request("dateDue must be a string")

    todo = {}
    todo["todoID"] = {
        "S": str(uuid.uuid4())
        }
    todo["userID"] = {
        "S": userID
        }
    todo["dateCreated"] = {
        "S": str(datetime.now())  # evaluated per request, not once per cold start
        }
    todo["title"] = {
        "S": title.strip()
        }
    todo["description"] = {
        "S": description
        }
    todo["notes"] = {
        "S": ""
        }
    todo["dateDue"] = {
        "S": dateDue
        }
    todo["completed"] = {
        "BOOL": False
        }

    client.put_item(
        TableName=os.environ['TODO_TABLE'],
        Item=todo
        )
    return respond(200, {"status": "success", "todoID": todo["todoID"]["S"]},
                   methods='GET, POST')
