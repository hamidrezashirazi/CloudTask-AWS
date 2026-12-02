import boto3
import os
import logging

from auth import (caller_id, path_user_ok, forbidden, not_found, bad_request,
                  parse_body, log_request, respond)

client = boto3.client('dynamodb', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
logger = logging.getLogger()
logger.setLevel(logging.INFO)

MAX_NOTES = 5000

def addTodoNotes(todoID, userID, notes):
    # Atomic ownership check, same as completeTodo.
    client.update_item(
        TableName=os.environ['TODO_TABLE'],
        Key={
            'todoID': {
                'S': todoID
            }
        },
        ConditionExpression="attribute_exists(todoID) AND userID = :u",
        UpdateExpression="SET notes = :b",
        ExpressionAttributeValues={':b': {'S': notes}, ':u': {'S': userID}}
    )

def lambda_handler(event, context):
    log_request(logger, event)
    if not path_user_ok(event):
        return forbidden()

    eventBody, err = parse_body(event)
    if err:
        return err
    notes = eventBody.get("notes")
    if not isinstance(notes, str) or len(notes) > MAX_NOTES:
        return bad_request(f"notes must be a string (max {MAX_NOTES} chars)")

    todoID = event['pathParameters']['todoID']
    try:
        addTodoNotes(todoID, caller_id(event), notes)
    except client.exceptions.ConditionalCheckFailedException:
        return not_found()
    return respond(200, {"Update": "Success"}, methods='GET, POST')
