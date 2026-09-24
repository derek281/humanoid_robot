#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <unordered_map>

#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/virtual_can_bus.hpp"

namespace encos_driver
{
namespace virtual_backend
{

class VirtualDualCanBackend
{
public:

  explicit VirtualDualCanBackend(
    std::size_t tx_capacity = 256U,
    std::size_t rx_capacity = 256U)
  : can0_(
      "virtual_can0",
      tx_capacity,
      rx_capacity),
    can1_(
      "virtual_can1",
      tx_capacity,
      rx_capacity)
  {
    register_manifest();
  }


  [[nodiscard]]
  std::size_t bus_count() const noexcept
  {
    return 2U;
  }


  [[nodiscard]]
  std::size_t registered_motor_count() const noexcept
  {
    return
      address_to_joint_.size();
  }


  [[nodiscard]]
  std::size_t motor_count_on_bus(
    const std::string & bus_name) const noexcept
  {
    std::size_t count =
      0U;

    for (
      const auto & entry :
      kVirtualMotorManifest)
    {
      if (
        bus_name ==
        entry.bus_name)
      {
        ++count;
      }
    }

    return count;
  }


  VirtualCanBus * bus(
    const std::string & bus_name) noexcept
  {
    if (
      bus_name ==
      "virtual_can0")
    {
      return &can0_;
    }

    if (
      bus_name ==
      "virtual_can1")
    {
      return &can1_;
    }

    return nullptr;
  }


  const VirtualCanBus * bus(
    const std::string & bus_name) const noexcept
  {
    if (
      bus_name ==
      "virtual_can0")
    {
      return &can0_;
    }

    if (
      bus_name ==
      "virtual_can1")
    {
      return &can1_;
    }

    return nullptr;
  }


  [[nodiscard]]
  bool has_motor(
    const std::string & bus_name,
    std::uint16_t motor_id) const
  {
    return
      address_to_joint_.find(
        address_key(
          bus_name,
          motor_id)) !=
      address_to_joint_.end();
  }


  [[nodiscard]]
  std::string joint_for_address(
    const std::string & bus_name,
    std::uint16_t motor_id) const
  {
    const auto iterator =
      address_to_joint_.find(
        address_key(
          bus_name,
          motor_id));

    if (
      iterator ==
      address_to_joint_.end())
    {
      return {};
    }

    return
      iterator->second;
  }


  bool transmit_to_motor(
    const std::string & bus_name,
    std::uint16_t motor_id,
    const VirtualCanFrame & frame) noexcept
  {
    if (
      !has_motor(
        bus_name,
        motor_id))
    {
      return false;
    }

    if (
      frame.can_id !=
      static_cast<std::uint32_t>(
        motor_id))
    {
      return false;
    }

    auto * selected_bus =
      bus(
        bus_name);

    if (
      selected_bus ==
      nullptr)
    {
      return false;
    }

    return
      selected_bus->transmit(
        frame);
  }


  bool inject_from_motor(
    const std::string & bus_name,
    std::uint16_t motor_id,
    const VirtualCanFrame & frame) noexcept
  {
    if (
      !has_motor(
        bus_name,
        motor_id))
    {
      return false;
    }

    if (
      frame.can_id !=
      static_cast<std::uint32_t>(
        motor_id))
    {
      return false;
    }

    auto * selected_bus =
      bus(
        bus_name);

    if (
      selected_bus ==
      nullptr)
    {
      return false;
    }

    return
      selected_bus->inject_receive(
        frame);
  }


  bool pop_host_transmit(
    const std::string & bus_name,
    VirtualCanFrame & frame) noexcept
  {
    auto * selected_bus =
      bus(
        bus_name);

    if (
      selected_bus ==
      nullptr)
    {
      return false;
    }

    return
      selected_bus->pop_transmitted(
        frame);
  }


  bool pop_host_receive(
    const std::string & bus_name,
    VirtualCanFrame & frame) noexcept
  {
    auto * selected_bus =
      bus(
        bus_name);

    if (
      selected_bus ==
      nullptr)
    {
      return false;
    }

    return
      selected_bus->pop_received(
        frame);
  }


  bool set_bus_online(
    const std::string & bus_name,
    bool online) noexcept
  {
    auto * selected_bus =
      bus(
        bus_name);

    if (
      selected_bus ==
      nullptr)
    {
      return false;
    }

    selected_bus->set_online(
      online);

    return true;
  }


  bool set_bus_fault(
    const std::string & bus_name,
    VirtualCanBusFault fault) noexcept
  {
    auto * selected_bus =
      bus(
        bus_name);

    if (
      selected_bus ==
      nullptr)
    {
      return false;
    }

    selected_bus->set_fault(
      fault);

    return true;
  }


  bool clear_bus_fault(
    const std::string & bus_name) noexcept
  {
    auto * selected_bus =
      bus(
        bus_name);

    if (
      selected_bus ==
      nullptr)
    {
      return false;
    }

    selected_bus->clear_fault();

    return true;
  }


  void reset() noexcept
  {
    can0_.reset();
    can1_.reset();
  }


private:

  static std::string address_key(
    const std::string & bus_name,
    std::uint16_t motor_id)
  {
    return
      bus_name +
      ":" +
      std::to_string(
        motor_id);
  }


  void register_manifest()
  {
    for (
      const auto & entry :
      kVirtualMotorManifest)
    {
      address_to_joint_.emplace(
        address_key(
          entry.bus_name,
          entry.motor_id),
        entry.joint_name);
    }
  }


  VirtualCanBus can0_;
  VirtualCanBus can1_;

  std::unordered_map<
    std::string,
    std::string>
    address_to_joint_;
};

}  // namespace virtual_backend
}  // namespace encos_driver
