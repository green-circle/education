// Copyright (c) 2026
// For license information, please see LICENSE

frappe.ui.form.on("Baab Settings", {
  refresh(frm) {
    // Keep the two-tab layout tidy: nothing actionable per row here yet.
    frm.page.wrapper.find(".tabs-content").addClass("baab-settings-tabs");
  },

  enabled(frm) {
    const msg = frm.doc.enabled
      ? __("Baab integration is enabled.")
      : __("Baab integration is disabled — mobile app API calls will be rejected.");
    frappe.msgprint(msg);
  },
});
