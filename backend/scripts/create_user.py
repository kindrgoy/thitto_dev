"""Create a dashboard account.  Run: uv run python -m scripts.create_user <username> --role admin"""
import argparse
import getpass
import sys

from app.config import get_settings
from app.sheets import SheetsClient, SheetsError
from app.users import ROLES, create_user

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("username")
parser.add_argument("--role", choices=ROLES, default="viewer")
args = parser.parse_args()

password = getpass.getpass("Password (min 10 characters): ")
if password != getpass.getpass("Repeat password: "):
    sys.exit("Passwords do not match.")
try:
    create_user(SheetsClient(get_settings()), args.username, password, args.role)
except (ValueError, SheetsError) as exc:
    sys.exit(f"Not created: {exc}")
print(f"Created '{args.username.strip().lower()}' ({args.role}). A running server accepts it within 30 seconds.")
