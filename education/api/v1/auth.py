# edusync/api/v1/auth.py

import frappe
from education.utils.push import PROJECT_NAME


ALLOWED_ROLES = {"Instructor", "Guardian"}

@frappe.whitelist()
def get_logged_user_with_roles():
    user = frappe.session.user
    roles = frappe.get_roles(user);
    if not ALLOWED_ROLES.intersection(roles):
        frappe.throw("You are not authorized to access this resource", frappe.PermissionError)
        
    frappe.local.response.update({
        "user": user,
        "profile": {
            "email": user,
            "full_name": frappe.utils.get_fullname(user),
            "roles": frappe.get_roles(user),
        },
        "institute-config": frappe.get_cached_doc("Baab Settings").as_dict(),
    })


@frappe.whitelist(allow_guest=True, methods=["POST"])
def firebase_login(id_token: str) -> dict:
    """
    1. Verify token via frappe_pwa_push
    2. Find User
    3. Login the user (creates session)
    3. Return user info + session cookies are set automatically
    """
    if not id_token:
        frappe.throw("id_token is required")

    # 1. Verify token
    try:
        verified_data = _verify_token_via_relay(id_token, PROJECT_NAME)
    except Exception as e:
        frappe.throw(f"Token verification failed: {str(e)}")

    email = verified_data.get("email")
    # name = verified_data.get("name") or email.split("@")[0]
    # picture = verified_data.get("picture")

    # 2. Find User
    user = frappe.db.get_value("User", {"email": email}, ["name", "enabled", "full_name"], as_dict=True)

    if not user:
        frappe.throw("User does not exist", frappe.AuthenticationError)
        
    if not user.enabled:
        frappe.throw("User account is disabled", frappe.PermissionError)
    roles = frappe.get_all(
        "Has Role",
        filters={"parent": user.name, "parenttype": "User"},
        pluck="role",
        ignore_permissions=True,
    )
    if not ALLOWED_ROLES.intersection(roles):
        frappe.throw("You are not authorized to access this resource", frappe.PermissionError)

    # 4. Login the user (creates a Frappe session)
    frappe.local.login_manager.login_as(user.name)


def _verify_token_via_relay(id_token: str, project_name: str) -> dict:
    """
    Make an authenticated HTTP request to the relay server to verify the Firebase ID token.
    Uses FrappeClient (same as Frappe core's PushNotification class).
    """
    from frappe.push_notification import PushNotification
    from frappe.frappeclient import FrappeClient
    
    # Reuse the same pattern as PushNotification._send_post_request
    pn = PushNotification(project_name)
    
    if not pn.is_enabled():
        frappe.throw("Push Notification Relay is not enabled")

    api_key, api_secret = pn._get_credential()
    relay_server_endpoint = frappe.conf.get("push_relay_server_url")
    
    # Create authenticated client
    client = FrappeClient(relay_server_endpoint, api_key=api_key, api_secret=api_secret)
    
    # Build params (matching the relay's expected signature)
    params = {
        "id_token": id_token,
        "project_name": project_name,
        "site_name": pn._site_name,
    }
    
    # Call the relay's verify_id_token endpoint
    # This routes to the overridden method in frappe_pwa_push.relay.auth.verify_id_token
    return client.post_api("notification_relay.api.auth.verify_id_token", params)