"""Errores de dominio. Los servicios los lanzan y la API los traduce a HTTP."""


class AppError(Exception):
    status = 500

    def __init__(self, code: str, message: str, details: object | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details


class NotFoundError(AppError):
    status = 404


class BusinessRuleError(AppError):
    status = 422


class ServiceUnavailableError(AppError):
    status = 503
