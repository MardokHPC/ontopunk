"""Minimal refund module used by the ontopunk mini example."""


class RefundLedger:
    """Posts each refund id once."""

    def apply(self, refund_id):
        """Return the posted entry for a refund id (idempotent by refund id)."""
        return {"refund_id": refund_id, "status": "posted"}


def retry_delay(attempt):
    """Return seconds to wait before retrying an attempt."""
    return min(60, 2 ** attempt)
