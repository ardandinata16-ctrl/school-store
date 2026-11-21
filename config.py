import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    """Base configuration shared across all environments."""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-fallback-secret-key'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Maximum upload size: 4 MB
    MAX_CONTENT_LENGTH = 4 * 1024 * 1024
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'app', 'static', 'images', 'uploads')
    PAYMENT_PROOF_FOLDER = os.path.join(
        os.path.dirname(__file__), 'instance', 'payment-proofs'
    )
    FONNTE_TOKEN = os.environ.get('FONNTE_TOKEN', '')
    FONNTE_API_URL = os.environ.get(
        'FONNTE_API_URL',
        'https://api.fonnte.com/send',
    )

    # Default pagination
    PRODUCTS_PER_PAGE = 12


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = (
        os.environ.get('DATABASE_URL')
        or 'postgresql+psycopg2://postgres:password@localhost:5432/schoolstore'
    )


class ProductionConfig(Config):
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig,
}
