"""Domain-level exceptions for RingCraft invariant and state-machine enforcement."""

from __future__ import annotations


class DomainError(Exception):
    """Base exception for domain invariant violations."""


class InvalidStateTransitionError(DomainError):
    """Raised when an entity attempts an illegal lifecycle transition."""

    def __init__(self, entity: str, current: str, target: str) -> None:
        self.entity = entity
        self.current = current
        self.target = target
        super().__init__(f"Illegal {entity} transition from '{current}' to '{target}'.")


class ImmutableEntityError(DomainError):
    """Raised when attempting to mutate an immutable entity (e.g., WorkflowVersion or approved ExecutionPlan)."""


class CrossProfileMismatchError(DomainError):
    """Raised when entities belonging to different UserProfiles are linked."""


class PlanValidationError(DomainError):
    """Raised when an ExecutionPlan fails structural or dependency validation."""


class DuplicateEntityError(DomainError):
    """Raised on uniqueness or idempotency conflicts."""


class EntityNotFoundError(DomainError):
    """Raised when a required domain entity does not exist."""


class ApprovalConflictError(DomainError):
    """Raised when an HITL approval decision conflicts with existing state or expiry."""
