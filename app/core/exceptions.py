"""Application errors. Services raise these; error_handlers.py turns them into responses.

Never let a raw database error reach the user (rule R7 / B26).
"""


class AppError(Exception):
    status_code = 400
    default_message = "Something went wrong."

    def __init__(self, message: str | None = None):
        self.message = message or self.default_message
        super().__init__(self.message)


class ValidationFailed(AppError):
    status_code = 422
    default_message = "The submitted data is not valid."


class NotAuthenticated(AppError):
    status_code = 401
    default_message = "Please log in."


class Forbidden(AppError):
    status_code = 403
    default_message = "You are not allowed to do this."


class NotFound(AppError):
    status_code = 404
    default_message = "Not found."


class Conflict(AppError):
    status_code = 409
    default_message = "This conflicts with existing data."


class RuleViolation(AppError):
    """A business rule (B1..B26) refuses the operation, e.g. deleting a graded item."""

    status_code = 409
    default_message = "This action is not allowed."
