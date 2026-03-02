"""
Script to create DynamoDB tables for the Task Manager application.
Run this once to initialize the database tables.
"""
import boto3
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import get_config

config = get_config()


def get_client():
    kwargs = {'region_name': config.AWS_REGION}
    
    # Check credentials
    access_key = config.AWS_ACCESS_KEY_ID
    secret_key = config.AWS_SECRET_ACCESS_KEY
    if access_key and secret_key and access_key != 'testing' and secret_key != 'testing':
        kwargs['aws_access_key_id'] = access_key
        kwargs['aws_secret_access_key'] = secret_key
        
    if config.AWS_ENDPOINT_URL:
        kwargs['endpoint_url'] = config.AWS_ENDPOINT_URL
        
    return boto3.client('dynamodb', **kwargs)


def create_users_table(client):
    """Create the Users table."""
    try:
        client.create_table(
            TableName=config.USERS_TABLE,
            KeySchema=[
                {'AttributeName': 'userId', 'KeyType': 'HASH'}
            ],
            AttributeDefinitions=[
                {'AttributeName': 'userId', 'AttributeType': 'S'},
                {'AttributeName': 'email', 'AttributeType': 'S'}
            ],
            GlobalSecondaryIndexes=[
                {
                    'IndexName': 'email-index',
                    'KeySchema': [
                        {'AttributeName': 'email', 'KeyType': 'HASH'}
                    ],
                    'Projection': {'ProjectionType': 'ALL'}
                }
            ],
            BillingMode='PAY_PER_REQUEST'
        )
        print(f"[OK] Created table: {config.USERS_TABLE}")
    except client.exceptions.ResourceInUseException:
        print(f"[SKIP] Table already exists: {config.USERS_TABLE}")


def create_tasks_table(client):
    """Create the Tasks table with GSI on assignedTo."""
    try:
        client.create_table(
            TableName=config.TASKS_TABLE,
            KeySchema=[
                {'AttributeName': 'taskId', 'KeyType': 'HASH'}
            ],
            AttributeDefinitions=[
                {'AttributeName': 'taskId', 'AttributeType': 'S'},
                {'AttributeName': 'assignedTo', 'AttributeType': 'S'}
            ],
            GlobalSecondaryIndexes=[
                {
                    'IndexName': 'assignedTo-index',
                    'KeySchema': [
                        {'AttributeName': 'assignedTo', 'KeyType': 'HASH'}
                    ],
                    'Projection': {'ProjectionType': 'ALL'}
                }
            ],
            BillingMode='PAY_PER_REQUEST'
        )
        print(f"[OK] Created table: {config.TASKS_TABLE}")
    except client.exceptions.ResourceInUseException:
        print(f"[SKIP] Table already exists: {config.TASKS_TABLE}")


if __name__ == '__main__':
    print("Initializing DynamoDB tables...")
    print(f"  Region: {config.AWS_REGION}")
    print(f"  Endpoint: {config.AWS_ENDPOINT_URL or 'AWS Default'}")
    print()

    client = get_client()
    create_users_table(client)
    create_tasks_table(client)

    print("\nDone! Tables are ready.")
