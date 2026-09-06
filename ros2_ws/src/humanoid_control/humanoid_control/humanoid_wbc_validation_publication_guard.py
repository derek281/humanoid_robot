"""Validation-only JointTrajectory publication guard.

Layer 05-05.12.

This module does not publish ROS messages and has no controller
activation authority.

Actual MuJoCo validation publication is permitted only when:

- runtime is explicitly simulation-only;
- explicit validation publication is enabled;
- production streaming remains disabled;
- the position controller is ready;
- the existing WBC transport supervisor has granted authority;
- the constructed trajectory is valid.

The existing WBC transport supervisor remains authoritative for
Layer-04 safety, E-stop, synchronized-state health, WBC acceptance,
fault state, source arbitration, measured-state reinitialization,
and pose/WBC exclusion.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ValidationPublicationDecision:
    allowed: bool
    status: str
    reason: str


class HumanoidWbcValidationPublicationGuard:
    """Fail-closed validation-only actuator-publication guard."""

    def evaluate(
        self,
        *,
        simulation_only: bool,
        validation_publication_enabled: bool,
        production_streaming_enabled: bool,
        controller_ready: bool,
        transport_allowed: bool,
        trajectory_valid: bool,
    ) -> ValidationPublicationDecision:

        if not bool(simulation_only):

            return ValidationPublicationDecision(
                allowed=False,
                status="NOT_SIMULATION_ONLY",
                reason=(
                    "validation actuator publication is permitted "
                    "only in the simulation-only runtime"
                ),
            )


        if bool(production_streaming_enabled):

            return ValidationPublicationDecision(
                allowed=False,
                status="PRODUCTION_STREAMING_CONFLICT",
                reason=(
                    "validation publication and production streaming "
                    "must never be enabled simultaneously"
                ),
            )


        if not bool(validation_publication_enabled):

            return ValidationPublicationDecision(
                allowed=False,
                status="VALIDATION_PUBLICATION_DISABLED",
                reason=(
                    "explicit validation publication enable is false"
                ),
            )


        if not bool(controller_ready):

            return ValidationPublicationDecision(
                allowed=False,
                status="CONTROLLER_NOT_READY",
                reason=(
                    "position trajectory controller is not ready"
                ),
            )


        if not bool(transport_allowed):

            return ValidationPublicationDecision(
                allowed=False,
                status="WBC_TRANSPORT_NOT_AUTHORIZED",
                reason=(
                    "existing WBC transport supervisor has not "
                    "granted command authority"
                ),
            )


        if not bool(trajectory_valid):

            return ValidationPublicationDecision(
                allowed=False,
                status="TRAJECTORY_INVALID",
                reason=(
                    "JointTrajectory failed structural validation"
                ),
            )


        return ValidationPublicationDecision(
            allowed=True,
            status="VALIDATION_PUBLICATION_ALLOWED",
            reason=(
                "all simulation-only validation publication "
                "preconditions are satisfied"
            ),
        )
