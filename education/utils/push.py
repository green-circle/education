# edusyn/utils/push.py

import frappe
from frappe.push_notification import PushNotification

PROJECT_NAME = "baab"  # Must match your PWA Push Project name in Frappe

# def get_project_name() -> str:
#     """Read the push project from Edusync Settings, fall back to PROJECT_NAME."""
#     return frappe.db.get_single_value("Baab Settings", "push_project_name") or PROJECT_NAME


def add_token(fcm_token: str) -> dict:
	success, message = PushNotification(PROJECT_NAME).add_token(frappe.session.user, fcm_token)
	return {"success": success, "message": message, "project": PROJECT_NAME}


def remove_token(fcm_token: str) -> dict:
	success, message = PushNotification(PROJECT_NAME).remove_token(frappe.session.user, fcm_token)
	return {"success": success, "message": message}

def get_topic_name_for_group(student_group):
    """Convert Student Group name to a safe topic name."""
    return f"class_{frappe.scrub(student_group)}"


def subscribe_user_to_class_topic(user_email, student_group):
    """Subscribe a user to a class push topic."""
    topic_name = get_topic_name_for_group(student_group)
    pn = PushNotification(PROJECT_NAME)
    pn.add_topic(topic_name)
    pn.subscribe_topic(user_email, topic_name)


def unsubscribe_user_from_class_topic(user_email, student_group):
    """Unsubscribe a user from a class push topic."""
    topic_name = get_topic_name_for_group(student_group)
    pn = PushNotification(PROJECT_NAME)
    pn.unsubscribe_topic(user_email, topic_name)


def send_class_update_push(
    group_name: str,
    title: str, body: str,
    link: str | None = None,
    icon: str | None = None,
    data: dict | None = None):

    """Send a push notification to all subscribers of a class topic."""
    topic_name = get_topic_name_for_group(group_name)
    pn = PushNotification(PROJECT_NAME)
    return pn.send_notification_to_topic(
        topic_name,
        title=title,
        body=body,
        link=link,
        icon=icon,
        data=data,
    )

def send_log_notification_to_user(user_email, student_id, student_name, log_type, log_message, log_id=None):
    """Send a push notification to a specific user (guardian) about a student log."""
    pn = PushNotification(PROJECT_NAME)
    
    title = f"New Log for {student_name}"
    body = log_message
    
    return pn.send_notification_to_user(
        user_email,
        title=title,
        body=body,
        data={
            "log_id": log_id,
            "student_name": student_name,
            "path": f"/student/{student_id}/logs",
            "type": "student_log",
            "institute_code": frappe.db.get_single_value("Baab Settings", "institute_code"),
        }
    )

def send_leave_notification_to_user(user_email, student_id, student_name, from_date, to_date, reason, leave_id=None):
    """Send a push notification to a specific user (guardian) about a leave application."""
    pn = PushNotification(PROJECT_NAME)
    
    title = f"Leave Application Approved"
    body = f"{student_name} applied for leave from {from_date} to {to_date}"
    
    return pn.send_notification_to_user(
        user_email,
        title=title,
        body=body,
        data={
            "leave_id": leave_id,
            "student_name": student_name,
            "from_date": from_date,
            "to_date": to_date,
            "path": f"/student/{student_id}/leaves",
            "type": "leave_application",
            "institute_code": frappe.db.get_single_value("Baab Settings", "institute_code"),
        }
    )

def send_attendance_notification_to_user(user_email, student_id, student_name, attendance_date, status, attendance_id=None):
    """Send a push notification to a specific user (guardian) about a student's attendance."""
    pn = PushNotification(PROJECT_NAME)
    
    title = f"Attendance Update"
    body = f"{student_name} was marked as {status} on {attendance_date}"
    
    return pn.send_notification_to_user(
        user_email,
        title=title,
        body=body,
        data={
            "attendance_id": attendance_id,
            "student_name": student_name,
            "attendance_date": attendance_date,
            "status": status,
            "path": f"/student/{student_id}/attendance",
            "type": "attendance_update",
            "institute_code": frappe.db.get_single_value("Baab Settings", "institute_code"),
        }
    )

def send_invoice_notification_to_user(user_email, student_id, student_name, invoice_id, due_date, total_amount):
    """Send a push notification to a specific user (guardian) about a student's invoice."""
    pn = PushNotification(PROJECT_NAME)
    
    title = f"New Invoice Generated"
    body = f"An invoice of {total_amount} has been generated for {student_name}. Due date is {due_date}"
    
    return pn.send_notification_to_user(
        user_email,
        title=title,
        body=body,
        data={
            "invoice_id": invoice_id,
            "student_name": student_name,
            "due_date": due_date,
            "total_amount": total_amount,
            "path": f"/student/{student_id}/invoices",
            "type": "invoice_notification",
            "institute_code": frappe.db.get_single_value("Baab Settings", "institute_code"),
        }
    )


def send_payment_notification_to_user(user_email, student_id, student_name, paid_amount, payment_date, invoice_id, payment_id):
    """Send a push notification to a guardian about a successful payment."""
    pn = PushNotification(PROJECT_NAME)
    
    title = "Payment Received"
    body = f"We have received a payment of {paid_amount} for {student_name} on {payment_date}."
    
    return pn.send_notification_to_user(
        user_email,
        title=title,
        body=body,
        data={
            "payment_id": payment_id,
            "invoice_id": invoice_id,
            "student_id": student_id,
            "student_name": student_name,
            "paid_amount": paid_amount,
            "payment_date": payment_date,
            "path": f"/student/{student_id}/invoices",  # Deep link to invoices screen
            "type": "payment_received",
            "institute_code": frappe.db.get_single_value("Baab Settings", "institute_code"),
        }
    )



