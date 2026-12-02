"""POST /api/campaigns: the result of creating the plan's campaigns on each platform."""

from typing import Any

from pydantic import BaseModel

from app.domain.services.creation_service import CreationResult, CreationStatus, PlatformResult


class PlatformResultOut(BaseModel):
    status: CreationStatus
    campaign_id: str
    campaign_name: str
    request_body: dict[str, Any] | None  # what was (or would have been) sent to the platform
    error: str | None

    @classmethod
    def from_result(cls, result: PlatformResult) -> "PlatformResultOut":
        return cls(
            status=result.status,
            campaign_id=result.campaign_id,
            campaign_name=result.campaign_name,
            request_body=result.request_body,
            error=result.error,
        )


class CreationResponse(BaseModel):
    google: PlatformResultOut
    meta: PlatformResultOut

    @classmethod
    def from_result(cls, result: CreationResult) -> "CreationResponse":
        return cls(
            google=PlatformResultOut.from_result(result.google),
            meta=PlatformResultOut.from_result(result.meta),
        )
