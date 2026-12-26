"""Guardian endpoints for the mobile app.

The guardian is always derived from ``frappe.session.user`` (see
``green_education_suit.api.utils.identity``), so a guardian can only ever read their own
profile and their own children.

Response shape
--------------
Single objects are returned as-is (``frappe`` wraps them in the ``message`` key); list
endpoints return the pagination envelope built by
``green_education_suit.api.utils.response.paginated``.

Note
----
``Student.exit`` cannot be used: ``exit`` is a reserved word in MariaDB so the column is
never created, and the flag is silently dropped on save. A student is therefore treated as
exited when ``date_of_leaving`` is set (or the student is disabled).
"""

import frappe
from frappe.types import DF

from education.utils.identity import get_guardian_students, require_guardian
# from edusync.api.utils.response import get_offset_limit, paginated

GUARDIAN_FIELDS = (
	"name",
	"guardian_name",
	"email_address",
	"mobile_number",
	"alternate_number",
	"image",
	"gender",
	"date_of_birth",
	"blood_group",
	"nationality",
	"occupation",
	"designation",
	"work_address",
	"user",
)

USER_FIELDS = (
	"name",
	"email",
	"full_name",
	"mobile_no",
	"user_image",
	"enabled",
)

STUDENT_FIELDS = (
	"name",
	"student_name",
	"first_name",
	"last_name",
	"image",
	"gender",
	"date_of_birth",
	"blood_group",
	"student_email_id",
	"student_mobile_number",
	"enabled",
	"date_of_leaving",
)

SCHOOL_FIELDS = (
	"school_college_name_abbreviation",
	"school_college_logo",
	"current_academic_year",
	"current_academic_term",
)


@frappe.whitelist(methods=["GET"])
def get_guardian_portal_context() -> dict:
	"""Return the logged in guardian's profile along with the basic school context."""
	guardian_name = require_guardian()
	guardian = frappe.db.get_value("Guardian", guardian_name, GUARDIAN_FIELDS, as_dict=True)

	user = None
	if guardian.user:
		user = frappe.db.get_value("User", guardian.user, USER_FIELDS, as_dict=True)

	school_settings = frappe.db.get_singles_dict("Education Settings")


	frappe.local.response.update({
		"guardian": guardian,
		"user": user,
		"school": {field: school_settings.get(field) for field in SCHOOL_FIELDS},
		"students": _get_my_students(),
	})

	


@frappe.whitelist(methods=["GET"])
def get_my_students(
	include_exited: DF.Check = 0,
) -> dict:
	"""Return the students (children) linked to the logged in guardian.

	:param include_exited: also return students that are disabled or have exited
	:param page: 1-based page number
	:param page_size: records per page, capped at 100
	"""
	

	return  {
		"students": _get_my_students(include_exited=include_exited),
	}
	# //paginated(items, total, page, page_size)


def _get_my_students(
	include_exited: DF.Check = 0,
):
	
	guardian = require_guardian()
	linked_students = get_guardian_students(guardian)

	if not linked_students:
		return []

	filters = {"name": ["in", linked_students]}
	if not include_exited:
		filters.update({"enabled": 1, "date_of_leaving": ["is", "not set"]})

	# total = frappe.db.count("Student", filters)
	# offset, limit = get_offset_limit(page, page_size)

	students = frappe.get_all(
		"Student",
		filters=filters,
		fields=list(STUDENT_FIELDS),
		order_by="student_name asc",
		# limit=limit,
		# offset=offset,
	)

	if not students:
		return []

	student_names = [student.name for student in students]
	relations = _get_relations(guardian, student_names)
	enrollments = _get_latest_enrollments(student_names)
	student_groups = _get_student_groups(student_names)

	items = []
	for student in students:
		enrollment = enrollments.get(student.name) or {}
		items.append(
			{
				"name": student.name,
				"student_name": student.student_name,
				"first_name": student.first_name,
				"last_name": student.last_name,
				"image": student.image,
				"gender": student.gender,
				"date_of_birth": student.date_of_birth,
				"blood_group": student.blood_group,
				"student_email_id": student.student_email_id,
				"student_mobile_number": student.student_mobile_number,
				"enabled": student.enabled,
				"date_of_leaving": student.date_of_leaving,
				"exit": bool(student.date_of_leaving),
				"is_active": bool(student.enabled) and not student.date_of_leaving,
				"relation": relations.get(student.name),
				"program": enrollment.get("program"),
				"academic_year": enrollment.get("academic_year"),
				"academic_term": enrollment.get("academic_term"),
				"student_batch": enrollment.get("student_batch_name"),
				"student_groups": student_groups.get(student.name, []),
			}
		)

	return  items
	
	# //paginated(items, total, page, page_size)


def _get_relations(guardian: str, students: list[str]) -> dict:
	"""Return ``{student: relation}`` for the calling guardian and the given students."""
	rows = frappe.get_all(
		"Student Guardian",
		filters={"guardian": guardian, "parent": ["in", students]},
		fields=["parent", "relation"],
	)
	return {row.parent: row.relation for row in rows}


def _get_latest_enrollments(students: list[str]) -> dict:
	"""Return ``{student: latest submitted Program Enrollment}``."""
	rows = frappe.get_all(
		"Program Enrollment",
		filters={"student": ["in", students], "docstatus": 1},
		fields=[
			"student",
			"program",
			"academic_year",
			"academic_term",
			"student_batch_name",
			"enrollment_date",
		],
		order_by="enrollment_date desc, creation desc",
	)

	latest = {}
	for row in rows:
		latest.setdefault(row.student, row)

	return latest


def  _get_student_groups(students: list[str]) -> dict:
	"""Return ``{student: [active student group details]}``."""
	memberships = frappe.get_all(
		"Student Group Student",
		filters={"student": ["in", students], "active": 1},
		fields=["student", "parent", "group_roll_number"],
	)

	if not memberships:
		return {}

	group_names = list({membership.parent for membership in memberships})
	groups = frappe.get_all(
		"Student Group",
		filters={"name": ["in", group_names], "disabled": 0},
		fields=["name", "student_group_name", "program", "academic_year", "batch","academic_term", "course", "group_based_on"],
		limit=len(group_names),
	)
	group_details = {group.name: group for group in groups}

	result = {}
	for membership in memberships:
		group = group_details.get(membership.parent)
		if not group:
			continue

		result.setdefault(membership.student, []).append(
			{
				"name": group.name,
				"student_group_name": group.student_group_name,
				"program": group.program,
				"academic_year": group.academic_year,
				"academic_term": group.academic_term,
				"batch": group.batch,
				"course": group.course,
				"group_based_on":group.group_based_on,
				"group_roll_number": membership.group_roll_number,
			}
		)

	return result


