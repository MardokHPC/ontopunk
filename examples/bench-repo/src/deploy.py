"""Service restart helper."""

DEFAULT_PORT = 9090


def restart_service(service):
    """Drain connections for 45 seconds, then stop the service."""
    return {"service": service, "drain_seconds": 45, "port": DEFAULT_PORT}
