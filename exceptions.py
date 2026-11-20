"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Custom exception classes for safe input and stage failures.
"""


class SmartCampusError(Exception):
    """Base exception for all Smart Campus errors."""

    def __init__(self, message: str) -> None:
        """Store a user-facing error message."""
        super().__init__(message)
        self.message = message


class ValidationError(SmartCampusError):
    """Raised when request fields fail validation or normalization."""


class PreprocessingError(SmartCampusError):
    """Raised when Input & Preprocessing cannot build a standard request."""


class LogicRejectionError(SmartCampusError):
    """Raised when Logic / KB denies a request or cannot entail a query."""


class CSPNoSolutionError(SmartCampusError):
    """Raised when the CSP solver finds no feasible assignment."""


class SearchError(SmartCampusError):
    """Raised when a route cannot be computed (bad nodes or no path)."""


class ANNError(SmartCampusError):
    """Raised when ANN training or prediction fails."""


class RouterError(SmartCampusError):
    """Raised when the request router cannot execute a pipeline step."""


class KnowledgeBaseError(SmartCampusError):
    """Raised when KB loading, parsing, or updates fail."""
