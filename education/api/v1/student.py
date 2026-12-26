


import frappe
from frappe import _
from frappe.utils import cstr, today, getdate, flt


@frappe.whitelist()
def get_student_summary(student, student_group):
    """
    Returns a dashboard summary for a student:
    - Current month attendance stats
    - Today's scheduled classes
    - Due fees (unpaid student invoices)
    """
    # Verify the user has permission to view this student (handles student-self and guardian checks)
    check_permission(student, "summary")

    # 1. Attendance for current month
    attendance = get_current_month_attendance(student, student_group)

    # 2. Today's scheduled classes
    today_classes = get_today_scheduled_classes(student, student_group)

    # 3. Due fees
    due_fees = get_student_due_fees(student)

    return {
        "attendance": attendance,
        "today_scheduled_classes": today_classes,
        "due_fees": due_fees,
    }


def get_current_month_attendance(student, student_group):
    """Returns attendance summary for the current month."""
    from datetime import datetime
    
    now = datetime.now()
    first_day = now.replace(day=1).strftime("%Y-%m-%d")
    last_day = today()
    
    # Base filters
    filters = {
        "student": student,
        "docstatus": 1,
        "date": ["between", [first_day, last_day]]
    }
    
    # Add student_group filter if provided
    if student_group:
        filters["student_group"] = student_group
    
    # Get all attendance records for current month
    records = frappe.get_all(
        "Student Attendance",
        filters=filters,
        fields=["status", "date"]
    )
    
    total = len(records)
    present = sum(1 for r in records if r.status == "Present")
    absent = sum(1 for r in records if r.status == "Absent")
    
    # Calculate percentage (avoid division by zero)
    percentage = round((present / total) * 100, 2) if total > 0 else 0
    
    return {
        "total_marked": total,
        "present": present,
        "absent": absent,
        "percentage": percentage,
        "month": now.strftime("%B %Y"),
        "from_date": first_day,
        "to_date": last_day
    }


def get_today_scheduled_classes(student, student_group):
    """Returns today's scheduled classes for the student."""
    today_date = today()
    
    # Get the student's program from Student Group
    program = None
    if student_group:
        program = frappe.db.get_value("Student Group", student_group, "program")
    
    if not program:
        return []
    
    # Build filters for today's schedule
    filters = {
        "schedule_date": today_date,
        "program": program
    }
    
    # Add student_group filter if provided
    if student_group:
        filters["student_group"] = student_group
    
    schedules = frappe.get_all(
        "Course Schedule",
        filters=filters,
        fields=[
            "name", "title", "course", "instructor", 
            "from_time", "to_time", "room", "schedule_date",
            "program", "student_group"
        ],
        order_by="from_time asc"
    )
    
    # Get instructor names for display
    for schedule in schedules:
        if schedule.get("instructor"):
            schedule["instructor_name"] = frappe.db.get_value(
                "Instructor", schedule.instructor, "instructor_name"
            ) or schedule.instructor
        if schedule.get("course"):
            schedule["course_name"] = frappe.db.get_value(
                "Course", schedule.course, "course_name"
            ) or schedule.course
    
    return schedules


def get_student_due_fees(student):
    """Returns due fees (unpaid/overdue invoices) for the student."""
    # In ERPNext Education, Sales Invoices linked to students have a 'student' field
    # Get all unpaid or overdue invoices for this student
    
    try:
        # Check if Sales Invoice has a 'student' field (Education setup)
        meta = frappe.get_meta("Sales Invoice")
        has_student_field = meta.has_field("student")
        
        if not has_student_field:
            # If no student field, return empty (standard ERP setup, not education fees)
            return {
                "total_due": 0,
                "currency": "USD",
                # "invoices": []
            }
        
        # Get unpaid invoices linked to this student
        invoices = frappe.get_all(
            "Sales Invoice",
            filters={
                "student": student,
                "docstatus": 1,
                "status": ["in", ["Unpaid", "Overdue"]]
            },
            fields=[
                "name", "customer", "posting_date", "due_date",
                "grand_total", "outstanding_amount", "status", "currency"
            ],
            order_by="due_date asc"
        )
        
        # Calculate total due
        total_due = sum(flt(inv.outstanding_amount) for inv in invoices)
        currency = invoices[0].currency if invoices else "USD"
        
        # Format dates for display
        for inv in invoices:
            inv["is_overdue"] = getdate(inv.due_date) < getdate(today()) if inv.due_date else False
        
        return {
            "total_due": total_due,
            "currency": currency,
            "invoice_count": len(invoices),
            # "invoices": invoices
        }
        
    except Exception as e:
        frappe.log_error(
            title="Student Due Fees Error",
            message=f"Failed to fetch due fees for {student}: {e}"
        )
        return {
            "total_due": 0,
            "currency": "USD",
            "invoices": [],
            "error": str(e)
        }

@frappe.whitelist()
def get_student_attendance(student, student_group):
	check_permission(student, "attendance")

	return frappe.db.get_list(
		"Student Attendance",
		filters={
			"student": student,
			"student_group": student_group,
			"docstatus": 1,
		},
		fields=["date", "status", "name", "student", "student_group"],
	)


def get_student_guardians(student):
	"""Returns List of Guardians of a Student.

	:param student: Student.
	"""
	guardians = frappe.get_all(
		"Student Guardian", fields=["guardian"], filters={"parent": student}
	)
	return guardians


@frappe.whitelist()
def get_student_group_students(student_group, include_inactive=0):
	"""Returns List of student, student_name in Student Group.

	:param student_group: Student Group.
	"""
	if not frappe.has_permission("Student Group", "read", student_group):
		raise frappe.PermissionError(_("You are not authorized to access this student group"))

	if include_inactive:
		students = frappe.get_all(
			"Student Group Student",
			fields=["student", "student_name"],
			filters={"parent": student_group},
			order_by="group_roll_number",
		)
	else:
		students = frappe.get_all(
			"Student Group Student",
			fields=["student", "student_name"],
			filters={"parent": student_group, "active": 1},
			order_by="group_roll_number",
		)
	return students

import frappe
from frappe.utils import cstr

@frappe.whitelist()
def get_student_assessment_results(academic_year, program, student):
    """Returns assessment results for a specific student in an academic year.
    :param academic_year: Academic Year
    :param student_group: Student Group (can be used for additional logic/verification)
    :param student: Student ID
    """
    if not frappe.has_permission("Assessment Result", "read"):
        raise frappe.PermissionError("Not Authorized")

    # 1. Fetch all Assessment Results for this student and academic year
    results = frappe.get_all(
        "Assessment Result",
        filters={
            "student": student,
            "academic_year": academic_year,
            
            "program": program,
            "docstatus": ["!=", 2]  # Exclude cancelled documents
        },
        fields=["name", "student","assessment_group", "maximum_score","student_group", "course", "total_score", "grade", "comment", "docstatus"],
        order_by="creation desc"
    )

    formatted_results = []

    # 2. Loop through results and format them like your reference code
    for result in results:
        # Fetch the child table details (Assessment Criteria scores)
        details = frappe.get_all(
            "Assessment Result Detail",
            filters={"parent": result.name},
            fields=["assessment_criteria", "maximum_score", "score", "grade"]
        )

        student_result = {}
        for d in details:
            student_result.update({d.assessment_criteria: [cstr(d.maximum_score), cstr(d.score), d.grade]})
        
        student_result.update(
            {
                "total_score": [cstr(result.total_score), result.grade],
                "comment": result.comment,
            }
        )

        formatted_results.append({
            "name": result.name,
            "student_id": result.student,
            "student_group": result.student_group,
            "assessment_group": result.assessment_group,
            # "assessment_plan": result.assessment_plan,
            "course": result.course,
            "maximum_score": result.maximum_score,
            "docstatus": result.docstatus,
            "assessment_details": student_result
        })

    return formatted_results

@frappe.whitelist()
def get_student_logs(student, limit_start=0, limit_page_length=20):
    """
    Returns paginated Student Log entries for a specific student.
    
    :param student: Student ID (e.g., EDU-STU-2026-00001)
    :param limit_start: Pagination start (default 0)
    :param limit_page_length: Page size (default 20)
    :return: Dict with logs and total count
    """
    if not student:
        frappe.throw(_("student is required"), frappe.ValidationError)
    
    # check_permission(student, "Student Log")
    
    # Get total count for pagination
    total_count = frappe.db.count("Student Log", filters={"student": student})
    
    logs = frappe.get_all(
        "Student Log",
        filters={"student": student},
        fields=[
            "name",
            "academic_year",
            "program",
            "student",
            "student_name",
            "student_batch",
            "type",
            "date",
            "log",
            "docstatus",
            "creation"
        ],
        order_by="date desc",
        start=int(limit_start),
        page_length=int(limit_page_length)
    )
    
    frappe.local.response.update({
        "logs": logs,
        "total_count": total_count,
        "limit_start": int(limit_start),
        "limit_page_length": int(limit_page_length),
        "has_more": (int(limit_start) + int(limit_page_length)) < total_count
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


@frappe.whitelist()
def get_student_leaves(student):
	return frappe.db.get_list(
			"Student Leave Application",
			filters={
				"student": student,
				# "student_group": student_group,
				# "docstatus": 1,
			},
			fields=["attendance_based_on", "docstatus", "name", "creation", "student_name", "student", "student_group","to_date", "from_date", "reason"],
		)

@frappe.whitelist()
def apply_leave(leave_data, program_name):
	attendance_based_on_course_schedule = frappe.db.get_single_value(
		"Education Settings", "attendance_based_on_course_schedule"
	)
	if attendance_based_on_course_schedule:
		create_student_leave_application_based_on_course_schedule(leave_data, program_name)
	else:
		create_student_leave_application_based_on_student_group(leave_data, program_name)


def create_student_leave_application_based_on_course_schedule(leave_data, program_name):
	course_schedule_in_leave_period = frappe.db.get_list(
		"Course Schedule",
		fields=["name", "schedule_date"],
		filters={
			"program": program_name,
			"schedule_date": [
				"between",
				[leave_data.get("from_date"), leave_data.get("to_date")],
			],
		},
		order_by="schedule_date asc",
	)
	if not course_schedule_in_leave_period:
		frappe.throw(_("No classes found in the leave period"))

	student_leave_application = frappe.new_doc("Student Leave Application")
	student_leave_application.student = leave_data.get("student")
	student_leave_application.student_name = leave_data.get("student_name")
	student_leave_application.attendance_based_on = "Course Schedule"
	student_leave_application.course_schedule = course_schedule_in_leave_period[0].get(
		"name"
	)
	student_leave_application.from_date = leave_data.get("from_date")
	student_leave_application.to_date = leave_data.get("to_date")
	student_leave_application.reason = leave_data.get("reason")
	student_leave_application.save()


def create_student_leave_application_based_on_student_group(leave_data, program_name):
	student_groups = get_student_groups(leave_data.get("student"), program_name)

	if not student_groups:
		frappe.throw(_("No student groups found for the student"))

	student_leave_application = frappe.new_doc("Student Leave Application")
	student_leave_application.student = leave_data.get("student")
	student_leave_application.student_name = leave_data.get("student_name")
	student_leave_application.attendance_based_on = "Student Group"
	student_leave_application.student_group = student_groups[0].get("label")
	student_leave_application.from_date = leave_data.get("from_date")
	student_leave_application.to_date = leave_data.get("to_date")
	student_leave_application.reason = leave_data.get("reason")
	student_leave_application.save()


def get_student_groups(student, program_name):
	# student = 'EDU-STU-2023-00043'

	student_group = frappe.qb.DocType("Student Group")
	student_group_students = frappe.qb.DocType("Student Group Student")

	student_group_query = (
		frappe.qb.from_(student_group)
		.inner_join(student_group_students)
		.on(student_group.name == student_group_students.parent)
		.select((student_group_students.parent).as_("label"))
		.where(student_group_students.student == student)
		.where(student_group.program == program_name)
		.run(as_dict=1)
	)

	return student_group_query