#pragma once

#include <cstdint>
#include <limits>

#include "encos_driver/virtual_can_frame.hpp"
#include "encos_driver/virtual_encoder_model.hpp"

namespace encos_driver
{
namespace virtual_backend
{

class VirtualEncoderCanCodec
{
public:

  static bool encode(
    const VirtualEncoderSnapshot & snapshot,
    VirtualCanFrame & frame) noexcept
  {
    if (
      snapshot.unwrapped_count <
        static_cast<std::int64_t>(
          std::numeric_limits<
            std::int32_t>::min()) ||
      snapshot.unwrapped_count >
        static_cast<std::int64_t>(
          std::numeric_limits<
            std::int32_t>::max()))
    {
      return false;
    }

    frame =
      VirtualCanFrame{};

    frame.can_id =
      static_cast<std::uint32_t>(
        snapshot.motor_id);

    frame.dlc =
      8U;

    const std::int32_t signed_count =
      static_cast<std::int32_t>(
        snapshot.unwrapped_count);

    const std::uint32_t bits =
      static_cast<std::uint32_t>(
        signed_count);

    frame.data[0] =
      static_cast<std::uint8_t>(
        bits & 0xFFU);

    frame.data[1] =
      static_cast<std::uint8_t>(
        (bits >> 8U) & 0xFFU);

    frame.data[2] =
      static_cast<std::uint8_t>(
        (bits >> 16U) & 0xFFU);

    frame.data[3] =
      static_cast<std::uint8_t>(
        (bits >> 24U) & 0xFFU);

    frame.data[4] =
      snapshot.valid ?
      1U :
      0U;

    frame.data[5] =
      0U;

    frame.data[6] =
      0U;

    frame.data[7] =
      0U;

    return true;
  }


  static bool decode_count(
    const VirtualCanFrame & frame,
    std::int32_t & count) noexcept
  {
    if (
      !frame.valid() ||
      frame.dlc != 8U)
    {
      return false;
    }

    const std::uint32_t bits =
      static_cast<std::uint32_t>(
        frame.data[0])
      |
      (
        static_cast<std::uint32_t>(
          frame.data[1])
        << 8U
      )
      |
      (
        static_cast<std::uint32_t>(
          frame.data[2])
        << 16U
      )
      |
      (
        static_cast<std::uint32_t>(
          frame.data[3])
        << 24U
      );

    const std::int64_t signed_value =
      (
        bits <=
        0x7FFFFFFFU
      )
      ?
      static_cast<std::int64_t>(
        bits)
      :
      static_cast<std::int64_t>(
        bits) -
      4294967296LL;

    count =
      static_cast<std::int32_t>(
        signed_value);

    return true;
  }


  static bool decode_valid(
    const VirtualCanFrame & frame,
    bool & valid) noexcept
  {
    if (
      !frame.valid() ||
      frame.dlc != 8U)
    {
      return false;
    }

    if (
      frame.data[4] >
      1U)
    {
      return false;
    }

    valid =
      frame.data[4] ==
      1U;

    return true;
  }
};

}  // namespace virtual_backend
}  // namespace encos_driver
