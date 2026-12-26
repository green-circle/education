# edusyn/api/v1/push_notification.py

import frappe
from education.utils.push import (
	add_token,
	remove_token,
    # get_topic_name_for_group,
    # PROJECT_NAME,
    # subscribe_user_to_class_topic,
    # unsubscribe_user_from_class_topic,
    # send_class_update_push,
)

@frappe.whitelist(methods=["GET"])
def subscribe(fcm_token: str) -> dict:
	return add_token(fcm_token=fcm_token)


@frappe.whitelist(methods=["GET"])
def unsubscribe(fcm_token: str) -> dict:
	return remove_token(fcm_token=fcm_token)