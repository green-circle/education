

import frappe

def get_student_guardians(student):
	"""Returns List of Guardians of a Student.

	:param student: Student.
	"""
	guardians = frappe.get_all(
		"Student Guardian", fields=["guardian"], filters={"parent": student}
	)
	return guardians

def get_student_user(student_id):
    return frappe.db.get_value("Student", student_id, "user")


def get_guardian_user(guardian_id):
    return frappe.db.get_value("Guardian", guardian_id, "user")