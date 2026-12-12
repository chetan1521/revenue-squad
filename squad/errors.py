"""Exception types. Every one of these ends a run in a refusal (fail closed)."""


class SquadError(Exception):
    """Base class. `category` is a short machine-readable reason used in refusal packages."""

    category = "internal_error"


class GuardrailViolation(SquadError):
    category = "guardrail_violation"


class BudgetExceeded(SquadError):
    category = "budget_exceeded"


class SpendCapExceeded(BudgetExceeded):
    category = "spend_cap_exceeded"


class InvalidModelOutput(SquadError):
    category = "invalid_model_output"


class IntegrityError(SquadError):
    category = "integrity_error"


class SourceUnavailable(SquadError):
    category = "source_unavailable"


class ModelCallFailed(SquadError):
    category = "model_call_failed"
