"""Response helpers shared by every mobile API endpoint."""

from frappe.utils import cint

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def normalize_pagination(page: int | None = None, page_size: int | None = None) -> tuple[int, int]:
	"""Clamp client supplied pagination values and return ``(page, page_size)``.

	``page`` is 1-based and always at least 1, ``page_size`` is capped at
	:data:`MAX_PAGE_SIZE` so a client cannot ask for the whole table in one call.
	"""
	normalized_page = max(1, cint(page) or 1)
	normalized_size = min(max(1, cint(page_size) or DEFAULT_PAGE_SIZE), MAX_PAGE_SIZE)
	return normalized_page, normalized_size


def get_offset_limit(page: int | None = None, page_size: int | None = None) -> tuple[int, int]:
	"""Return ``(offset, limit)`` for ``frappe.get_all`` / ``frappe.get_list``."""
	normalized_page, normalized_size = normalize_pagination(page, page_size)
	return (normalized_page - 1) * normalized_size, normalized_size


def paginated(items: list, total: int, page: int | None = None, page_size: int | None = None) -> dict:
	"""Build the list envelope returned by every paginated endpoint."""
	normalized_page, normalized_size = normalize_pagination(page, page_size)
	return {
		"items": items,
		"total": total,
		"page": normalized_page,
		"page_size": normalized_size,
		"has_next_page": (normalized_page * normalized_size) < total,
	}
