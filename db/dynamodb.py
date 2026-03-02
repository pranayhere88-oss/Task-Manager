import boto3
from botocore.exceptions import ClientError
from config import get_config
import uuid
from datetime import datetime

import logging

logger = logging.getLogger(__name__)

config = get_config()


def _get_boto_kwargs():
    """Build common boto3 connection arguments."""
    kwargs = {
        'region_name': config.AWS_REGION
    }
    
    # Only use credentials if they are provided and not placeholders
    access_key = config.AWS_ACCESS_KEY_ID
    secret_key = config.AWS_SECRET_ACCESS_KEY
    
    if access_key and secret_key and access_key != 'testing' and secret_key != 'testing':
        kwargs['aws_access_key_id'] = access_key
        kwargs['aws_secret_access_key'] = secret_key
        logger.info("Using explicit AWS credentials")
    else:
        logger.info("Using IAM roles or default credential chain")

    if config.AWS_ENDPOINT_URL:
        kwargs['endpoint_url'] = config.AWS_ENDPOINT_URL
        logger.info(f"Using custom endpoint: {config.AWS_ENDPOINT_URL}")
        
    return kwargs


def get_dynamodb_resource():
    """Get DynamoDB resource, supporting local endpoint for development."""
    return boto3.resource('dynamodb', **_get_boto_kwargs())


def get_dynamodb_client():
    """Get DynamoDB client."""
    return boto3.client('dynamodb', **_get_boto_kwargs())


# ─── USER OPERATIONS ───────────────────────────────────────────────

def get_users_table():
    dynamodb = get_dynamodb_resource()
    return dynamodb.Table(config.USERS_TABLE)


def create_user(name, email, password_hash, role='employee'):
    """Create a new user in DynamoDB."""
    table = get_users_table()
    user_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    item = {
        'userId': user_id,
        'name': name,
        'email': email,
        'password': password_hash,
        'role': role,
        'createdAt': now
    }

    table.put_item(
        Item=item,
        ConditionExpression='attribute_not_exists(email)'
    )
    return item


def get_user_by_email(email):
    """Get user by email using Global Secondary Index (GSI)."""
    table = get_users_table()
    try:
        # First attempt: Use Global Secondary Index (more efficient)
        response = table.query(
            IndexName='email-index',
            KeyConditionExpression='email = :email',
            ExpressionAttributeValues={':email': email.lower().strip()}
        )
        items = response.get('Items', [])
        if items:
            return items[0]
        
        # Fallback: Scan (if GSI not yet created or data inconsistently indexed)
        # This provides backward compatibility but is less efficient
        logger.warning(f"No user found by email query for {email}, falling back to scan")
        response = table.scan(
            FilterExpression='email = :email',
            ExpressionAttributeValues={':email': email.lower().strip()}
        )
        items = response.get('Items', [])
        return items[0] if items else None
    except ClientError as e:
        logger.error(f"Error querying DynamoDB for user email {email}: {str(e)}")
        # If the index doesn't exist, we MUST fallback to scan
        if e.response['Error']['Code'] == 'ValidationException' and 'index' in str(e).lower():
            logger.info("Email index not found, falling back to scan...")
            response = table.scan(
                FilterExpression='email = :email',
                ExpressionAttributeValues={':email': email.lower().strip()}
            )
            items = response.get('Items', [])
            return items[0] if items else None
        return None
    except Exception as e:
        logger.error(f"Unexpected error in get_user_by_email: {str(e)}")
        return None


def get_user_by_id(user_id):
    """Get user by userId (primary key)."""
    table = get_users_table()
    response = table.get_item(Key={'userId': user_id})
    return response.get('Item')


def get_all_employees():
    """Get all users with role='employee'."""
    table = get_users_table()
    response = table.scan(
        FilterExpression='#r = :role',
        ExpressionAttributeNames={'#r': 'role'},
        ExpressionAttributeValues={':role': 'employee'}
    )
    return response.get('Items', [])


def get_all_users():
    """Get all users."""
    table = get_users_table()
    response = table.scan()
    users = response.get('Items', [])
    # Remove password from response
    for user in users:
        user.pop('password', None)
    return users


# ─── TASK OPERATIONS ───────────────────────────────────────────────

def get_tasks_table():
    dynamodb = get_dynamodb_resource()
    return dynamodb.Table(config.TASKS_TABLE)


def create_task(title, description, assigned_to, assigned_by, priority='medium', due_date=None):
    """Create a new task."""
    table = get_tasks_table()
    task_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    item = {
        'taskId': task_id,
        'title': title,
        'description': description,
        'assignedTo': assigned_to,
        'assignedBy': assigned_by,
        'status': 'pending',
        'priority': priority,
        'dueDate': due_date or '',
        'createdAt': now
    }

    table.put_item(Item=item)
    return item


def get_task(task_id):
    """Get a single task by ID."""
    table = get_tasks_table()
    response = table.get_item(Key={'taskId': task_id})
    return response.get('Item')


def get_all_tasks():
    """Get all tasks (for admin)."""
    table = get_tasks_table()
    response = table.scan()
    return response.get('Items', [])


def get_tasks_by_user(user_id):
    """Get tasks assigned to a specific user (using GSI)."""
    table = get_tasks_table()
    response = table.query(
        IndexName='assignedTo-index',
        KeyConditionExpression='assignedTo = :uid',
        ExpressionAttributeValues={':uid': user_id}
    )
    return response.get('Items', [])


def update_task(task_id, updates):
    """Update a task's fields."""
    table = get_tasks_table()

    update_expr_parts = []
    expr_attr_names = {}
    expr_attr_values = {}

    for key, value in updates.items():
        safe_key = f'#{key}'
        val_key = f':{key}'
        update_expr_parts.append(f'{safe_key} = {val_key}')
        expr_attr_names[safe_key] = key
        expr_attr_values[val_key] = value

    update_expression = 'SET ' + ', '.join(update_expr_parts)

    response = table.update_item(
        Key={'taskId': task_id},
        UpdateExpression=update_expression,
        ExpressionAttributeNames=expr_attr_names,
        ExpressionAttributeValues=expr_attr_values,
        ReturnValues='ALL_NEW'
    )
    return response.get('Attributes')


def delete_task(task_id):
    """Delete a task."""
    table = get_tasks_table()
    table.delete_item(Key={'taskId': task_id})
    return True
