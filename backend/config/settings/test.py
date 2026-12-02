from .development import *  # noqa: F403

# Weak but fast hasher, used only while testing
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]