"""POST /api/plans (and, later, the plan sent to POST /api/campaigns)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.money import cents_to_decimal, to_cents
from app.domain.plan import MediaPlan, Objective, PlanInput, parse_media_plan, parse_plan_input
from app.http.schemas.money import Money


class PlanRequest(BaseModel):
    """The modal's inputs. Shape checks here; business rules in the domain."""

    model_config = ConfigDict(extra="forbid")

    objective: Objective
    daily_budget: Money = Field(gt=0, description="EUR per day")
    product_categories: list[str] = Field(min_length=1)
    country: str = Field(default="GR", pattern=r"^[A-Za-z]{2}$")
    google_share: int | None = Field(
        default=None, ge=1, le=99, description="Percent for Google; Meta gets the rest"
    )

    def to_domain(self) -> PlanInput:
        return parse_plan_input(
            {
                "objective": self.objective,
                "daily_budget": to_cents(self.daily_budget),
                "product_categories": self.product_categories,
                "country": self.country,
                "google_share": self.google_share,
            }
        )


class BudgetSplitBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google: Money
    meta: Money


class CreativeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    headlines: list[str]
    descriptions: list[str]
    primary_text: str


class MediaPlanBody(BaseModel):
    """The plan as in the brief, with decimal amounts.

    Returned by POST /api/plans and sent back (possibly edited) to POST /api/campaigns.
    """

    model_config = ConfigDict(extra="forbid")

    objective: Objective
    daily_budget: Money
    geo: list[str]
    product_categories: list[str]
    budget_split: BudgetSplitBody
    creative: CreativeBody
    keywords: list[str]

    def to_domain(self) -> MediaPlan:
        """Validate against the domain rules (raises PlanValidationError)."""
        data = self.model_dump()
        data["daily_budget"] = to_cents(self.daily_budget)
        data["budget_split"] = {
            "google": to_cents(self.budget_split.google),
            "meta": to_cents(self.budget_split.meta),
        }
        return parse_media_plan(data)

    @classmethod
    def from_domain(cls, plan: MediaPlan) -> "MediaPlanBody":
        data = plan.model_dump()
        data["daily_budget"] = cents_to_decimal(plan.daily_budget)
        data["budget_split"] = {
            "google": cents_to_decimal(plan.budget_split.google),
            "meta": cents_to_decimal(plan.budget_split.meta),
        }
        return cls.model_validate(data)


class PlanResponse(BaseModel):
    plan: MediaPlanBody
    source: Literal["rules"]
