"""Python source parsing utilities."""

try:
    from app.services.analyzer import _call_name
except ModuleNotFoundError:
    from backend.app.services.analyzer import _call_name

__all__ = ["_call_name"]
