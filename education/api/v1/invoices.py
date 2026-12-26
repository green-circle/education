

import frappe
from frappe import _
import json


@frappe.whitelist(methods=["GET"])
def ping():
	return {"message": "pong"}


@frappe.whitelist(methods=["GET"])
def get_students_invoices(students):
    # Ensure the user has permission
    # check_permission("Student", "invoices") 
    
    # 1. Parse the 'students' parameter into a Python list
    if isinstance(students, str):
        try:
            # Try to parse as JSON array first (e.g., '["STU001", "STU002"]')
            students_list = json.loads(students)
        except json.JSONDecodeError:
            # Fallback: treat as comma-separated string (e.g., "STU001,STU002")
            students_list = [s.strip() for s in students.split(',') if s.strip()]
    else:
        # If it's already a list from internal Python call
        students_list = students

    # Ensure it's actually a list
    if not isinstance(students_list, list):
        students_list = [students_list]

    # If list is empty, return empty result
    if not students_list:
        return []

    # 2. Query the database using the list
    sales_invoices = frappe.db.get_list(
        "Sales Invoice",
        filters={
            "student": ["in", students_list],
            "status": ["in", ["Paid", "Unpaid", "Overdue", "Partly Paid"]],
            "docstatus": 1,
        },
        fields=[
            "name",
            "status",
            "student",
            "due_date",
            "fee_schedule",
            # "student_group",
            "outstanding_amount",
            "currency",
            "grand_total",
        ],
        order_by="status desc",
    )

    formatted_invoices = []
    for si in sales_invoices:
        student_program_invoice_status = {}
        student_program_invoice_status["student"] = si.student
        student_program_invoice_status["status"] = si.status
        # student_program_invoice_status["student_group"] = si.student_group
        student_program_invoice_status["program"] = get_program_from_fee_schedule(
            si.fee_schedule
        )
        symbol = get_currency_symbol(si.get("currency", "PKR"))
        student_program_invoice_status["amount"] = symbol + " " + str(si.outstanding_amount)
        student_program_invoice_status["name"] = si.name
        
        if si.status == "Paid":
            student_program_invoice_status["amount"] = symbol + " " + str(si.grand_total)
            student_program_invoice_status["payment_date"] = get_posting_date_from_payment_entry_against_sales_invoice(si.name)
            student_program_invoice_status["due_date"] = "-"
        else:
            student_program_invoice_status["due_date"] = si.due_date
            student_program_invoice_status["payment_date"] = "-"

        formatted_invoices.append(student_program_invoice_status)
		

    print_format = get_fees_print_format() or "Standard"

	    # Assign directly to frappe.local.response to bypass the "message" wrapper
    frappe.local.response.update({
        "invoices": formatted_invoices,
        "print_format": print_format
    })

def check_permission(student, resource_type):
	user = frappe.session.user
	if user == "Administrator":
		return

	student_user = frappe.db.get_value("Student", student, "user")
	if student_user == user:
		return

	if is_guardian_of(student, user):
		return

	raise frappe.PermissionError(
            _("You are not authorized to access this student's {0}".format(resource_type))
        )



def is_guardian_of(student, user=None):
	"""Returns True if the user is a guardian of the given student."""
	guardian = get_guardian_for_user(user)
	if not guardian:
		return False

	return bool(
		frappe.db.exists(
			"Student Guardian",
			{
				"parent": student,
				"parenttype": "Student",
				"guardian": guardian,
			},
		)
	)


def get_guardian_for_user(user=None):
	"""Returns the Guardian linked to the given user (defaults to session user).

	Matches on the Guardian `user` link first, then falls back to
	`email_address` for guardians invited before a User was linked.
	"""
	user = user or frappe.session.user
	if not user or user in ("Guest", "Administrator"):
		return None

	guardian = frappe.db.get_value("Guardian", {"user": user}, "name")
	if not guardian:
		guardian = frappe.db.get_value("Guardian", {"email_address": user}, "name")
	return guardian


def get_program_from_fee_schedule(fee_schedule):

	program = frappe.db.get_value(
		"Fee Schedule", filters={"name": fee_schedule}, fieldname=["program"]
	)
	return program


def get_currency_symbol(currency):
	return frappe.db.get_value("Currency", currency, "symbol") or currency


def get_posting_date_from_payment_entry_against_sales_invoice(sales_invoice):
	payment_entry = frappe.qb.DocType("Payment Entry")
	payment_entry_reference = frappe.qb.DocType("Payment Entry Reference")

	q = (
		frappe.qb.from_(payment_entry)
		.inner_join(payment_entry_reference)
		.on(payment_entry.name == payment_entry_reference.parent)
		.select(payment_entry.posting_date)
		.where(payment_entry_reference.reference_name == sales_invoice)
	).run(as_dict=1)

	if len(q) > 0:
		payment_date = q[0].get("posting_date")
		return payment_date


def get_fees_print_format():
	return frappe.db.get_value(
		"Property Setter",
		dict(property="default_print_format", doc_type="Sales Invoice"),
		"value",
	)