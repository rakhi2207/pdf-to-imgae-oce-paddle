from fastapi import APIRouter, Request

from handlers.health import HealthHandler
from schemas.generic import SuccessResponse
from schemas.health import HealthResponse, ReadinessResponse

router = APIRouter(tags=['health'])


# Return type is required in function definition to generate correct OpenAPI docs
@router.get('/health')
def health_check() -> SuccessResponse[HealthResponse]:
    return SuccessResponse(data=HealthHandler.check_health())


@router.get('/ready')
def readiness_check(request: Request) -> SuccessResponse[ReadinessResponse]:
    return SuccessResponse(data=HealthHandler.check_readiness(request))
