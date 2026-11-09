import boto3
import json
import os
import logging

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
    if "Item" not in response:
        return None
    response = getTodoJson(response["Item"])
    return json.dumps(response)

def lambda_handler(event, context):
    logger.info(event)
    todoID = event['pathParameters']['todoID']
    print(f'Getting todo: {todoID}')
    items = getTodo(todoID)
    if items is None:
        return {
            'statusCode': 404,
            'headers': {
                'Access-Control-Allow-Origin': os.environ.get('ALLOWED_ORIGIN', '*'),
                'Content-Type': 'application/json'
            },
            'body': json.dumps({"message": "Todo not found"})
        }
    return {
        'statusCode': 200,
        'headers': {
            'Access-Control-Allow-Origin': os.environ.get('ALLOWED_ORIGIN', '*'),
            'Access-Control-Allow-Headers': 'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token',
            'Access-Control-Allow-Methods': 'GET',
            'Content-Type': 'application/json'
        },
        'body': items
    }