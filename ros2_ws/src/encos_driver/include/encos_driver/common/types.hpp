#ifndef ENCOS_DRIVER__COMMON__TYPES_HPP_
#define ENCOS_DRIVER__COMMON__TYPES_HPP_

#include <cstdint>

namespace encos_driver
{

enum class ControlMode : std::uint8_t
{
    kNone = 0,
    kHybrid,
    kServoPosition,
    kVelocity,
    kCurrent,
    kTorque,
    kVariableDampingBrake,
    kEnergyConsumptionBrake,
    kRegenerativeBrake
};

enum class ActuatorState : std::uint8_t
{
    kUnconfigured = 0,
    kDisconnected,
    kBooting,
    kConnecting,
    kDisabled,
    kReady,
    kEnabling,
    kEnabled,
    kStopping,
    kBraking,
    kFault,
    kRecovering,
    kShuttingDown
};

}  // namespace encos_driver

#endif  // ENCOS_DRIVER__COMMON__TYPES_HPP_
