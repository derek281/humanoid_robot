#include <cstdint>
#include <iostream>
#include <string>

#include "encos_driver/virtual_can_frame.hpp"
#include "encos_driver/virtual_can_bus.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

using encos_driver::virtual_backend::VirtualCanBus;
using encos_driver::virtual_backend::VirtualCanBusFault;
using encos_driver::virtual_backend::VirtualCanFrame;
using encos_driver::virtual_backend::VirtualDualCanBackend;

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


VirtualCanFrame frame(
  std::uint32_t id,
  std::uint8_t value)
{
  VirtualCanFrame output;

  output.can_id =
    id;

  output.dlc =
    1U;

  output.data[0] =
    value;

  return output;
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.07 — VIRTUAL DUAL-CAN TEST\n"
    << "============================================================\n";


  VirtualDualCanBackend backend;


  check(
    backend.bus_count() == 2U,
    "bus count = 2");


  check(
    backend.registered_motor_count() == 23U,
    "registered motor count = 23");


  check(
    backend.motor_count_on_bus(
      "virtual_can0") == 12U,
    "virtual_can0 motor count = 12");


  check(
    backend.motor_count_on_bus(
      "virtual_can1") == 11U,
    "virtual_can1 motor count = 11");


  check(
    backend.joint_for_address(
      "virtual_can0",
      4U) ==
      "left_hip_pitch_joint",
    "virtual_can0:4 routing correct");


  check(
    backend.joint_for_address(
      "virtual_can1",
      4U) ==
      "right_hip_pitch_joint",
    "virtual_can1:4 routing correct");


  const auto tx =
    frame(
      4U,
      0x55U);


  check(
    backend.transmit_to_motor(
      "virtual_can0",
      4U,
      tx),
    "virtual_can0 TX accepted");


  VirtualCanFrame tx_result;


  check(
    backend.pop_host_transmit(
      "virtual_can0",
      tx_result),
    "virtual_can0 TX popped");


  check(
    tx_result == tx,
    "TX payload preserved");


  VirtualCanFrame isolated;


  check(
    !backend.pop_host_transmit(
      "virtual_can1",
      isolated),
    "bus isolation maintained");


  const auto rx =
    frame(
      11U,
      0xAAU);


  check(
    backend.inject_from_motor(
      "virtual_can1",
      11U,
      rx),
    "virtual_can1 RX injection accepted");


  VirtualCanFrame rx_result;


  check(
    backend.pop_host_receive(
      "virtual_can1",
      rx_result),
    "virtual_can1 RX popped");


  check(
    rx_result == rx,
    "RX payload preserved");


  check(
    !backend.has_motor(
      "virtual_can0",
      100U),
    "unknown motor rejected");


  check(
    backend.bus(
      "virtual_can2") ==
      nullptr,
    "unknown bus rejected");


  backend.set_bus_fault(
    "virtual_can0",
    VirtualCanBusFault::BUS_OFF);


  check(
    !backend.transmit_to_motor(
      "virtual_can0",
      4U,
      tx),
    "BUS_OFF rejects TX");


  backend.clear_bus_fault(
    "virtual_can0");


  check(
    backend.transmit_to_motor(
      "virtual_can0",
      4U,
      tx),
    "TX recovers after BUS_OFF clear");


  backend.set_bus_fault(
    "virtual_can0",
    VirtualCanBusFault::DROP_TX);


  check(
    !backend.transmit_to_motor(
      "virtual_can0",
      4U,
      tx),
    "DROP_TX fault works");


  backend.clear_bus_fault(
    "virtual_can0");


  backend.set_bus_fault(
    "virtual_can1",
    VirtualCanBusFault::DROP_RX);


  check(
    !backend.inject_from_motor(
      "virtual_can1",
      11U,
      rx),
    "DROP_RX fault works");


  backend.clear_bus_fault(
    "virtual_can1");


  VirtualCanFrame bad_dlc;

  bad_dlc.can_id =
    1U;

  bad_dlc.dlc =
    9U;


  check(
    !bad_dlc.valid(),
    "DLC > 8 rejected");


  VirtualCanFrame bad_id;

  bad_id.can_id =
    0x800U;


  check(
    !bad_id.valid(),
    "CAN ID > 0x7FF rejected");


  VirtualCanBus small(
    "test",
    1U,
    1U);


  const auto small_frame =
    frame(
      1U,
      1U);


  check(
    small.transmit(
      small_frame),
    "first TX queue entry accepted");


  check(
    !small.transmit(
      small_frame),
    "TX queue overflow rejected");


  check(
    small.inject_receive(
      small_frame),
    "first RX queue entry accepted");


  check(
    !small.inject_receive(
      small_frame),
    "RX queue overflow rejected");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.07 VIRTUAL DUAL-CAN BACKEND: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.07 VIRTUAL DUAL-CAN BACKEND: PASS\n"
    << "============================================================\n";


  return 0;
}
