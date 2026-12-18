"""Payments client. The API key comes from the environment, never from source."""
import os


def api_key():
    return os.environ["PAYMENTS_API_KEY"]
