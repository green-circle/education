# Copyright (c) 2026
# For license information, please see LICENSE

import frappe
from frappe.model.document import Document

# Field cache for the single doctype values
_cache = None


def get_settings(refresh: bool = False) -> dict:
    """Return all Baab Settings values as a dict (cached per request)."""
    global _cache
    if refresh or _cache is None:
        _cache = frappe.get_cached_doc("Baab Settings").as_dict()
    return _cache


def is_enabled() -> bool:
    return bool(frappe.get_cached_doc("Baab Settings").enabled)


def get(key: str, default=None):
    """Read a single setting from Baab Settings."""
    try:
        return frappe.get_cached_doc("Baab Settings").get(key) or default
    except Exception:
        return default


class BaabSettings(Document):
    """Baab Settings single doctype controller.

    Kept minimal on purpose: settings are read everywhere via
    ``frappe.get_cached_doc("Baab Settings")``; this class only
    guards data consistency.
    """

    def validate(self):
        # self.validate_relay_server_url()
        self.validate_colors()
        self.validate_thresholds()

    # def validate_relay_server_url(self):
    #     if self.relay_server_url and not self.relay_server_url.startswith(
    #         ("http://", "https://")
    #     ):
    #         frappe.throw("Push Relay Server URL must start with http:// or https://")

    def validate_colors(self):
        if self.baab_primary_color and not self.baab_primary_color.startswith("#"):
            frappe.throw("Primary Color must be a hex value like #1E7A3C")

    def validate_thresholds(self):
        if self.baab_attendance_threshold and self.baab_attendance_threshold < 0:
            frappe.throw("Attendance Threshold cannot be negative")
        if self.baab_absence_alert_threshold and self.baab_absence_alert_threshold < 0:
            frappe.throw("Consecutive Absences Before Alert cannot be negative")
        if self.baab_leave_window_days and self.baab_leave_window_days < 0:
            frappe.throw("Leave Application Window (days) cannot be negative")