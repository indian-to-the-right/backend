from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, **headers: str):
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers


async def api_error_response(request: Request, error: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status,
        content={"code": error.code, "message": error.message},
        headers=error.headers,
    )


async def validation_error_response(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "code": "validation_error",
            "message": "入力内容を確認してください。",
            "issues": [
                {
                    "field": ".".join(map(str, issue["loc"])),
                    "message": issue["msg"],
                }
                for issue in error.errors()
            ],
        },
    )
