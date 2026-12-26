# edusync/utils/events.py

import frappe
from education.utils.push import (
    subscribe_user_to_class_topic,
    unsubscribe_user_from_class_topic,
    send_class_update_push,
    send_log_notification_to_user,
    send_leave_notification_to_user,
    send_invoice_notification_to_user,
    send_attendance_notification_to_user,
    send_payment_notification_to_user,
)
from education.utils.student import get_student_guardians, get_student_user, get_guardian_user
from frappe.push_notification import urlparse


def _subscribe_student_to_class(student_id, student_group):
    """Subscribe a student and all their guardians to the class topic."""
    # Student
    student_user = get_student_user(student_id)
    if student_user:
        subscribe_user_to_class_topic(student_user, student_group)

    # Guardians (can be multiple)
    for g in get_student_guardians(student_id):
        guardian_user = get_guardian_user(g.guardian)
        if guardian_user:
            subscribe_user_to_class_topic(guardian_user, student_group)


def _unsubscribe_student_from_class(student_id, student_group):
    """Unsubscribe a student and all their guardians from the class topic."""
    student_user = get_student_user(student_id)
    if student_user:
        unsubscribe_user_from_class_topic(student_user, student_group)

    for g in get_student_guardians(student_id):
        guardian_user = get_guardian_user(g.guardian)
        if guardian_user:
            unsubscribe_user_from_class_topic(guardian_user, student_group)

def on_student_group_updated(doc, method):
    """
    Hook on Student Group update.
    Compares students before and after save to subscribe/unsubscribe.
    """
    try:
        before = doc.get_doc_before_save()
        before_students = {s.student for s in before.students} if before else set()
        after_students = {s.student for s in doc.students}

        added = after_students - before_students
        removed = before_students - after_students

        for student_id in added:
            _subscribe_student_to_class(student_id, doc.name)

        for student_id in removed:
            _unsubscribe_student_from_class(student_id, doc.name)

    except Exception as e:
        frappe.log_error(title="Student Group Push Sync Error", message=str(e))


def on_student_remove_from_group(doc, method):
    """Unsubscribe student + all their guardians from class topic."""

    try:
        # 1. Student
        student_user = get_student_user(doc.student)
        if student_user:
            unsubscribe_user_from_class_topic(student_user, doc.parent)

        # 2. Guardians
        for g in get_student_guardians(doc.student):
            guardian_user = get_guardian_user(g.guardian)
            if guardian_user:
                unsubscribe_user_from_class_topic(guardian_user, doc.parent)

    except Exception as e:
        frappe.log_error(title="Push Unsubscribe Error", message=str(e))


def on_newsletter_sent(doc, method):
    """Send push to class topic when newsletter is sent."""
    notify = frappe.db.get_single_value("Baab Settings", "notify_class_updates")
    if not notify:
        return
    try:

        # Optional: Only fire on first save (creation) or specific docstatus
        # Uncomment the next line if you only want to fire ONCE when first created
        if doc.get_doc_before_save():
            return  # Skip on subsequent edits

         # Get the email group field (might be child table OR link)
        email_group_field = getattr(doc, "email_group", None)
        
        if not email_group_field:
            return
        
        # Handle both cases: child table (list) or link (string)
        if isinstance(email_group_field, (list, tuple)):
            # It's a child table - extract names
            email_group_names = [r.email_group for r in email_group_field if r.email_group]
        else:
            # It's a single Link field
            email_group_names = [email_group_field]
       

        
        for email_group in email_group_names:
            
            
            body = frappe.utils.strip_html_tags(doc.message)[:100] if doc.message else "Tap to view"
            send_class_update_push(
                group_name=email_group,
                title=email_group or doc.subject or "New Class Update",
                body=doc.subject or body,
                # link='/home/newsletter',
                data={
                    "doc_name": doc.name,
                    "student_group": email_group,
                    "type": "class_update",
                    "path": '/group/${email_group}',
                    "color": "#077ddf",
                    'site_name': urlparse(frappe.utils.get_url()).hostname

                    # "image_url": "https://files.greensbasket.pk/logo_ugi.png"
                }
            )
    except Exception as e:
        frappe.log_error(title="Push Notification Error", message=str(e))


def on_student_log_created(doc, method):
    """
    Hook: fires when a Student Log is created.
    Sends a push notification to the student's guardian(s).
    """
    notify = frappe.db.get_single_value("Baab Settings", "notify_student_logs")
    if not notify:
        return

    try:
        student_id = getattr(doc, "student", None)
        student_name = getattr(doc, "student_name", None) or "Your child"
        log_type = getattr(doc, "type", "")
        log_message = getattr(doc, "log", "")
        
        if not student_id:
            return
        
        guardians = get_student_guardians(student_id)
        
        if not guardians:
            return
        
        for g in guardians:
            guardian_user = get_guardian_user(g.guardian)
            if guardian_user:
                send_log_notification_to_user(
                    user_email=guardian_user,
                    student_id=student_id,
                    student_name=student_name,
                    log_type=log_type,
                    log_message=log_message,
                    log_id=doc.name
                )
                
    except Exception as e:
        frappe.log_error(
            title="Student Log Push Error",
            message=f"Failed to send student log notification: {e}"
        )
        return "success"
    
    return "success"

def on_leave_application_submit(doc, method):
    """
    Hook: fires when a Student Leave Application is submitted (docstatus=1).
    Sends a push notification to the student's guardian(s).
    """
    notify = frappe.db.get_single_value("Baab Settings", "notify_leave_applications")
    if not notify:
            return
    try:
        # Get student info from the leave application
        # Note: Student Leave Application usually has a 'student' Link field
        student_id = getattr(doc, "student", None)
        student_name = getattr(doc, "student_name", None) or "Your child"
        from_date = getattr(doc, "from_date", "")
        to_date = getattr(doc, "to_date", "")
        reason = getattr(doc, "reason", "")
        
        if not student_id:
            frappe.logger().warning("[Push] Leave Application has no student field")
            return
        
        # Get all guardians of this student
        guardians = get_student_guardians(student_id)
        
        if not guardians:
            # frappe.logger().info(f"[Push] No guardians found for student {student_id}")
            return
        
        # Send notification to each guardian
        for g in guardians:
            guardian_user = get_guardian_user(g.guardian)
            if guardian_user:
                send_leave_notification_to_user(
                    user_email=guardian_user,
                    student_id=student_id,
                    student_name=student_name,
                    from_date=from_date,
                    to_date=to_date,
                    reason=reason,
                    leave_id=doc.name
                )
                
    except Exception as e:
        frappe.log_error(
            title="Leave Application Push Error",
            message=f"Failed to send leave notification: {e}"
        )
        # Return success even if push fails, so it doesn't block the submission
        return "success"
    
    return "success"

def on_student_attendance_submit(doc, method):
    """
    Hook: fires when a Student Attendance is submitted (docstatus=1).
    Sends a push notification to the student's guardian(s) about attendance.
    """

    notify_absence = frappe.db.get_single_value(
            "Baab Settings", "notify_absence_marks"
        )
    if not notify_absence:
        return
    try:
        student_id = getattr(doc, "student", None)
        student_name = getattr(doc, "student_name", None) or "Your child"
        attendance_date = getattr(doc, "date", "")
        status = getattr(doc, "status", "")
        
        if not student_id:
            frappe.logger().warning("[Push] Student Attendance has no student field")
            return
        
        guardians = get_student_guardians(student_id)
        
        if not guardians:
            # frappe.logger().info(f"[Push] No guardians found for student {student_id}")
            return
        
        for g in guardians:
            guardian_user = get_guardian_user(g.guardian)
            if guardian_user:
                send_attendance_notification_to_user(
                    user_email=guardian_user,
                    student_id=student_id,
                    student_name=student_name,
                    attendance_date=attendance_date,
                    status=status,
                    attendance_id=doc.name
                )

                
    except Exception as e:
        frappe.log_error(
            title="Student Attendance Push Error",
            message=f"Failed to send attendance notification: {e}"
        )
        return "success"
    
    return "success"


def on_sales_invoice_submit(doc, method):
    """
    Hook: fires when a Sales Invoice is submitted (docstatus=1).
    Sends a push notification to the student's guardian(s) about the invoice.
    """

    notify_invoices = frappe.db.get_single_value(
                "Baab Settings", "notify_invoices"
            )
    if not notify_invoices:
        return
    try:
        # Get student info from the sales invoice
        student_id = getattr(doc, "student", None)
        
        due_date = getattr(doc, "due_date", "")
        total_amount = getattr(doc, "grand_total", 0.0)

        currency = getattr(doc, "currency", "PKR")
        
        # Format the amount with currency symbol
        formatted_amount = format_currency(total_amount, currency)
        
        if not student_id:
            frappe.logger().warning("[Push] Sales Invoice has no student field")
            return
        
        guardians = get_student_guardians(student_id)
                
        if not guardians:
            # frappe.logger().info(f"[Push] No guardians found for student {student_id}")
            return

        student_name = frappe.db.get_value("Student", student_id, "student_name") or "Your child"

        for g in guardians:
            guardian_user = get_guardian_user(g.guardian)
            if guardian_user:
                send_invoice_notification_to_user(
                    user_email=guardian_user,
                    student_id=student_id,
                    student_name=student_name,
                    due_date=due_date,
                    total_amount=formatted_amount,
                    invoice_id=doc.name
                )
            #     frappe.logger().info(
            #         f"[Push] Invoice notification sent to {guardian_user} for {student_id}"
            #     )
            # else:
            #     frappe.logger().info(
            #         f"[Push] Guardian {g.guardian} has no linked user account"
            #     )
    except Exception as e:
            frappe.log_error(
                title="Student Sales Invoice Push Error",
                message=f"Failed to send invoice notification: {e}"
            )
            return "success"
        
    return "success"

def on_payment_entry_submit(doc, method):
    """
    Hook: fires when a Payment Entry is submitted (docstatus=1).
    Sends a push notification to the student's guardian(s) about the payment received.
    """

    notify = frappe.db.get_single_value(
                    "Baab Settings", "notify_payment_entries"
                )
    if not notify:
        return
    try:
        # Not all Payment Entries are for student fees (e.g., supplier payments)
        # We only want to process payments received from Customers (Students/Guardians)
        if doc.payment_type != "Receive":
            return
            
        # If the payment doesn't have references, it's not linked to an invoice
        if not doc.references:
            return
            
        paid_amount = getattr(doc, "paid_amount", 0.0)
        currency = getattr(doc, "currency", "PKR")
        formatted_amount = format_currency(paid_amount, currency)
        payment_date = getattr(doc, "posting_date", "")
        
        # We need to notify guardians for every unique student linked to this payment
        notified_students = set()
        
        # Loop through the references to find linked Sales Invoices
        for ref in doc.references:
            if ref.reference_doctype == "Sales Invoice" and ref.reference_name:
                
                # Get the student linked to this specific Sales Invoice
                student_id = frappe.db.get_value("Sales Invoice", ref.reference_name, "student")
                
                if student_id and student_id not in notified_students:
                    notified_students.add(student_id)
                    
                    student_name = frappe.db.get_value("Student", student_id, "student_name") or "Your child"
                    guardians = get_student_guardians(student_id)
                    
                    for g in guardians:
                        guardian_user = get_guardian_user(g.guardian)
                        if guardian_user:
                            send_payment_notification_to_user(
                                user_email=guardian_user,
                                student_id=student_id,
                                student_name=student_name,
                                paid_amount=formatted_amount,
                                payment_date=payment_date,
                                invoice_id=ref.reference_name,
                                payment_id=doc.name
                            )
                            # frappe.logger().info(
                            #     f"[Push] Payment notification sent to {guardian_user} for {student_name}"
                            # )
                            
    except Exception as e:
        frappe.log_error(
            title="Payment Entry Push Error",
            message=f"Failed to send payment notification: {e}"
        )


def format_currency(amount, currency):
    """Format amount with currency symbol."""
    try:
        # Use Frappe's money formatter if available
        return frappe.utils.fmt_money(amount, currency)
    except Exception:
        # Fallback: simple formatting
        currency_symbols = {
            "USD": "$", "EUR": "€", "GBP": "£", 
            "PKR": "Rs. ", "INR": "₹", "AED": "AED "
        }
        symbol = currency_symbols.get(currency, f"{currency} ")
        return f"{symbol}{amount:,.0f}"