"""Tests create their own database, which only the owner may do."""

from config.settings import *  # noqa: F403
from config.settings import database

DATABASES = {"default": database("owner")}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
