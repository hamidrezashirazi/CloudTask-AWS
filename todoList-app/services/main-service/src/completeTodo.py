import boto3
import os
import logging

from auth import caller_id, path_user_ok, forbidden, not_found, log_request, respond

client = boto3.client('dynamodb', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
logger = logging.getLogger()
logger.setLevel(logging.INFO)

def completeTodo(todoID, userID):
    # The ownership check is part of the write itself (atomic): DynamoDB only
    # updates the item if it exists AND belongs to the caller.
    client.update_item(
        TableName=os.environ['TODO_TABLE'],
        Key={
            'todoID': {
                'S': todoID
            }
        },
        ConditionExpression="attribute_exists(todoID) AND userID = :u",
        UpdateExpression="SET completed = :b",
        ExpressionAttributeValues={':b': {'BOOL': True}, ':u': {'S': userID}}
    )

def lambda_handler(event, context):
    log_request(logger, event)
    if not path_user_ok(event):
        return forbidden()

    todoID = event['pathParameters']['todoID']
    try:
        completeTodo(todoID, caller_id(event))
    except client.exceptions.ConditionalCheckFailedException:
        return not_found()
    return respond(200, {"Update": "Success"}, methods='GET, POST')
