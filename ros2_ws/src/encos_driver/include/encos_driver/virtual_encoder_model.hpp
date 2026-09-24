#pragma once

#include <cmath>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>

namespace encos_driver
{
namespace virtual_backend
{

struct VirtualEncoderSnapshot
{
  std::string joint_name;
  std::string bus_name;

  std::uint16_t motor_id{0U};

  std::uint32_t counts_per_revolution{0U};

  bool valid{true};

  std::int64_t unwrapped_count{0};

  std::uint32_t wrapped_count{0U};

  std::int64_t turn_count{0};

  double source_position_rad{0.0};

  double decoded_position_rad{0.0};

  double quantization_error_rad{0.0};
};


class VirtualEncoderModel
{
public:

  static constexpr double kTwoPi =
    6.283185307179586476925286766559;


  VirtualEncoderModel(
    std::string joint_name,
    std::string bus_name,
    std::uint16_t motor_id,
    std::uint32_t counts_per_revolution)
  : joint_name_(
      std::move(joint_name)),
    bus_name_(
      std::move(bus_name)),
    motor_id_(
      motor_id),
    counts_per_revolution_(
      counts_per_revolution)
  {
    if (
      counts_per_revolution_ == 0U)
    {
      throw std::invalid_argument(
        "counts_per_revolution must be > 0");
    }

    refresh_cache();
  }


  [[nodiscard]]
  const std::string &
  joint_name() const noexcept
  {
    return joint_name_;
  }


  [[nodiscard]]
  const std::string &
  bus_name() const noexcept
  {
    return bus_name_;
  }


  [[nodiscard]]
  std::uint16_t
  motor_id() const noexcept
  {
    return motor_id_;
  }


  [[nodiscard]]
  std::uint32_t
  counts_per_revolution() const noexcept
  {
    return counts_per_revolution_;
  }


  [[nodiscard]]
  bool valid() const noexcept
  {
    return valid_;
  }


  void set_valid(
    bool valid) noexcept
  {
    valid_ =
      valid;
  }


  [[nodiscard]]
  std::int64_t
  unwrapped_count() const noexcept
  {
    return unwrapped_count_;
  }


  [[nodiscard]]
  std::uint32_t
  wrapped_count() const noexcept
  {
    return wrapped_count_;
  }


  [[nodiscard]]
  std::int64_t
  turn_count() const noexcept
  {
    return turn_count_;
  }


  [[nodiscard]]
  double source_position_rad() const noexcept
  {
    return source_position_rad_;
  }


  [[nodiscard]]
  double decoded_position_rad() const noexcept
  {
    if (!valid_)
    {
      return
        std::numeric_limits<double>::
          quiet_NaN();
    }

    return decoded_position_rad_;
  }


  [[nodiscard]]
  double quantization_error_rad() const noexcept
  {
    if (!valid_)
    {
      return
        std::numeric_limits<double>::
          quiet_NaN();
    }

    return quantization_error_rad_;
  }


  [[nodiscard]]
  double count_resolution_rad() const noexcept
  {
    return
      kTwoPi /
      static_cast<double>(
        counts_per_revolution_);
  }


  bool sample_position_rad(
    double position_rad) noexcept
  {
    if (
      !std::isfinite(
        position_rad))
    {
      valid_ =
        false;

      return false;
    }

    const long double scaled =
      static_cast<long double>(
        position_rad) *
      static_cast<long double>(
        counts_per_revolution_) /
      static_cast<long double>(
        kTwoPi);

    constexpr long double kMin =
      static_cast<long double>(
        std::numeric_limits<
          std::int64_t>::min());

    constexpr long double kMax =
      static_cast<long double>(
        std::numeric_limits<
          std::int64_t>::max());

    if (
      scaled < kMin ||
      scaled > kMax)
    {
      valid_ =
        false;

      return false;
    }

    unwrapped_count_ =
      static_cast<std::int64_t>(
        std::llround(
          scaled));

    source_position_rad_ =
      position_rad;

    valid_ =
      true;

    refresh_cache();

    return true;
  }


  void force_unwrapped_count(
    std::int64_t count) noexcept
  {
    unwrapped_count_ =
      count;

    source_position_rad_ =
      count_to_position_rad(
        count);

    valid_ =
      true;

    refresh_cache();
  }


  [[nodiscard]]
  double count_to_position_rad(
    std::int64_t count) const noexcept
  {
    return
      static_cast<double>(
        count) *
      kTwoPi /
      static_cast<double>(
        counts_per_revolution_);
  }


  [[nodiscard]]
  VirtualEncoderSnapshot
  snapshot() const
  {
    VirtualEncoderSnapshot output;

    output.joint_name =
      joint_name_;

    output.bus_name =
      bus_name_;

    output.motor_id =
      motor_id_;

    output.counts_per_revolution =
      counts_per_revolution_;

    output.valid =
      valid_;

    output.unwrapped_count =
      unwrapped_count_;

    output.wrapped_count =
      wrapped_count_;

    output.turn_count =
      turn_count_;

    output.source_position_rad =
      source_position_rad_;

    output.decoded_position_rad =
      decoded_position_rad();

    output.quantization_error_rad =
      quantization_error_rad();

    return output;
  }


private:

  void refresh_cache() noexcept
  {
    const std::int64_t cpr =
      static_cast<std::int64_t>(
        counts_per_revolution_);

    std::int64_t remainder =
      unwrapped_count_ %
      cpr;

    if (
      remainder < 0)
    {
      remainder +=
        cpr;
    }

    wrapped_count_ =
      static_cast<std::uint32_t>(
        remainder);

    turn_count_ =
      (
        unwrapped_count_ -
        remainder
      ) /
      cpr;

    decoded_position_rad_ =
      count_to_position_rad(
        unwrapped_count_);

    quantization_error_rad_ =
      decoded_position_rad_ -
      source_position_rad_;
  }


  std::string joint_name_;

  std::string bus_name_;

  std::uint16_t motor_id_{0U};

  std::uint32_t
    counts_per_revolution_{0U};

  bool valid_{true};

  std::int64_t
    unwrapped_count_{0};

  std::uint32_t
    wrapped_count_{0U};

  std::int64_t
    turn_count_{0};

  double
    source_position_rad_{0.0};

  double
    decoded_position_rad_{0.0};

  double
    quantization_error_rad_{0.0};
};

}  // namespace virtual_backend
}  // namespace encos_driver
