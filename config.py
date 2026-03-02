import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Base configuration."""
    FLASK_SECRET_KEY = os.getenv('FLASK_SECRET_KEY', 'dev-secret-key-change-me')
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'jwt-dev-secret-change-me')
    JWT_EXPIRATION_HOURS = 24

    # AWS
    AWS_REGION = os.getenv('AWS_REGION', 'ap-south-1')
    AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID', None) or None
    AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY', None) or None
    AWS_ENDPOINT_URL = os.getenv('AWS_ENDPOINT_URL', None) or None

    # DynamoDB
    USERS_TABLE = os.getenv('USERS_TABLE', 'TaskManager_Users')
    TASKS_TABLE = os.getenv('TASKS_TABLE', 'TaskManager_Tasks')

    # SNS
    SNS_TOPIC_ARN = os.getenv('SNS_TOPIC_ARN', '')

    # App
    APP_PORT = int(os.getenv('APP_PORT', 5000))


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


config_map = {
    'development': DevelopmentConfig,
    'production': ProductionConfig
}


def get_config():
    env = os.getenv('FLASK_ENV', 'development')
    return config_map.get(env, DevelopmentConfig)
