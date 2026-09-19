#pragma once
#include <string>
namespace encos_driver { namespace calibration {
enum class CalibrationMotorCanFault {
  NONE,
  MOTOR_DISCONNECTED,
  MOTOR_STUCK,
  MOTOR_ENCODER_INVALID,
  MOTOR_TIMEOUT,
  MOTOR_READ_FAILURE,
  CAN_BUS_OFF,
  CAN_DROP_TX,
  CAN_DROP_RX,
  CAN_RESPONSE_DELAY_TIMEOUT,
  CAN_WRONG_ROUTE
};
struct CalibrationMotorCanFaultDecision {
  bool allowed{true};
  std::string code{"NONE"};
  std::string message{"no injected motor/CAN fault"};
};
class CalibrationMotorCanFaultInjection {
public:
  void inject(CalibrationMotorCanFault fault, const std::string & joint_name, const std::string & bus_name) {
    fault_ = fault; joint_name_ = joint_name; bus_name_ = bus_name;
  }
  void clear() noexcept { fault_ = CalibrationMotorCanFault::NONE; joint_name_.clear(); bus_name_.clear(); }
  [[nodiscard]] CalibrationMotorCanFault active_fault() const noexcept { return fault_; }
  [[nodiscard]] static std::string fault_name(CalibrationMotorCanFault fault) {
    switch (fault) {
      case CalibrationMotorCanFault::NONE: return "NONE";
      case CalibrationMotorCanFault::MOTOR_DISCONNECTED: return "MOTOR_DISCONNECTED";
      case CalibrationMotorCanFault::MOTOR_STUCK: return "MOTOR_STUCK";
      case CalibrationMotorCanFault::MOTOR_ENCODER_INVALID: return "MOTOR_ENCODER_INVALID";
      case CalibrationMotorCanFault::MOTOR_TIMEOUT: return "MOTOR_TIMEOUT";
      case CalibrationMotorCanFault::MOTOR_READ_FAILURE: return "MOTOR_READ_FAILURE";
      case CalibrationMotorCanFault::CAN_BUS_OFF: return "CAN_BUS_OFF";
      case CalibrationMotorCanFault::CAN_DROP_TX: return "CAN_DROP_TX";
      case CalibrationMotorCanFault::CAN_DROP_RX: return "CAN_DROP_RX";
      case CalibrationMotorCanFault::CAN_RESPONSE_DELAY_TIMEOUT: return "CAN_RESPONSE_DELAY_TIMEOUT";
      case CalibrationMotorCanFault::CAN_WRONG_ROUTE: return "CAN_WRONG_ROUTE";
    }
    return "UNKNOWN";
  }
  [[nodiscard]] CalibrationMotorCanFaultDecision evaluate(
    const std::string & joint_name, const std::string & bus_name, const std::string & operation) const {
    if (fault_ == CalibrationMotorCanFault::NONE) return {};
    if (is_motor_fault(fault_)) {
      if (!joint_name_.empty() && joint_name != joint_name_) return {};
    } else {
      if (!bus_name_.empty() && bus_name != bus_name_) return {};
    }
    CalibrationMotorCanFaultDecision d;
    d.allowed = false;
    d.code = fault_name(fault_);
    d.message = "FAULT_INJECTED_" + d.code + ": operation=" + operation + ", joint=" + joint_name + ", bus=" + bus_name;
    return d;
  }
private:
  [[nodiscard]] static bool is_motor_fault(CalibrationMotorCanFault fault) noexcept {
    switch (fault) {
      case CalibrationMotorCanFault::MOTOR_DISCONNECTED:
      case CalibrationMotorCanFault::MOTOR_STUCK:
      case CalibrationMotorCanFault::MOTOR_ENCODER_INVALID:
      case CalibrationMotorCanFault::MOTOR_TIMEOUT:
      case CalibrationMotorCanFault::MOTOR_READ_FAILURE: return true;
      default: return false;
    }
  }
  CalibrationMotorCanFault fault_{CalibrationMotorCanFault::NONE};
  std::string joint_name_;
  std::string bus_name_;
};
}}  // namespace encos_driver::calibration
