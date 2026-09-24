#include <cstdint>
#include <iostream>
#include <string>

#include "encos_driver/virtual_can_frame.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"
#include "encos_driver/virtual_encoder_can_codec.hpp"
#include "encos_driver/virtual_encoder_model.hpp"

using encos_driver::virtual_backend::VirtualCanFrame;
using encos_driver::virtual_backend::VirtualDualCanBackend;
using encos_driver::virtual_backend::VirtualEncoderCanCodec;
using encos_driver::virtual_backend::VirtualEncoderModel;

namespace
{

int failures = 0;


void check(
  bool condition,
  const std::string & message)
{
  if (condition)
  {
    std::cout
      << "PASS: "
      << message
      << '\n';
  }
  else
  {
    std::cout
      << "FAIL: "
      << message
      << '\n';

    ++failures;
  }
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.08 — ENCODER/CAN INTEGRATION TEST\n"
    << "============================================================\n";


  VirtualDualCanBackend can_backend;


  VirtualEncoderModel encoder(
    "left_hip_pitch_joint",
    "virtual_can0",
    4U,
    65536U);


  encoder.force_unwrapped_count(
    123456);


  VirtualCanFrame frame;


  check(
    VirtualEncoderCanCodec::encode(
      encoder.snapshot(),
      frame),
    "positive encoder count encoded");


  check(
    frame.can_id == 4U,
    "CAN ID matches motor ID");


  check(
    frame.dlc == 8U,
    "simulation encoder frame DLC = 8");


  check(
    can_backend.inject_from_motor(
      "virtual_can0",
      4U,
      frame),
    "encoder frame injected onto virtual_can0");


  VirtualCanFrame received;


  check(
    can_backend.pop_host_receive(
      "virtual_can0",
      received),
    "host receives encoder frame");


  std::int32_t decoded_count =
    0;


  check(
    VirtualEncoderCanCodec::decode_count(
      received,
      decoded_count),
    "encoder count decoded");


  check(
    decoded_count ==
      123456,
    "positive encoder count preserved");


  bool decoded_valid =
    false;


  check(
    VirtualEncoderCanCodec::decode_valid(
      received,
      decoded_valid),
    "valid flag decoded");


  check(
    decoded_valid,
    "valid encoder flag preserved");


  VirtualCanFrame other_bus_frame;


  check(
    !can_backend.pop_host_receive(
      "virtual_can1",
      other_bus_frame),
    "virtual_can1 isolated from virtual_can0 encoder frame");


  VirtualEncoderModel negative_encoder(
    "right_hip_pitch_joint",
    "virtual_can1",
    4U,
    65536U);


  negative_encoder.force_unwrapped_count(
    -98765);


  VirtualCanFrame negative_frame;


  check(
    VirtualEncoderCanCodec::encode(
      negative_encoder.snapshot(),
      negative_frame),
    "negative encoder count encoded");


  check(
    can_backend.inject_from_motor(
      "virtual_can1",
      4U,
      negative_frame),
    "negative count frame injected on virtual_can1");


  VirtualCanFrame negative_received;


  check(
    can_backend.pop_host_receive(
      "virtual_can1",
      negative_received),
    "negative count frame received");


  decoded_count =
    0;


  check(
    VirtualEncoderCanCodec::decode_count(
      negative_received,
      decoded_count),
    "negative encoder count decoded");


  check(
    decoded_count ==
      -98765,
    "negative encoder count preserved");


  negative_encoder.set_valid(
    false);


  VirtualCanFrame invalid_encoder_frame;


  check(
    VirtualEncoderCanCodec::encode(
      negative_encoder.snapshot(),
      invalid_encoder_frame),
    "invalid encoder status encoded");


  decoded_valid =
    true;


  check(
    VirtualEncoderCanCodec::decode_valid(
      invalid_encoder_frame,
      decoded_valid),
    "invalid status flag decoded");


  check(
    !decoded_valid,
    "invalid encoder flag preserved");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.08 ENCODER/CAN INTEGRATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.08 ENCODER/CAN INTEGRATION: PASS\n"
    << "============================================================\n";


  return 0;
}
