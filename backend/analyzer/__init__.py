"""Repository analysis facade."""

try:
    from app.services.analyzer import analyze_repository
except ModuleNotFoundError:
    from backend.app.services.analyzer import analyze_repository

__all__ = ["analyze_repository"]
