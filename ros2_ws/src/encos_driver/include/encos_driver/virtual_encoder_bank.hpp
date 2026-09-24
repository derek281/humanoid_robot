#pragma once

#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/virtual_encos_motor_bank.hpp"
#include "encos_driver/virtual_encoder_model.hpp"

namespace encos_driver
{
namespace virtual_backend
{

class VirtualEncoderBank
{
public:

  VirtualEncoderBank() = default;


  static VirtualEncoderBank
  from_generated_manifest(
    std::uint32_t counts_per_revolution =
      65536U)
  {
    VirtualEncoderBank bank;

    for (
      const auto & entry :
      kVirtualMotorManifest)
    {
      bank.add_encoder(
        VirtualEncoderModel(
          entry.joint_name,
          entry.bus_name,
          entry.motor_id,
          counts_per_revolution));
    }

    return bank;
  }


  void add_encoder(
    VirtualEncoderModel encoder)
  {
    const std::string joint_name =
      encoder.joint_name();

    const std::string address =
      make_address_key(
        encoder.bus_name(),
        encoder.motor_id());

    if (
      joint_index_.find(
        joint_name) !=
      joint_index_.end())
    {
      throw std::runtime_error(
        "duplicate virtual encoder joint: " +
        joint_name);
    }

    if (
      address_index_.find(
        address) !=
      address_index_.end())
    {
      throw std::runtime_error(
        "duplicate virtual encoder address: " +
        address);
    }

    const std::size_t index =
      encoders_.size();

    encoders_.push_back(
      std::move(
        encoder));

    joint_index_[
      joint_name] =
      index;

    address_index_[
      address] =
      index;
  }


  [[nodiscard]]
  std::size_t size() const noexcept
  {
    return encoders_.size();
  }


  VirtualEncoderModel * find_by_joint(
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

    return &encoders_[
      iterator->second];
  }


  const VirtualEncoderModel * find_by_joint(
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

    return &encoders_[
      iterator->second];
  }


  VirtualEncoderModel * find_by_address(
    const std::string & bus_name,
    std::uint16_t motor_id) noexcept
  {
    const auto iterator =
      address_index_.find(
        make_address_key(
          bus_name,
          motor_id));

    if (
      iterator ==
      address_index_.end())
    {
      return nullptr;
    }

    return &encoders_[
      iterator->second];
  }


  bool sample_joint_from_motor_bank(
    const std::string & joint_name,
    const VirtualEncosMotorBank & motor_bank)
  {
    auto * encoder =
      find_by_joint(
        joint_name);

    if (
      encoder == nullptr)
    {
      return false;
    }

    const auto * motor =
      motor_bank.find_by_joint(
        joint_name);

    if (
      motor == nullptr)
    {
      encoder->set_valid(
        false);

      return false;
    }

    const double measured =
      motor->measured_position_rad();

    return encoder->sample_position_rad(
      measured);
  }


  bool sample_all_from_motor_bank(
    const VirtualEncosMotorBank & motor_bank)
  {
    bool all_valid =
      true;

    for (
      auto & encoder :
      encoders_)
    {
      const auto * motor =
        motor_bank.find_by_joint(
          encoder.joint_name());

      if (
        motor == nullptr)
      {
        encoder.set_valid(
          false);

        all_valid =
          false;

        continue;
      }

      if (
        !encoder.sample_position_rad(
          motor->
            measured_position_rad()))
      {
        all_valid =
          false;
      }
    }

    return all_valid;
  }


  [[nodiscard]]
  std::vector<VirtualEncoderSnapshot>
  snapshots() const
  {
    std::vector<VirtualEncoderSnapshot>
      output;

    output.reserve(
      encoders_.size());

    for (
      const auto & encoder :
      encoders_)
    {
      output.push_back(
        encoder.snapshot());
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


  std::vector<VirtualEncoderModel>
    encoders_;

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
