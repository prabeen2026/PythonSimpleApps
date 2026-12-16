"""Read the local credentials shared by the dashboard and login script."""
import os
from pathlib import Path

from dotenv import dotenv_values

ENV_FILE = Path(__file__).with_name('.env')


def read_credentials(*names):
    values = dotenv_values(ENV_FILE, encoding='utf-8-sig', interpolate=False)
    return tuple((values.get(name, os.environ.get(name)) or '').strip() for name in names)
