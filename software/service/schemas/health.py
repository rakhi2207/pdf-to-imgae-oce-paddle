from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    timestamp: str
    service: str
    version: str


class DependencyStatus(BaseModel):
    database: bool
    external_api: bool


class ReadinessResponse(BaseModel):
    status: str
    timestamp: str
    dependencies: DependencyStatus
