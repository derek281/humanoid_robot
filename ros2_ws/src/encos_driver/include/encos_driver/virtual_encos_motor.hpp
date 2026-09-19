#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <string>
#include <utility>

namespace encos_driver
{
namespace virtual_backend
{

enum class VirtualMotorFault
{
  NONE,
  DISCONNECTED,
  STUCK,
  ENCODER_INVALID
};


inline const char * to_string(
  VirtualMotorFault fault) noexcept
{
  switch (fault) {

    case VirtualMotorFault::NONE:
      return "NONE";

    case VirtualMotorFault::DISCONNECTED:
      return "DISCONNECTED";

    case VirtualMotorFault::STUCK:
      return "STUCK";

    case VirtualMotorFault::ENCODER_INVALID:
      return "ENCODER_INVALID";
  }

  return "UNKNOWN";
}


struct VirtualMotorSnapshot
{
  std::string joint_name;
  std::string bus_name;
  std::uint16_t motor_id{0};

  bool connected{false};
  bool enabled{false};

  VirtualMotorFault fault{
    VirtualMotorFault::NONE};

  double position_rad{0.0};
  double measured_position_rad{0.0};
  double velocity_rad_s{0.0};
  double target_position_rad{0.0};

  double response_delay_sec{0.0};
  double pending_delay_sec{0.0};

  std::uint64_t accepted_command_count{0};
  std::uint64_t rejected_command_count{0};
};


class VirtualEncosMotor
{
public:

  VirtualEncosMotor(
    std::string joint_name,
    std::string bus_name,
    std::uint16_t motor_id,
    double initial_position_rad = 0.0,
    double max_velocity_rad_s = 1.0,
    double response_delay_sec = 0.0)
  : joint_name_(
      std::move(joint_name)),
    bus_name_(
      std::move(bus_name)),
    motor_id_(
      motor_id),
    position_rad_(
      initial_position_rad),
    target_position_rad_(
      initial_position_rad),
    pending_target_rad_(
      initial_position_rad),
    max_velocity_rad_s_(
      max_velocity_rad_s),
    response_delay_sec_(
      response_delay_sec)
  {
  }


  [[nodiscard]]
  const std::string & joint_name() const noexcept
  {
    return joint_name_;
  }


  [[nodiscard]]
  const std::string & bus_name() const noexcept
  {
    return bus_name_;
  }


  [[nodiscard]]
  std::uint16_t motor_id() const noexcept
  {
    return motor_id_;
  }


  [[nodiscard]]
  bool connected() const noexcept
  {
    return
      connected_ &&
      fault_ !=
        VirtualMotorFault::DISCONNECTED;
  }


  [[nodiscard]]
  bool enabled() const noexcept
  {
    return enabled_;
  }


  [[nodiscard]]
  VirtualMotorFault fault() const noexcept
  {
    return fault_;
  }


  [[nodiscard]]
  double true_position_rad() const noexcept
  {
    return position_rad_;
  }


  [[nodiscard]]
  double measured_position_rad() const noexcept
  {
    if (
      fault_ ==
      VirtualMotorFault::ENCODER_INVALID)
    {
      return
        std::numeric_limits<double>::
          quiet_NaN();
    }

    return position_rad_;
  }


  [[nodiscard]]
  double velocity_rad_s() const noexcept
  {
    return velocity_rad_s_;
  }


  [[nodiscard]]
  double target_position_rad() const noexcept
  {
    return target_position_rad_;
  }


  [[nodiscard]]
  double max_velocity_rad_s() const noexcept
  {
    return max_velocity_rad_s_;
  }


  [[nodiscard]]
  double response_delay_sec() const noexcept
  {
    return response_delay_sec_;
  }


  [[nodiscard]]
  std::uint64_t accepted_command_count() const noexcept
  {
    return accepted_command_count_;
  }


  [[nodiscard]]
  std::uint64_t rejected_command_count() const noexcept
  {
    return rejected_command_count_;
  }


  void set_connected(
    bool connected) noexcept
  {
    connected_ =
      connected;

    if (!connected_) {
      velocity_rad_s_ =
        0.0;
    }
  }


  void set_enabled(
    bool enabled) noexcept
  {
    enabled_ =
      enabled;

    if (!enabled_) {
      velocity_rad_s_ =
        0.0;
    }
  }


  void set_fault(
    VirtualMotorFault fault) noexcept
  {
    fault_ =
      fault;

    if (
      fault_ ==
        VirtualMotorFault::DISCONNECTED ||
      fault_ ==
        VirtualMotorFault::STUCK)
    {
      velocity_rad_s_ =
        0.0;
    }
  }


  void clear_fault() noexcept
  {
    fault_ =
      VirtualMotorFault::NONE;
  }


  bool set_max_velocity_rad_s(
    double value) noexcept
  {
    if (
      !std::isfinite(value) ||
      value <= 0.0)
    {
      return false;
    }

    max_velocity_rad_s_ =
      value;

    return true;
  }


  bool set_response_delay_sec(
    double value) noexcept
  {
    if (
      !std::isfinite(value) ||
      value < 0.0)
    {
      return false;
    }

    response_delay_sec_ =
      value;

    return true;
  }


  bool command_position(
    double position_rad) noexcept
  {
    if (
      !std::isfinite(position_rad) ||
      !connected() ||
      !enabled_)
    {
      ++rejected_command_count_;

      return false;
    }

    pending_target_rad_ =
      position_rad;

    pending_delay_sec_ =
      response_delay_sec_;

    command_pending_ =
      true;

    ++accepted_command_count_;

    if (
      pending_delay_sec_ <= 0.0)
    {
      target_position_rad_ =
        pending_target_rad_;

      command_pending_ =
        false;
    }

    return true;
  }


  void update(
    double dt_sec) noexcept
  {
    if (
      !std::isfinite(dt_sec) ||
      dt_sec <= 0.0)
    {
      velocity_rad_s_ =
        0.0;

      return;
    }

    if (
      !connected() ||
      !enabled_)
    {
      velocity_rad_s_ =
        0.0;

      return;
    }

    if (command_pending_) {

      pending_delay_sec_ -=
        dt_sec;

      if (
        pending_delay_sec_ <= 0.0)
      {
        pending_delay_sec_ =
          0.0;

        target_position_rad_ =
          pending_target_rad_;

        command_pending_ =
          false;
      }
    }

    if (
      fault_ ==
      VirtualMotorFault::STUCK)
    {
      velocity_rad_s_ =
        0.0;

      return;
    }

    const double error =
      target_position_rad_ -
      position_rad_;

    if (
      std::abs(error) <=
      1.0e-12)
    {
      position_rad_ =
        target_position_rad_;

      velocity_rad_s_ =
        0.0;

      return;
    }

    const double max_step =
      max_velocity_rad_s_ *
      dt_sec;

    const double step =
      std::clamp(
        error,
        -max_step,
        max_step);

    position_rad_ +=
      step;

    velocity_rad_s_ =
      step /
      dt_sec;

    if (
      std::abs(
        target_position_rad_ -
        position_rad_) <=
      1.0e-12)
    {
      position_rad_ =
        target_position_rad_;

      velocity_rad_s_ =
        0.0;
    }
  }


  void force_position(
    double position_rad) noexcept
  {
    if (
      !std::isfinite(
        position_rad))
    {
      return;
    }

    position_rad_ =
      position_rad;

    target_position_rad_ =
      position_rad;

    pending_target_rad_ =
      position_rad;

    pending_delay_sec_ =
      0.0;

    command_pending_ =
      false;

    velocity_rad_s_ =
      0.0;
  }


  void reset_runtime() noexcept
  {
    connected_ =
      true;

    enabled_ =
      true;

    fault_ =
      VirtualMotorFault::NONE;

    position_rad_ =
      0.0;

    velocity_rad_s_ =
      0.0;

    target_position_rad_ =
      0.0;

    pending_target_rad_ =
      0.0;

    pending_delay_sec_ =
      0.0;

    command_pending_ =
      false;

    accepted_command_count_ =
      0;

    rejected_command_count_ =
      0;
  }


  [[nodiscard]]
  VirtualMotorSnapshot snapshot() const
  {
    VirtualMotorSnapshot output;

    output.joint_name =
      joint_name_;

    output.bus_name =
      bus_name_;

    output.motor_id =
      motor_id_;

    output.connected =
      connected();

    output.enabled =
      enabled_;

    output.fault =
      fault_;

    output.position_rad =
      position_rad_;

    output.measured_position_rad =
      measured_position_rad();

    output.velocity_rad_s =
      velocity_rad_s_;

    output.target_position_rad =
      target_position_rad_;

    output.response_delay_sec =
      response_delay_sec_;

    output.pending_delay_sec =
      pending_delay_sec_;

    output.accepted_command_count =
      accepted_command_count_;

    output.rejected_command_count =
      rejected_command_count_;

    return output;
  }


private:

  std::string joint_name_;
  std::string bus_name_;

  std::uint16_t motor_id_{0};

  bool connected_{true};
  bool enabled_{true};

  VirtualMotorFault fault_{
    VirtualMotorFault::NONE};

  double position_rad_{0.0};
  double velocity_rad_s_{0.0};

  double target_position_rad_{0.0};
  double pending_target_rad_{0.0};

  double max_velocity_rad_s_{1.0};

  double response_delay_sec_{0.0};
  double pending_delay_sec_{0.0};

  bool command_pending_{false};

  std::uint64_t accepted_command_count_{0};
  std::uint64_t rejected_command_count_{0};
};

}  // namespace virtual_backend
}  // namespace encos_driver
