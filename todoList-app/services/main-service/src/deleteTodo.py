import boto3
import json
import os
import logging
from collections import defaultdict

from auth import caller_id, path_user_ok, forbidden, not_found, log_request, respond

dynamo = boto3.client('dynamodb', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
s3 = boto3.resource('s3')
logger = logging.getLogger()
logger.setLevel(logging.INFO)

bucket = s3.Bucket(os.environ['TODOFILES_BUCKET'])

def getFilesJson(items):
    # loop through the returned todos and add their attributes to a new dict
    # that matches the JSON response structure expected by the frontend.
    fileList = defaultdict(list)

    for item in items:
        file = {}
        file["fileID"] = item["fileID"]["S"]
        file["todoID"] = item["todoID"]["S"]
        file["fileName"] = item["fileName"]["S"]
        file["filePath"] = item["filePath"]["S"]
        fileList["files"].append(file)
    return fileList

def getTodosFiles(todoID):
    # Use the DynamoDB API Query to retrieve todo files from the table that belong
    # to the specified todoID.
    filter = "todoID"
    response = dynamo.query(
        TableName=os.environ['TODOFILES_TABLE'],
        IndexName=filter+'Index',
        KeyConditions={
            filter: {
                'AttributeValueList': [
                    {
                        'S': todoID
                    }
                ],
                'ComparisonOperator': "EQ"
            }
        }
    )
    fileList = getFilesJson(response["Items"])
    return json.dumps(fileList)


def deleteTodo(todoID, userID):
    # Atomic ownership check: only deletes if the todo exists AND is the caller's.
    dynamo.delete_item(
        TableName=os.environ['TODO_TABLE'],
        Key={
            'todoID': {
                'S': todoID
            }
        },
        ConditionExpression="attribute_exists(todoID) AND userID = :u",
        ExpressionAttributeValues={':u': {'S': userID}}
    )
    logger.info(f"{todoID} deleted")

def deleteTodoFilesS3(userID, todoID):
    prefix = userID + "/" + todoID + "/"
    for key in bucket.objects.filter(Prefix=prefix):
        key.delete()
    return (f"{todoID} files deleted from s3")

def deleteTodoFilesDynamo(todoID):
    data = json.loads(getTodosFiles(todoID))
    if data :
        files = data["files"]
        for file in files:
            fileID = file["fileID"]
            dynamo.delete_item(
                TableName=os.environ['TODOFILES_TABLE'],
                Key={
                    'fileID': {
                        'S': fileID
                    }
                }
            )
        return (f"{todoID} files deleted from dynamoDB")
    else:
        return (f"{todoID}: no files to delete")


def lambda_handler(event, context):
    log_request(logger, event)
    if not path_user_ok(event):
        return forbidden()
    userID = caller_id(event)
    todoID = event["pathParameters"]["todoID"]

    # Delete the todo first, with the ownership condition. If the caller
    # doesn't own it, nothing (todo, files, S3 objects) gets touched.
    try:
        deleteTodo(todoID, userID)
    except dynamo.exceptions.ConditionalCheckFailedException:
        return not_found()

    deleteTodoFilesS3(userID, todoID)
    deleteTodoFilesDynamo(todoID)
    return respond(200, {"status": "success"}, methods='GET, DELETE, POST')
