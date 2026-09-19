from __future__ import annotations

from fastapi import APIRouter

try:
    from .calibration_api_contract import (
        CALIBRATION_API_VERSION,
        CalibrationContractResponse,
        CalibrationRecordValidationRequest,
        CalibrationRecordValidationResponse,
    )
except ImportError:
    from calibration_api_contract import (
        CALIBRATION_API_VERSION,
        CalibrationContractResponse,
        CalibrationRecordValidationRequest,
        CalibrationRecordValidationResponse,
    )


router = APIRouter(
    prefix="/api/calibration/v2",
    tags=["calibration-v2"],
)


@router.get(
    "/contract",
    response_model=CalibrationContractResponse,
)
def get_calibration_contract() -> CalibrationContractResponse:
    """
    Return the frozen Layer 09-08 Dashboard/backend calibration contract.

    This endpoint is intentionally read-only and has no ROS, CAN,
    ros2_control, JTC, or ENCOS side effects.
    """
    return CalibrationContractResponse()


@router.post(
    "/validate-record",
    response_model=CalibrationRecordValidationResponse,
)
def validate_calibration_record(
    request: CalibrationRecordValidationRequest,
) -> CalibrationRecordValidationResponse:
    """
    Validate one calibration record against the frozen schema.

    Pydantic validation has already enforced the joint name, workflow
    prerequisites, range relationships, and explicit-verification rule.
    Nothing is persisted and no physical command is generated.
    """
    return CalibrationRecordValidationResponse(
        valid=True,
        joint_name=request.record.joint_name,
        api_version=CALIBRATION_API_VERSION,
    )
