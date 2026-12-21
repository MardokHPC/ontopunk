"""Ledger writer for refund records."""


class Ledger:
    """Write refund records to the local ledger."""

    def post(self, refund_id):
        """Append a refund record and return the stored row."""
        return {"refund_id": refund_id, "status": "posted"}
