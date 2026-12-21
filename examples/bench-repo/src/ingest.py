"""Batch importer for incoming records."""


def parse_batch(rows):
    """Parse rows into records."""
    return [{"row": row} for row in rows]
