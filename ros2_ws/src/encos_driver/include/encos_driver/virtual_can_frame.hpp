#pragma once

#include <array>
#include <cstddef>
#include <cstdint>

namespace encos_driver
{
namespace virtual_backend
{

struct VirtualCanFrame
{
  static constexpr std::uint32_t kMaxStandardCanId =
    0x7FFU;

  static constexpr std::size_t kMaxDlc =
    8U;

  std::uint32_t can_id{0U};

  std::uint8_t dlc{0U};

  std::array<std::uint8_t, kMaxDlc> data{
    {0U, 0U, 0U, 0U, 0U, 0U, 0U, 0U}
  };


  [[nodiscard]]
  bool valid() const noexcept
  {
    return
      can_id <= kMaxStandardCanId &&
      dlc <= kMaxDlc;
  }


  [[nodiscard]]
  bool operator==(
    const VirtualCanFrame & other) const noexcept
  {
    if (
      can_id != other.can_id ||
      dlc != other.dlc)
    {
      return false;
    }

    for (
      std::size_t index = 0;
      index < dlc;
      ++index)
    {
      if (
        data[index] !=
        other.data[index])
      {
        return false;
      }
    }

    return true;
  }
};

}  // namespace virtual_backend
}  // namespace encos_driver
