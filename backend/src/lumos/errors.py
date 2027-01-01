"""Domain errors. The API layer maps each one to an HTTP status."""


class LumosError(Exception):
    status_code = 500


class NotFoundError(LumosError):
    status_code = 404


class ConflictError(LumosError):
    status_code = 409


class InvalidInputError(LumosError):
    status_code = 422


class LampError(LumosError):
    """A lamp did not answer, or refused a command."""

    status_code = 502
