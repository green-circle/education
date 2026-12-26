import frappe

@frappe.whitelist()
def get_group_context(student_group):
    """Returns instructors, students, and courses for a student group"""
    
    group = frappe.get_doc("Student Group", student_group)
    
    context = {
        "instructors": _get_instructors(group.name),
        "students": _get_students(group.name), 
        "courses": [],
        "newsletters": _get_group_newsletters(student_group),
    }

    if group.program:
        context["courses"] = _get_course_list_based_on_program(group.program)
        
    return context
    

def _get_instructors(student_group):
    # 1. Get list of instructor IDs from the child table
    instructor_ids = frappe.get_all(
        "Student Group Instructor", {"parent": student_group}, pluck="instructor"
    )
    
    if not instructor_ids:
        return []
        
    # 2. Fetch name, full_name, and image from the Instructor doctype
    return frappe.get_all(
        "Instructor",
        filters={"name": ["in", instructor_ids]},
        fields=["name", "instructor_name as full_name", "image"]
    )

def _get_students(student_group):
    # 1. Get list of student IDs from the child table
    student_ids = frappe.get_all(
        "Student Group Student", {"parent": student_group}, pluck="student"
    )
    
    if not student_ids:
        return []
        
    # 2. Fetch name, full_name, and image from the Student doctype
    return frappe.get_all(
        "Student",
        filters={"name": ["in", student_ids]},
        fields=["name", "student_name as full_name", "image"]
    )

def _get_course_list_based_on_program(program_name):
    if not program_name:
        return []
        
    program = frappe.get_doc("Program", program_name)

    # 1. Get a list of all course IDs in this program
    course_ids = [course.course for course in program.courses]
    
    if not course_ids:
        return []

    # 2. Fetch ALL topics for ALL these courses in a single query (prevents N+1 query issue)
    topics_data = frappe.get_all(
        "Course Topic", 
        filters={"parent": ["in", course_ids]},
        fields=["parent", "topic", "topic_name"]
    )

    # 3. Group the topics by their parent course
    topics_map = {}
    for t in topics_data:
        if t.parent not in topics_map:
            topics_map[t.parent] = []
        topics_map[t.parent].append({
            "topic": t.topic,
            "topic_name": t.topic_name
        })

    # 4. Build the final list containing courses and their grouped topics
    course_list = []
    for course in program.courses:
        course_list.append({
            "course": course.course,
            "course_name": course.course_name,
            "topics": topics_map.get(course.course, []) # Attach the topics list, default to empty list
        })
        
    return course_list

def _get_group_newsletters(student_group):
    """
    Returns a list of Newsletter updates for a specific Student Group.
    """
    if not student_group:
        return []

    # 1. Find Newsletter IDs where the Email Group matches the student_group
    newsletter_names = frappe.get_all(
        "Newsletter Email Group",
        filters={"email_group": student_group},
        pluck="parent"
    )

    if not newsletter_names:
        return []

    # 2. Fetch the actual Newsletters using those IDs
    updates = frappe.get_all(
        "Newsletter",
        filters={
            "name": ["in", newsletter_names]
        },
        fields=["name", "subject", "content_type", "docstatus", "message", "creation", "sender_name"],
        order_by="creation desc",
        limit=50
    )

    if not updates:
        return []

    # 3. Fetch ALL attachments for ALL newsletters in ONE single query
    all_attachments = frappe.get_all(
        "File",
        filters={
            "attached_to_doctype": "Newsletter",
            "attached_to_name": ["in", newsletter_names]
        },
        fields=["attached_to_name", "file_url", "file_name"]
    )

    # 4. Group attachments by the newsletter name
    attachments_map = {}
    for att in all_attachments:
        if att.attached_to_name not in attachments_map:
            attachments_map[att.attached_to_name] = []
            
        attachments_map[att.attached_to_name].append({
            "file_url": att.file_url,
            "file_name": att.file_name
        })

    # 5. Build the final feed using the pre-fetched attachments
    feed = []
    for update in updates:
        feed.append({
            "id": update.name,
            "title": update.subject,
            "sender_name": update.sender_name,
            "content_type": update.content_type,
            "message": update.message, 
            "timestamp": update.creation,
            "docstatus": update.docstatus,
            "attachments": attachments_map.get(update.name, []) # Get from map, default to empty list
        })

    return feed