import os
from .base import *  # noqa: F401, F403

SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-6yd2g3@#hsfrly@xd+rd7up#1dbns6(17=&-rnr%n09q5b##)z',
)

DEBUG = True

ALLOWED_HOSTS = ['127.0.0.1', 'localhost']

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}
