import boto3
import json
import os
import logging
from collections import defaultdict
import re

from auth import caller_id, path_user_ok, forbidden, log_request, respond

client = boto3.client('dynamodb', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
logger = logging.getLogger()
logger.setLevel(logging.INFO)

def getTodosJson(items):
    # loop through the returned todos and add their attributes to a new dict
    # that matches the JSON response structure expected by the frontend.
    todoList = defaultdict(list)

    for item in items:
        todo = {}
        todo["todoID"] = item["todoID"]["S"]
        todo["userID"] = item["userID"]["S"]
        todo["dateCreated"] = item["dateCreated"]["S"]
        todo["title"] = item["title"]["S"]
        todo["description"] = item["description"]["S"]
        todo["notes"] = item["notes"]["S"]
        todo["dateDue"] = item["dateDue"]["S"]
        todo["completed"] = item["completed"]["BOOL"]
        todoList["todos"].append(todo)
    return todoList

def getTodos(userID):
    # Use the DynamoDB API Query to retrieve todos from the table that belong
    # to the specified userID.
    filter = "userID"
    response = client.query(
        TableName=os.environ['TODO_TABLE'],
        IndexName=filter+'Index',
        KeyConditions={
            filter: {
                'AttributeValueList': [
                    {
                        'S': userID
                    }
                ],
                'ComparisonOperator': "EQ"
            }
        }
    )
    todoList = getTodosJson(response["Items"])
    data = json.loads(json.dumps(todoList))
    sortedData1 = sorted(data.get("todos", []), key = lambda i: i["dateCreated"], reverse=True)
    sortedData2 = sorted(sortedData1, key = lambda i: i["dateDue"])
    sortedData3 = sorted(sortedData2, key = lambda i: i["completed"])
    response = defaultdict(list)

    for item in sortedData3:
        todo = {}
        todo["todoID"] = item["todoID"]
        todo["userID"] = item["userID"]
        todo["dateCreated"] = item["dateCreated"]
        todo["title"] = item ["title"]
        todo["description"] = item["description"]
        todo["notes"] = item["notes"]
        todo["dateDue"] = item["dateDue"]
        todo["completed"] = item["completed"]

        response["todos"].append(todo)
    return response

def getSearchedTodos(userID, filter):
    data = getTodos(userID)
    response = defaultdict(list)

    for item in data["todos"]:
        if re.search(re.escape(filter), item["title"], re.IGNORECASE):
            response["todos"].append(dict(item))
    return response

def lambda_handler(event, context):
    log_request(logger, event)
    if not path_user_ok(event):
        return forbidden()
    userID = caller_id(event)

    if (event.get("rawQueryString") or '') == '':
        response = getTodos(userID)
    else:
        filter = (event.get("queryStringParameters") or {}).get("search", "")
        response = getSearchedTodos(userID, filter)
    return respond(200, response, methods='GET')
