#pragma once

#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/virtual_encos_motor.hpp"

namespace encos_driver
{
namespace virtual_backend
{

class VirtualEncosMotorBank
{
public:
  VirtualEncosMotorBank() = default;


  static VirtualEncosMotorBank from_generated_manifest(
    double max_velocity_rad_s = 1.0,
    double response_delay_sec = 0.0)
  {
    VirtualEncosMotorBank bank;

    for (
      const auto & entry :
      kVirtualMotorManifest)
    {
      bank.add_motor(
        VirtualEncosMotor(
          entry.joint_name,
          entry.bus_name,
          entry.motor_id,
          0.0,
          max_velocity_rad_s,
          response_delay_sec));
    }

    return bank;
  }


  void add_motor(
    VirtualEncosMotor motor)
  {
    const std::string joint_name =
      motor.joint_name();

    const std::string address_key =
      make_address_key(
        motor.bus_name(),
        motor.motor_id());

    if (
      joint_index_.find(
        joint_name) !=
      joint_index_.end())
    {
      throw std::runtime_error(
        "duplicate virtual motor joint: " +
        joint_name);
    }

    if (
      address_index_.find(
        address_key) !=
      address_index_.end())
    {
      throw std::runtime_error(
        "duplicate virtual motor address: " +
        address_key);
    }

    const std::size_t index =
      motors_.size();

    motors_.push_back(
      std::move(motor));

    joint_index_[
      joint_name] =
      index;

    address_index_[
      address_key] =
      index;
  }


  [[nodiscard]]
  std::size_t size() const noexcept
  {
    return motors_.size();
  }


  [[nodiscard]]
  bool empty() const noexcept
  {
    return motors_.empty();
  }


  VirtualEncosMotor * find_by_joint(
    const std::string & joint_name) noexcept
  {
    const auto iterator =
      joint_index_.find(
        joint_name);

    if (
      iterator ==
      joint_index_.end())
    {
      return nullptr;
    }

    return &motors_[
      iterator->second];
  }


  const VirtualEncosMotor * find_by_joint(
    const std::string & joint_name) const noexcept
  {
    const auto iterator =
      joint_index_.find(
        joint_name);

    if (
      iterator ==
      joint_index_.end())
    {
      return nullptr;
    }

    return &motors_[
      iterator->second];
  }


  VirtualEncosMotor * find_by_address(
    const std::string & bus_name,
    std::uint16_t motor_id) noexcept
  {
    const auto address_key =
      make_address_key(
        bus_name,
        motor_id);

    const auto iterator =
      address_index_.find(
        address_key);

    if (
      iterator ==
      address_index_.end())
    {
      return nullptr;
    }

    return &motors_[
      iterator->second];
  }


  const VirtualEncosMotor * find_by_address(
    const std::string & bus_name,
    std::uint16_t motor_id) const noexcept
  {
    const auto address_key =
      make_address_key(
        bus_name,
        motor_id);

    const auto iterator =
      address_index_.find(
        address_key);

    if (
      iterator ==
      address_index_.end())
    {
      return nullptr;
    }

    return &motors_[
      iterator->second];
  }


  bool command_position(
    const std::string & joint_name,
    double position_rad) noexcept
  {
    auto * motor =
      find_by_joint(
        joint_name);

    if (
      motor ==
      nullptr)
    {
      return false;
    }

    return motor->command_position(
      position_rad);
  }


  bool set_fault(
    const std::string & joint_name,
    VirtualMotorFault fault) noexcept
  {
    auto * motor =
      find_by_joint(
        joint_name);

    if (
      motor ==
      nullptr)
    {
      return false;
    }

    motor->set_fault(
      fault);

    return true;
  }


  bool clear_fault(
    const std::string & joint_name) noexcept
  {
    auto * motor =
      find_by_joint(
        joint_name);

    if (
      motor ==
      nullptr)
    {
      return false;
    }

    motor->clear_fault();

    return true;
  }


  bool set_connected(
    const std::string & joint_name,
    bool connected) noexcept
  {
    auto * motor =
      find_by_joint(
        joint_name);

    if (
      motor ==
      nullptr)
    {
      return false;
    }

    motor->set_connected(
      connected);

    return true;
  }


  bool set_enabled(
    const std::string & joint_name,
    bool enabled) noexcept
  {
    auto * motor =
      find_by_joint(
        joint_name);

    if (
      motor ==
      nullptr)
    {
      return false;
    }

    motor->set_enabled(
      enabled);

    return true;
  }


  void update_all(
    double dt_sec) noexcept
  {
    for (
      auto & motor :
      motors_)
    {
      motor.update(
        dt_sec);
    }
  }


  [[nodiscard]]
  std::size_t connected_count() const noexcept
  {
    std::size_t count =
      0;

    for (
      const auto & motor :
      motors_)
    {
      if (
        motor.connected())
      {
        ++count;
      }
    }

    return count;
  }


  [[nodiscard]]
  std::size_t enabled_count() const noexcept
  {
    std::size_t count =
      0;

    for (
      const auto & motor :
      motors_)
    {
      if (
        motor.enabled())
      {
        ++count;
      }
    }

    return count;
  }


  [[nodiscard]]
  std::size_t faulted_count() const noexcept
  {
    std::size_t count =
      0;

    for (
      const auto & motor :
      motors_)
    {
      if (
        motor.fault() !=
        VirtualMotorFault::NONE)
      {
        ++count;
      }
    }

    return count;
  }


  [[nodiscard]]
  std::vector<VirtualMotorSnapshot>
  snapshots() const
  {
    std::vector<VirtualMotorSnapshot>
      output;

    output.reserve(
      motors_.size());

    for (
      const auto & motor :
      motors_)
    {
      output.push_back(
        motor.snapshot());
    }

    return output;
  }


private:
  static std::string make_address_key(
    const std::string & bus_name,
    std::uint16_t motor_id)
  {
    return
      bus_name +
      ":" +
      std::to_string(
        motor_id);
  }


  std::vector<VirtualEncosMotor>
    motors_;

  std::unordered_map<
    std::string,
    std::size_t>
    joint_index_;

  std::unordered_map<
    std::string,
    std::size_t>
    address_index_;
};

}  // namespace virtual_backend
}  // namespace encos_driver
