from enum import IntEnum


class ExitCode(IntEnum):
    OK = 0
    FAILURE = 1
    USAGE = 2
    PARTIAL = 3


class GrlError(Exception):
    code = "error"
    exit_code = ExitCode.FAILURE

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(GrlError):
    code = "not_found"


class InvalidInputError(GrlError):
    code = "invalid_input"
    exit_code = ExitCode.USAGE


class ConflictError(GrlError):
    code = "conflict"


class ModelError(GrlError):
    code = "model_error"
