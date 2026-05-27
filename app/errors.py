from fastapi import HTTPException


class AppError(Exception):
    def __init__(self, code, message, status_code=400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def http_error(error):
    return HTTPException(
        status_code=error.status_code,
        detail={"code": error.code, "message": error.message},
    )
