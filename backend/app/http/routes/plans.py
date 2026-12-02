from fastapi import APIRouter

from app.domain.services.planning_service import generate_plan
from app.http.schemas.plans import MediaPlanBody, PlanRequest, PlanResponse

router = APIRouter(prefix="/api", tags=["plans"])


@router.post("/plans", response_model=PlanResponse)
def create_plan(request: PlanRequest) -> PlanResponse:
    """Generate a media plan to preview. Nothing is created on the ad platforms."""
    plan = generate_plan(request.to_domain())
    return PlanResponse(plan=MediaPlanBody.from_domain(plan), source="rules")
