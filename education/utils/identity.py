"""Map the logged in mobile user to the education records they own.

The education app has no mobile identity concept, so everything is derived from
``frappe.session.user``:

* ``Guardian`` is resolved through ``Guardian.user``. ``Guardian.email_address`` is used as a
  fallback because guardian users are only created when ``invite_guardian`` is triggered.
* Guardian -> Student links live on the ``Student Guardian`` child table where
  ``parent = <Student>`` and ``parenttype = "Student"``. ``Guardian.students`` is rebuilt in
  ``Guardian.onload`` and wiped in ``Guardian.validate``, so it is never persisted data. Rows
  of the reverse child table (``Guardian Student``, where ``parent = <Guardian>``) are also
  honoured to cover records that were maintained from the Guardian side.
"""

import frappe
from frappe import _

GUEST_USERS = ("Guest", "Administrator")

PERSONA_ROLES = {
	"Student": "Student",
	"Guardian": "Guardian",
	"Instructor": "Instructor",
}


def get_guardian_for_user(user: str | None = None) -> str | None:
	"""Return the ``Guardian`` name linked to ``user``, defaulting to the session user."""
	user = user or frappe.session.user

	if not user or user in GUEST_USERS:
		return None

	guardian = frappe.db.get_value("Guardian", {"user": user}, "name")
	if not guardian:
		guardian = frappe.db.get_value("Guardian", {"email_address": user}, "name")

	return guardian


def require_guardian(user: str | None = None) -> str:
	"""Return the current user's ``Guardian`` name or raise ``PermissionError``."""
	guardian = get_guardian_for_user(user)
	if not guardian:
		frappe.throw(
			_("No guardian profile is linked to this account."),
			frappe.PermissionError,
			title=_("Not Permitted"),
		)

	return guardian


def get_guardian_students(guardian: str) -> list[str]:
	"""Return the names of every ``Student`` linked to ``guardian``."""
	students = frappe.get_all(
		"Student Guardian",
		filters={"guardian": guardian, "parenttype": "Student"},
		pluck="parent",
	)

	students += frappe.get_all(
		"Guardian Student",
		filters={"parent": guardian, "parenttype": "Guardian"},
		pluck="student",
	)

	return sorted(student for student in set(students) if student)


def get_user_personas(user: str | None = None) -> list[str]:
	"""Return every education persona the user holds a role for."""
	roles = set(frappe.get_roles(user or frappe.session.user))
	return [persona for persona, role in PERSONA_ROLES.items() if role in roles]
