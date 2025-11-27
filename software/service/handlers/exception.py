from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse

from schemas.generic import ErrorResponse


def exception_handler(_: Request, err: Exception) -> JSONResponse:
    if isinstance(err, HTTPException):
        return JSONResponse(
            status_code=err.status_code,
            content=ErrorResponse(error=err.detail).model_dump(),
        )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(error='Internal Server Error').model_dump(),
    )
