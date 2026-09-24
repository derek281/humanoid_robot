#include <iostream>
#include <stdexcept>

#include "encos_driver/virtual_encos_motor.hpp"
#include "encos_driver/virtual_encos_motor_bank.hpp"

using encos_driver::virtual_backend::VirtualEncosMotor;
using encos_driver::virtual_backend::VirtualEncosMotorBank;


int main()
{
  int failures = 0;


  {
    VirtualEncosMotorBank bank;

    bank.add_motor(
      VirtualEncosMotor(
        "joint_a",
        "virtual_can0",
        1));

    try {

      bank.add_motor(
        VirtualEncosMotor(
          "joint_a",
          "virtual_can0",
          2));

      std::cout
        << "FAIL: duplicate joint accepted\n";

      ++failures;

    } catch (
      const std::runtime_error &)
    {
      std::cout
        << "PASS: duplicate joint rejected\n";
    }
  }


  {
    VirtualEncosMotorBank bank;

    bank.add_motor(
      VirtualEncosMotor(
        "joint_a",
        "virtual_can0",
        1));

    try {

      bank.add_motor(
        VirtualEncosMotor(
          "joint_b",
          "virtual_can0",
          1));

      std::cout
        << "FAIL: duplicate address accepted\n";

      ++failures;

    } catch (
      const std::runtime_error &)
    {
      std::cout
        << "PASS: duplicate address rejected\n";
    }
  }


  {
    VirtualEncosMotorBank bank;

    bank.add_motor(
      VirtualEncosMotor(
        "joint_a",
        "virtual_can0",
        1));

    bank.add_motor(
      VirtualEncosMotor(
        "joint_b",
        "virtual_can1",
        1));

    if (
      bank.size() == 2)
    {
      std::cout
        << "PASS: same motor ID allowed on different buses\n";
    }
    else
    {
      std::cout
        << "FAIL: different-bus address handling\n";

      ++failures;
    }
  }


  if (
    failures != 0)
  {
    std::cout
      << "LAYER 09-10.06 DUPLICATE TEST: FAIL\n";

    return 1;
  }


  std::cout
    << "LAYER 09-10.06 DUPLICATE TEST: PASS\n";

  return 0;
}
