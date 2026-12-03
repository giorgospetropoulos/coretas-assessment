"""The platform-agnostic media plan and the input it is generated from.

Validated with Pydantic, as the brief suggests. Money is integer cents; the HTTP layer
converts to and from decimal amounts.
"""

from collections.abc import Mapping
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)

Objective = Literal["sales", "leads"]

# The daily budget is entered in EUR (the brief's input), so planned campaigns are in EUR.
PLAN_CURRENCY = "EUR"

HEADLINE_MAX_LENGTH = 30
DESCRIPTION_MAX_LENGTH = 90
KEYWORD_MAX_LENGTH = 80  # Google Ads keyword limit
CATEGORY_MAX_LENGTH = 50
PRIMARY_TEXT_MAX_LENGTH = 500
MIN_HEADLINES, MAX_HEADLINES = 3, 5
DESCRIPTIONS = 2
MAX_KEYWORDS = 20
MAX_CATEGORIES = 10
CAMPAIGN_NAME_MAX_LENGTH = 120

# Countries a plan can target, with their Google Ads geo target constant IDs.
SUPPORTED_COUNTRIES: dict[str, int] = {
    "CY": 2196,
    "DE": 2276,
    "ES": 2724,
    "FR": 2250,
    "GB": 2826,
    "GR": 2300,
    "IT": 2380,
    "NL": 2528,
    "US": 2840,
}

Category = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=CATEGORY_MAX_LENGTH)
]
PrimaryText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=PRIMARY_TEXT_MAX_LENGTH),
]
Headline = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=HEADLINE_MAX_LENGTH)
]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=DESCRIPTION_MAX_LENGTH)
]
Keyword = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=KEYWORD_MAX_LENGTH)
]


class PlanValidationError(ValueError):
    """A plan or plan input breaks a rule. `errors` lists each problem by field."""

    def __init__(self, errors: list[dict[str, str]]):
        super().__init__("; ".join(f"{e['field']}: {e['message']}" for e in errors))
        self.errors = errors

    @classmethod
    def from_pydantic(cls, error: ValidationError) -> "PlanValidationError":
        return cls(
            [
                {
                    "field": ".".join(str(part) for part in e["loc"]) or "plan",
                    # Our own rules raise ValueError; Pydantic prefixes their text.
                    "message": e["msg"].removeprefix("Value error, "),
                }
                for e in error.errors()
            ]
        )


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


def _check_country(code: str) -> str:
    code = code.strip().upper()
    if code not in SUPPORTED_COUNTRIES:
        supported = ", ".join(SUPPORTED_COUNTRIES)
        raise ValueError(f"Unsupported country {code!r}; supported: {supported}")
    return code


def _unique(values: list[str]) -> list[str]:
    """Drop case-insensitive duplicates, keeping the first spelling and the order."""
    seen: set[str] = set()
    result = []
    for value in values:
        if value.lower() not in seen:
            seen.add(value.lower())
            result.append(value)
    return result


class PlanInput(_Model):
    """The three inputs from the modal (plus country and the optional budget split)."""

    objective: Objective
    daily_budget: int = Field(gt=0, description="cents")
    product_categories: list[Category] = Field(min_length=1, max_length=MAX_CATEGORIES)
    country: str = "GR"
    # Percent of the daily budget for Google; Meta gets the rest. None = objective default.
    google_share: int | None = Field(default=None, ge=1, le=99)

    @field_validator("country")
    @classmethod
    def _supported_country(cls, country: str) -> str:
        return _check_country(country)

    @field_validator("product_categories")
    @classmethod
    def _dedupe_categories(cls, categories: list[str]) -> list[str]:
        return _unique(categories)


class Creative(_Model):
    headlines: list[Headline] = Field(min_length=MIN_HEADLINES, max_length=MAX_HEADLINES)
    descriptions: list[Description] = Field(min_length=DESCRIPTIONS, max_length=DESCRIPTIONS)
    primary_text: PrimaryText


class BudgetSplit(_Model):
    """Daily budget per platform, in cents. Both get a campaign, so both must be above 0."""

    google: int = Field(gt=0)
    meta: int = Field(gt=0)


class MediaPlan(_Model):
    objective: Objective
    daily_budget: int = Field(gt=0, description="cents")
    geo: list[str] = Field(min_length=1)
    product_categories: list[Category] = Field(min_length=1, max_length=MAX_CATEGORIES)
    budget_split: BudgetSplit
    creative: Creative
    keywords: list[Keyword] = Field(min_length=1, max_length=MAX_KEYWORDS)

    @field_validator("geo")
    @classmethod
    def _supported_geo(cls, geo: list[str]) -> list[str]:
        return [_check_country(code) for code in geo]

    @model_validator(mode="after")
    def _split_adds_up(self) -> "MediaPlan":
        total = self.budget_split.google + self.budget_split.meta
        if total != self.daily_budget:
            raise ValueError(
                f"budget_split must add up to daily_budget ({total} != {self.daily_budget} cents)"
            )
        return self


def parse_plan_input(data: Mapping[str, Any]) -> PlanInput:
    try:
        return PlanInput.model_validate(data)
    except ValidationError as exc:
        raise PlanValidationError.from_pydantic(exc) from None


def parse_media_plan(data: Mapping[str, Any]) -> MediaPlan:
    try:
        return MediaPlan.model_validate(data)
    except ValidationError as exc:
        raise PlanValidationError.from_pydantic(exc) from None


def campaign_name(plan: MediaPlan) -> str:
    """Readable campaign name, e.g. 'Coretas | Sales | Running Shoes, Sports Bags | GR'."""
    categories = ", ".join(c.title() for c in plan.product_categories)
    name = f"Coretas | {plan.objective.title()} | {categories} | {', '.join(plan.geo)}"
    if len(name) > CAMPAIGN_NAME_MAX_LENGTH:
        name = name[: CAMPAIGN_NAME_MAX_LENGTH - 1].rstrip() + "…"
    return name
