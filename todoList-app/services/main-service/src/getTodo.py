import boto3
import os
import logging

from auth import caller_id, path_user_ok, forbidden, not_found, log_request, respond

client = boto3.client('dynamodb', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
logger = logging.getLogger()
logger.setLevel(logging.INFO)

def getTodoJson(item):
    todo = {}
    todo["todoID"] = item["todoID"]["S"]
    todo["userID"] = item["userID"]["S"]
    todo["dateCreated"] = item["dateCreated"]["S"]
    todo["title"] = item["title"]["S"]
    todo["description"] = item["description"]["S"]
    todo["notes"] = item["notes"]["S"]
    todo["dateDue"] = item["dateDue"]["S"]
    todo["completed"] = item["completed"]["BOOL"]

    return todo

def getTodo(todoID):
    response = client.get_item(
        TableName=os.environ['TODO_TABLE'],
        Key={
            'todoID': {
                'S': todoID
            }
        }
    )
    return response.get("Item")

def lambda_handler(event, context):
    log_request(logger, event)
    if not path_user_ok(event):
        return forbidden()

    todoID = event['pathParameters']['todoID']
    item = getTodo(todoID)
    # Ownership check: the stored owner must be the caller.
    if item is None or item["userID"]["S"] != caller_id(event):
        return not_found()
    return respond(200, getTodoJson(item), methods='GET')
