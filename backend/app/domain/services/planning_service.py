"""Generate a media plan from the modal's inputs with rules and templates.

No LLM and no API key: the result is deterministic and always validated, so the user gets
a valid plan or a clear error. When an LLM is added later, it should propose the creative
and its own default budget split; a `google_share` chosen by the user still overrides it.
"""

from decimal import ROUND_HALF_UP, Decimal

from app.domain.plan import (
    DESCRIPTION_MAX_LENGTH,
    DESCRIPTIONS,
    HEADLINE_MAX_LENGTH,
    KEYWORD_MAX_LENGTH,
    MAX_HEADLINES,
    MAX_KEYWORDS,
    MIN_HEADLINES,
    PRIMARY_TEXT_MAX_LENGTH,
    BudgetSplit,
    MediaPlan,
    Objective,
    PlanInput,
    PlanValidationError,
    parse_media_plan,
)

# Percent of the daily budget for Google when the user doesn't choose one.
# Sales: Performance Max captures purchase intent, so Google gets more. Leads: even split.
DEFAULT_GOOGLE_SHARE: dict[Objective, int] = {"sales": 60, "leads": 50}

HEADLINE_TEMPLATES: dict[Objective, list[str]] = {
    "sales": ["Shop {category}", "{category} Deals", "New {category} In Stock"],
    "leads": ["Get {category} Offers", "Join for {category} Deals"],
}
# Used when the category templates give fewer than 3 headlines (e.g. long category names).
GENERIC_HEADLINES: dict[Objective, list[str]] = {
    "sales": ["Shop Online Today", "Discover the Collection", "Find Your Perfect Fit"],
    "leads": ["Sign Up Today", "Get Exclusive Offers", "Join Our Community"],
}
DESCRIPTION_TEMPLATES: dict[Objective, list[str]] = {
    "sales": [
        "Discover {categories} at great prices. Order online today.",
        "Quality {categories} for every need. Browse the full range online.",
    ],
    "leads": [
        "Sign up to get the latest {categories} offers first.",
        "Join today and hear about new {categories} before anyone else.",
    ],
}
GENERIC_DESCRIPTIONS: dict[Objective, list[str]] = {
    "sales": [
        "Discover our full range at great prices. Order online today.",
        "Quality products for every need. Browse the collection online.",
    ],
    "leads": [
        "Sign up to get our latest offers first.",
        "Join today and hear about new arrivals before anyone else.",
    ],
}
PRIMARY_TEXT: dict[Objective, str] = {
    "sales": "Find the best {categories}. Shop the collection online today.",
    "leads": "Interested in {categories}? Sign up to get exclusive offers and updates.",
}
# Used when the text above, with every category in it, would be too long.
GENERIC_PRIMARY_TEXT: dict[Objective, str] = {
    "sales": "Find what you need for every day. Shop the collection online today.",
    "leads": "Want to hear what's new? Sign up for news and updates.",
}
KEYWORD_TEMPLATES = ["{category}", "buy {category}", "{category} online", "best {category}"]


def generate_plan(plan_input: PlanInput) -> MediaPlan:
    """A validated media plan, or PlanValidationError explaining what is wrong."""
    objective = plan_input.objective
    categories = plan_input.product_categories
    split = split_budget(
        plan_input.daily_budget, plan_input.google_share or DEFAULT_GOOGLE_SHARE[objective]
    )
    return parse_media_plan(
        {
            "objective": objective,
            "daily_budget": plan_input.daily_budget,
            "geo": [plan_input.country],
            "product_categories": categories,
            "budget_split": split.model_dump(),
            "creative": {
                "headlines": _headlines(objective, categories),
                "descriptions": _descriptions(objective, categories),
                "primary_text": _primary_text(objective, categories),
            },
            "keywords": _keywords(categories),
        }
    )


def split_budget(daily_budget: int, google_share: int) -> BudgetSplit:
    """Split cents by Google's percent; Meta gets the rest, so the parts always add up."""
    google = int(
        (Decimal(daily_budget) * google_share / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    )
    meta = daily_budget - google
    if google <= 0 or meta <= 0:
        raise PlanValidationError(
            [
                {
                    "field": "daily_budget",
                    "message": (
                        f"A {google_share}/{100 - google_share} split of this budget leaves a "
                        "platform with nothing; increase the budget or change the split"
                    ),
                }
            ]
        )
    return BudgetSplit(google=google, meta=meta)


def _headlines(objective: Objective, categories: list[str]) -> list[str]:
    candidates = [
        template.format(category=category.title())
        for template in HEADLINE_TEMPLATES[objective]
        for category in categories
    ]
    headlines = _fitting(candidates, HEADLINE_MAX_LENGTH)
    if len(headlines) < MIN_HEADLINES:
        headlines = _fitting(headlines + GENERIC_HEADLINES[objective], HEADLINE_MAX_LENGTH)
    return headlines[:MAX_HEADLINES]


def _descriptions(objective: Objective, categories: list[str]) -> list[str]:
    joined = _join(categories)
    descriptions = []
    for template, fallback in zip(
        DESCRIPTION_TEMPLATES[objective], GENERIC_DESCRIPTIONS[objective], strict=True
    ):
        text = template.format(categories=joined)
        descriptions.append(text if len(text) <= DESCRIPTION_MAX_LENGTH else fallback)
    return descriptions[:DESCRIPTIONS]


def _primary_text(objective: Objective, categories: list[str]) -> str:
    text = PRIMARY_TEXT[objective].format(categories=_join(categories))
    return text if len(text) <= PRIMARY_TEXT_MAX_LENGTH else GENERIC_PRIMARY_TEXT[objective]


def _keywords(categories: list[str]) -> list[str]:
    candidates = [
        template.format(category=category.lower())
        for category in categories
        for template in KEYWORD_TEMPLATES
    ]
    return _fitting(candidates, KEYWORD_MAX_LENGTH)[:MAX_KEYWORDS]


def _fitting(texts: list[str], max_length: int) -> list[str]:
    """Texts within the length limit, without case-insensitive duplicates, in order."""
    seen: set[str] = set()
    result = []
    for text in texts:
        if len(text) <= max_length and text.lower() not in seen:
            seen.add(text.lower())
            result.append(text)
    return result


def _join(categories: list[str]) -> str:
    """'a', 'a and b', 'a, b and c' (lowercase, for running text)."""
    words = [c.lower() for c in categories]
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"
