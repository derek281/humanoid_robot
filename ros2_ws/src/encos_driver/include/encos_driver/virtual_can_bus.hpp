#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>
#include <string>
#include <utility>

#include "encos_driver/virtual_can_frame.hpp"

namespace encos_driver
{
namespace virtual_backend
{

enum class VirtualCanBusFault
{
  NONE,
  BUS_OFF,
  DROP_TX,
  DROP_RX
};


struct VirtualCanBusCounters
{
  std::uint64_t tx_attempted{0U};
  std::uint64_t tx_accepted{0U};
  std::uint64_t tx_dropped{0U};
  std::uint64_t tx_rejected{0U};

  std::uint64_t rx_attempted{0U};
  std::uint64_t rx_accepted{0U};
  std::uint64_t rx_dropped{0U};
  std::uint64_t rx_rejected{0U};
};


class VirtualCanBus
{
public:

  explicit VirtualCanBus(
    std::string name,
    std::size_t tx_capacity = 256U,
    std::size_t rx_capacity = 256U)
  : name_(std::move(name)),
    tx_capacity_(tx_capacity),
    rx_capacity_(rx_capacity)
  {
  }


  [[nodiscard]]
  const std::string & name() const noexcept
  {
    return name_;
  }


  [[nodiscard]]
  bool online() const noexcept
  {
    return
      online_ &&
      fault_ !=
        VirtualCanBusFault::BUS_OFF;
  }


  void set_online(
    bool value) noexcept
  {
    online_ =
      value;
  }


  [[nodiscard]]
  VirtualCanBusFault fault() const noexcept
  {
    return fault_;
  }


  void set_fault(
    VirtualCanBusFault fault) noexcept
  {
    fault_ =
      fault;
  }


  void clear_fault() noexcept
  {
    fault_ =
      VirtualCanBusFault::NONE;
  }


  [[nodiscard]]
  std::size_t tx_queue_size() const noexcept
  {
    return tx_queue_.size();
  }


  [[nodiscard]]
  std::size_t rx_queue_size() const noexcept
  {
    return rx_queue_.size();
  }


  [[nodiscard]]
  const VirtualCanBusCounters &
  counters() const noexcept
  {
    return counters_;
  }


  bool transmit(
    const VirtualCanFrame & frame) noexcept
  {
    ++counters_.tx_attempted;

    if (
      !frame.valid() ||
      !online())
    {
      ++counters_.tx_rejected;

      return false;
    }

    if (
      fault_ ==
      VirtualCanBusFault::DROP_TX)
    {
      ++counters_.tx_dropped;

      return false;
    }

    if (
      tx_queue_.size() >=
      tx_capacity_)
    {
      ++counters_.tx_rejected;

      return false;
    }

    tx_queue_.push_back(
      frame);

    ++counters_.tx_accepted;

    return true;
  }


  bool inject_receive(
    const VirtualCanFrame & frame) noexcept
  {
    ++counters_.rx_attempted;

    if (
      !frame.valid() ||
      !online())
    {
      ++counters_.rx_rejected;

      return false;
    }

    if (
      fault_ ==
      VirtualCanBusFault::DROP_RX)
    {
      ++counters_.rx_dropped;

      return false;
    }

    if (
      rx_queue_.size() >=
      rx_capacity_)
    {
      ++counters_.rx_rejected;

      return false;
    }

    rx_queue_.push_back(
      frame);

    ++counters_.rx_accepted;

    return true;
  }


  bool pop_transmitted(
    VirtualCanFrame & frame) noexcept
  {
    if (
      tx_queue_.empty())
    {
      return false;
    }

    frame =
      tx_queue_.front();

    tx_queue_.pop_front();

    return true;
  }


  bool pop_received(
    VirtualCanFrame & frame) noexcept
  {
    if (
      rx_queue_.empty())
    {
      return false;
    }

    frame =
      rx_queue_.front();

    rx_queue_.pop_front();

    return true;
  }


  void clear_queues() noexcept
  {
    tx_queue_.clear();
    rx_queue_.clear();
  }


  void reset() noexcept
  {
    online_ =
      true;

    fault_ =
      VirtualCanBusFault::NONE;

    clear_queues();

    counters_ =
      VirtualCanBusCounters{};
  }


private:

  std::string name_;

  std::size_t tx_capacity_{256U};
  std::size_t rx_capacity_{256U};

  bool online_{true};

  VirtualCanBusFault fault_{
    VirtualCanBusFault::NONE};

  std::deque<VirtualCanFrame>
    tx_queue_;

  std::deque<VirtualCanFrame>
    rx_queue_;

  VirtualCanBusCounters
    counters_;
};

}  // namespace virtual_backend
}  // namespace encos_driver
