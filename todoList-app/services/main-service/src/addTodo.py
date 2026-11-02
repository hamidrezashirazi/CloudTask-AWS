import boto3
import json
import os
import logging
import uuid
from datetime import datetime

client = boto3.client('dynamodb', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
logger = logging.getLogger()
logger.setLevel(logging.INFO)
def lambda_handler(event, context):
    logger.info(event)
    eventBody = json.loads(event["body"])
    userID = event["pathParameters"]["userID"]

    title = (eventBody.get("title") or "").strip()
    if not title:
        return {
            'statusCode': 400,
            'headers': {
                'Access-Control-Allow-Origin': os.environ.get('ALLOWED_ORIGIN', '*'),
                'Content-Type': 'application/json'
            },
            'body': json.dumps({"status": "error", "message": "title is required"})
        }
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
        "S": title
        }    
    todo["description"] = {
        "S": eventBody.get("description", "")
        }
    todo["notes"] = {
        "S": ""
        }
    todo["dateDue"] = {
        "S": eventBody.get("dateDue", "")
        }
    todo["completed"] = {
        "BOOL": False
        }

    response = client.put_item(
        TableName=os.environ['TODO_TABLE'],
        Item=todo
        ) 
    logger.info(response)   
    responseBody = {}
    responseBody["status"] = "success"
    return {
        'statusCode': 200,
        'headers': {
            'Access-Control-Allow-Origin': os.environ.get('ALLOWED_ORIGIN', '*'),
            'Access-Control-Allow-Headers': 'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token',
            'Access-Control-Allow-Methods': 'GET, POST',
            'Content-Type': 'application/json'
        },
        'body': json.dumps(responseBody)  
    }