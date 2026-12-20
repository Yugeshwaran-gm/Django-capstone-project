#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import socket
import sys


def _pick_free_port(start: int = 8000, end: int = 8010) -> int:
    for port in range(start, end + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start


def main() -> None:
    """Run administrative tasks."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")
    if len(sys.argv) >= 2 and sys.argv[1] == "runserver":
        has_addrport = any(not arg.startswith("-") for arg in sys.argv[2:])
        if not has_addrport:
            sys.argv.append(f"127.0.0.1:{_pick_free_port()}")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()

