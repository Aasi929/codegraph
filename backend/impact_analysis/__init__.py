"""Change-impact analysis facade."""

try:
    from app.services.analyzer import get_impact
except ModuleNotFoundError:
    from backend.app.services.analyzer import get_impact

__all__ = ["get_impact"]
