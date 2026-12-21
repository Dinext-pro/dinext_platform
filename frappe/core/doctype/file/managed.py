"""Storage namespace reserved for application-managed private files."""

import posixpath
import re
from pathlib import Path
from urllib.parse import unquote
from uuid import uuid4

import frappe
from frappe import _
from frappe.utils import get_files_path

MANAGED_FILE_DIR = ".frappe-managed"
MANAGED_FILE_URL_PREFIX = f"/private/files/{MANAGED_FILE_DIR}/"
MANAGED_FILE_KEY = re.compile(r"[0-9a-f]{32}(?:\.[a-z0-9]{1,16})?")


def is_managed_file_url(file_url: str | None) -> bool:
	if not isinstance(file_url, str) or "://" in file_url:
		return False
	path = posixpath.normpath("/" + unquote(file_url).lstrip("/")).casefold()
	return path == MANAGED_FILE_URL_PREFIX.rstrip("/") or path.startswith(MANAGED_FILE_URL_PREFIX)


def reject_managed_file_access(file_url: str | None) -> None:
	if is_managed_file_url(file_url):
		raise frappe.PermissionError(_("This file is managed by its owning application."))


def new_managed_file_url(filename: str) -> str:
	suffix = posixpath.splitext(filename)[1].lower()
	if not re.fullmatch(r"\.[a-z0-9]{1,16}", suffix):
		suffix = ""
	return f"{MANAGED_FILE_URL_PREFIX}{uuid4().hex}{suffix}"


def managed_file_path(file_url: str) -> Path:
	if not file_url.startswith(MANAGED_FILE_URL_PREFIX):
		raise frappe.PermissionError
	key = file_url.removeprefix(MANAGED_FILE_URL_PREFIX)
	if not MANAGED_FILE_KEY.fullmatch(key):
		raise frappe.PermissionError
	return Path(get_files_path(MANAGED_FILE_DIR, key, is_private=True))


def final_has_permission(doc, **kwargs):
	if is_managed_file_url(doc.file_url):
		return False


def final_permission_query_conditions(user=None, doctype=None):
	prefix = frappe.db.escape(f"{MANAGED_FILE_URL_PREFIX}%", percent=False)
	return f"COALESCE(`tabFile`.`file_url`, '') NOT LIKE {prefix}"
