# Copyright (c) 2015, Frappe Technologies and contributors
# For license information, please see license.txt


import json

import frappe
from frappe import _
from frappe.email.doctype.email_group.email_group import add_subscribers
from frappe.utils import flt, getdate, today


PORTAL_STUDENT_FIELDS = [
	"name",
	"student_name",
	"student_email_id",
	"student_mobile_number",
	"image",
	"gender",
	"blood_group",
	"nationality",
	"date_of_birth",
	"joining_date",
	"address_line_1",
	"address_line_2",
	"city",
	"state",
	"pincode",
	"country",
]

PROGRAM_ENROLLMENT_FIELDS = [
	"name as program_enrollment",
	"program",
	"student_name",
	"student_batch_name as student_batch",
	"student_category",
	"academic_term",
	"academic_year",
]


@frappe.whitelist()
def check_attendance_records_exist(course_schedule=None, student_group=None, date=None):
	"""Check if Attendance Records are made against the specified Course Schedule or Student Group for given date.

	:param course_schedule: Course Schedule.
	:param student_group: Student Group.
	:param date: Date.
	"""
	if course_schedule:
		return frappe.get_list(
			"Student Attendance", filters={"course_schedule": course_schedule}
		)
	else:
		return frappe.get_list(
			"Student Attendance", filters={"student_group": student_group, "date": date}
		)


@frappe.whitelist()
def mark_attendance(
	students_present,
	students_absent,
	course_schedule=None,
	student_group=None,
	date=None,
):
	"""Creates Multiple Attendance Records.

	:param students_present: Students Present JSON.
	:param students_absent: Students Absent JSON.
	:param course_schedule: Course Schedule.
	:param student_group: Student Group.
	:param date: Date.
	"""
	if student_group:
		academic_year = frappe.db.get_value("Student Group", student_group, "academic_year")
		if academic_year:
			year_start_date, year_end_date = frappe.db.get_value(
				"Academic Year", academic_year, ["year_start_date", "year_end_date"]
			)
			if getdate(date) < getdate(year_start_date) or getdate(date) > getdate(
				year_end_date
			):
				frappe.throw(
					_("Attendance cannot be marked outside of Academic Year {0}").format(academic_year)
				)

	present = json.loads(students_present)
	absent = json.loads(students_absent)

	for d in present:
		make_attendance_records(
			d["student"],
			d["student_name"],
			"Present",
			course_schedule,
			student_group,
			date,
		)

	for d in absent:
		make_attendance_records(
			d["student"],
			d["student_name"],
			"Absent",
			course_schedule,
			student_group,
			date,
		)

	frappe.db.commit()
	frappe.msgprint(_("Attendance has been marked successfully."))


def make_attendance_records(
	student, student_name, status, course_schedule=None, student_group=None, date=None
):
	"""Creates/Update Attendance Record.

	:param student: Student.
	:param student_name: Student Name.
	:param course_schedule: Course Schedule.
	:param status: Status (Present/Absent/Leave).
	"""
	student_attendance = frappe.get_doc(
		{
			"doctype": "Student Attendance",
			"student": student,
			"course_schedule": course_schedule,
			"student_group": student_group,
			"date": date,
		}
	)
	if not student_attendance:
		student_attendance = frappe.new_doc("Student Attendance")
	student_attendance.student = student
	student_attendance.student_name = student_name
	student_attendance.course_schedule = course_schedule
	student_attendance.student_group = student_group
	student_attendance.date = date
	student_attendance.status = status
	student_attendance.save()
	student_attendance.submit()


@frappe.whitelist()
def get_course_schedule_events(start, end, filters=None):
	"""Returns events for Course Schedule Calendar view rendering.

	:param start: Start date-time.
	:param end: End date-time.
	:param filters: Filters (JSON).
	"""
	from frappe.desk.calendar import get_event_conditions

	conditions = get_event_conditions("Course Schedule", filters)

	data = frappe.db.sql(
		"""select name, course, color,
			timestamp(schedule_date, from_time) as from_time,
			timestamp(schedule_date, to_time) as to_time,
			room, student_group, 0 as 'allDay'
		from `tabCourse Schedule`
		where ( schedule_date between %(start)s and %(end)s )
		{conditions}""".format(
			conditions=conditions
		),
		{"start": start, "end": end},
		as_dict=True,
		update={"allDay": 0},
	)

	return data

@frappe.whitelist()
def get_assessment_details(assessment_plan):
	"""Returns Assessment Criteria  and Maximum Score from Assessment Plan Master.

	:param Assessment Plan: Assessment Plan
	"""
	return frappe.get_all(
		"Assessment Plan Criteria",
		fields=["assessment_criteria", "maximum_score", "docstatus"],
		filters={"parent": assessment_plan},
		order_by="idx",
	)

@frappe.whitelist()
def get_grade(grading_scale, percentage):
	"""Returns Grade based on the Grading Scale and Score.

	:param Grading Scale: Grading Scale
	:param Percentage: Score Percentage Percentage
	"""
	grading_scale_intervals = {}
	if not hasattr(frappe.local, "grading_scale"):
		grading_scale = frappe.get_all(
			"Grading Scale Interval",
			fields=["grade_code", "threshold"],
			filters={"parent": grading_scale},
		)
		frappe.local.grading_scale = grading_scale
	for d in frappe.local.grading_scale:
		grading_scale_intervals.update({d.threshold: d.grade_code})
	intervals = sorted(grading_scale_intervals.keys(), key=float, reverse=True)
	for interval in intervals:
		if flt(percentage) >= interval:
			grade = grading_scale_intervals.get(interval)
			break
		else:
			grade = ""
	return grade



@frappe.whitelist()
def get_current_enrollment(student, academic_year=None):
	# If academic_year is not passed, use today's date
	compare_date = getdate(academic_year) if academic_year else getdate(today())

	program_enrollment_list = frappe.db.sql(
		"""
		SELECT
			pe.name AS program_enrollment, pe.student_name, pe.program, pe.student_batch_name AS student_batch,
			pe.student_category, pe.academic_term, pe.academic_year
		FROM
			`tabProgram Enrollment` pe
		JOIN
			`tabAcademic Year` ay ON pe.academic_year = ay.name
		WHERE
			pe.student = %s
			AND ay.year_end_date >= %s
		ORDER BY
			pe.creation
		""",
		(student, compare_date),
		as_dict=1,
	)

	if program_enrollment_list:
		return program_enrollment_list[0]
	else:
		return None





@frappe.whitelist()
def get_user_role():
	if frappe.session.user == "Guest":
		frappe.throw(_("Authentication failed"), exc=frappe.AuthenticationError)

	roles = frappe.get_roles()

	if "Guardian" in roles:
		return "Guardian"

	if "Student" in roles:
		return "Student"

	return None



@frappe.whitelist()
def get_course_schedule_for_student_old(program_name, student_groups):
	# student_groups = [sg.get("label") for sg in student_groups]

	schedule = frappe.db.get_list(
		"Course Schedule",
		fields=[
			"program",
			"student_group",
			"schedule_date",
			"room",
			"class_schedule_color",
			"course",
			"from_time",
			"to_time",
			"instructor",
			"title",
			"name",
		],
		filters={"program": program_name, "student_group": ["in", student_groups]},
		order_by="schedule_date asc",
	)

	return schedule


@frappe.whitelist()
def get_course_schedule_for_student(program_name, student_groups, from_date=None, to_date=None):
    """
    Returns course schedules for a student.
    
    :param program_name: The program name
    :param student_groups: List of student group names (JSON string or list)
    :param from_date: Start date "YYYY-MM-DD" (optional)
    :param to_date: End date "YYYY-MM-DD" (optional)
    
    Examples:
    - No dates: Returns all schedules
    - from_date only: Returns schedules from this date onwards
    - to_date only: Returns schedules up to this date
    - Both dates: Returns schedules in the range
    """
    
    # Parse student_groups if it's a JSON string
    if isinstance(student_groups, str):
        try:
            student_groups = json.loads(student_groups)
        except json.JSONDecodeError:
            student_groups = [student_groups]
    
    # Build filters
    filters = {
        "program": program_name,
        "student_group": ["in", student_groups],
    }
    
    # Add date filters
    if from_date and to_date:
        filters["schedule_date"] = ["between", [from_date, to_date]]
    elif from_date:
        filters["schedule_date"] = [">=", from_date]
    elif to_date:
        filters["schedule_date"] = ["<=", to_date]
    
    schedule = frappe.db.get_list(
        "Course Schedule",
        fields=[
            "program", "student_group", "schedule_date", "room",
            "class_schedule_color", "course", "from_time", "to_time",
            "instructor", "title", "name",
        ],
        filters=filters,
        order_by="schedule_date asc, from_time asc",
    )
    
    return schedule


















