"""Runtime configuration shared by the bench fixture."""

DEFAULT_CONFIG = {
    "retry_cap_seconds": 60,
    "batch_size": 50,
    "drain_seconds": 45,
}


def load_config():
    """Return a copy of the default configuration."""
    return dict(DEFAULT_CONFIG)
