import boto3
import logging
from config import get_config

config = get_config()
logger = logging.getLogger(__name__)


def get_sns_client():
    """Get SNS client."""
    kwargs = {'region_name': config.AWS_REGION}
    
    # Only use credentials if they are provided and not placeholders
    access_key = config.AWS_ACCESS_KEY_ID
    secret_key = config.AWS_SECRET_ACCESS_KEY
    if access_key and secret_key and access_key != 'testing' and secret_key != 'testing':
        kwargs['aws_access_key_id'] = access_key
        kwargs['aws_secret_access_key'] = secret_key
        
    if config.AWS_ENDPOINT_URL:
        kwargs['endpoint_url'] = config.AWS_ENDPOINT_URL
        
    return boto3.client('sns', **kwargs)


def send_task_notification(employee_email, employee_name, task_title, task_description, assigned_by_name):
    """
    Send task assignment notification via SNS.

    Args:
        employee_email: Email of the assigned employee
        employee_name: Name of the assigned employee
        task_title: Title of the assigned task
        task_description: Description of the task
        assigned_by_name: Name of the manager who assigned the task
    """
    if not config.SNS_TOPIC_ARN:
        logger.warning("SNS_TOPIC_ARN not configured. Skipping notification.")
        return None

    subject = f"New Task Assigned: {task_title}"
    message = f"""
Hello {employee_name},

You have been assigned a new task by {assigned_by_name}.

Task Details:
--------------
Title: {task_title}
Description: {task_description}
Assigned By: {assigned_by_name}

Please log in to the Task Manager to view and update your task status.

Best regards,
Task Manager System
"""

    try:
        client = get_sns_client()
        response = client.publish(
            TopicArn=config.SNS_TOPIC_ARN,
            Message=message.strip(),
            Subject=subject,
            MessageAttributes={
                'email': {
                    'DataType': 'String',
                    'StringValue': employee_email
                }
            }
        )
        logger.info(f"SNS notification sent. MessageId: {response.get('MessageId')}")
        return response
    except Exception as e:
        logger.error(f"Failed to send SNS notification: {str(e)}")
        return None
