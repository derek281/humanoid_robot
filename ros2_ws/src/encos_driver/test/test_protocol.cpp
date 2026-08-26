#include <array>
#include <cstdint>
#include <gtest/gtest.h>

#include "encos_driver/protocol.hpp"

using encos_driver::protocol::AckType;
using encos_driver::protocol::BrakeKind;
using encos_driver::protocol::CommunicationMode;

namespace
{
template<std::size_t N>
void expect_prefix(const encos_driver::protocol::CanFrame & f, const std::array<std::uint8_t, N> & expected)
{
  ASSERT_EQ(f.length, N);
  for (std::size_t i = 0; i < N; ++i) EXPECT_EQ(f.data[i], expected[i]) << "byte " << i;
}
}

TEST(EncosV119, HybridManualVector)
{
  // Manual V1.19EAP page 28 / Table 9-1.
  const auto r = encos_driver::protocol::encode_hybrid(1, 20.0F, 5.0F, 0.0F, 0.0F, 0.0F);
  ASSERT_TRUE(r);
  expect_prefix(r.frame, std::array<std::uint8_t,8>{0x01,0x47,0xFF,0x7F,0xFF,0x7F,0xF7,0xFF});
}

TEST(EncosV119, ServoPositionManualVectors)
{
  auto r0 = encos_driver::protocol::encode_position(1, 0.0F, 20.0F, 5.0F, AckType::type2);
  auto rp = encos_driver::protocol::encode_position(1, 90.0F, 20.0F, 5.0F, AckType::type2);
  auto rn = encos_driver::protocol::encode_position(1, -90.0F, 20.0F, 5.0F, AckType::type2);
  ASSERT_TRUE(r0); ASSERT_TRUE(rp); ASSERT_TRUE(rn);
  expect_prefix(r0.frame, std::array<std::uint8_t,8>{0x20,0x00,0x00,0x00,0x00,0x32,0x00,0xCA});
  expect_prefix(rp.frame, std::array<std::uint8_t,8>{0x28,0x56,0x80,0x00,0x00,0x32,0x00,0xCA});
  expect_prefix(rn.frame, std::array<std::uint8_t,8>{0x38,0x56,0x80,0x00,0x00,0x32,0x00,0xCA});
}

TEST(EncosV119, ServoVelocityManualVectors)
{
  auto r20 = encos_driver::protocol::encode_velocity(1, 20.0F, 5.0F, AckType::type3);
  auto r60 = encos_driver::protocol::encode_velocity(1, 60.0F, 5.0F, AckType::type3);
  auto rn60 = encos_driver::protocol::encode_velocity(1, -60.0F, 5.0F, AckType::type3);
  ASSERT_TRUE(r20); ASSERT_TRUE(r60); ASSERT_TRUE(rn60);
  expect_prefix(r20.frame, std::array<std::uint8_t,7>{0x43,0x41,0xA0,0x00,0x00,0x00,0x32});
  expect_prefix(r60.frame, std::array<std::uint8_t,7>{0x43,0x42,0x70,0x00,0x00,0x00,0x32});
  expect_prefix(rn60.frame, std::array<std::uint8_t,7>{0x43,0xC2,0x70,0x00,0x00,0x00,0x32});
}

TEST(EncosV119, CurrentTorqueManualVectors)
{
  auto c = encos_driver::protocol::encode_current(1, 5.0F, AckType::type2);
  auto cn = encos_driver::protocol::encode_current(1, -5.0F, AckType::type2);
  auto t = encos_driver::protocol::encode_torque(1, 5.0F, AckType::type2);
  auto tn = encos_driver::protocol::encode_torque(1, -5.0F, AckType::type2);
  ASSERT_TRUE(c); ASSERT_TRUE(cn); ASSERT_TRUE(t); ASSERT_TRUE(tn);
  expect_prefix(c.frame, std::array<std::uint8_t,3>{0x62,0x01,0xF4});
  expect_prefix(cn.frame, std::array<std::uint8_t,3>{0x62,0xFE,0x0C});
  expect_prefix(t.frame, std::array<std::uint8_t,3>{0x66,0x01,0xF4});
  expect_prefix(tn.frame, std::array<std::uint8_t,3>{0x66,0xFE,0x0C});
}

TEST(EncosV119, BrakeManualVectors)
{
  auto vd = encos_driver::protocol::encode_brake_mode(1, BrakeKind::variable_damping, 0.0F, AckType::type1);
  auto dyn = encos_driver::protocol::encode_brake_mode(1, BrakeKind::energy_dissipation, 5.0F, AckType::type1);
  auto regen = encos_driver::protocol::encode_brake_mode(1, BrakeKind::regenerative, 5.0F, AckType::type1);
  auto em = encos_driver::protocol::encode_electromagnetic_brake_via_mode3(1, true);
  auto dedicated = encos_driver::protocol::encode_brake_control(1, true);
  ASSERT_TRUE(vd); ASSERT_TRUE(dyn); ASSERT_TRUE(regen); ASSERT_TRUE(em); ASSERT_TRUE(dedicated);
  expect_prefix(vd.frame, std::array<std::uint8_t,3>{0x69,0x00,0x00});
  expect_prefix(dyn.frame, std::array<std::uint8_t,3>{0x6D,0x01,0xF4});
  expect_prefix(regen.frame, std::array<std::uint8_t,3>{0x71,0x01,0xF4});
  expect_prefix(em.frame, std::array<std::uint8_t,3>{0x75,0x00,0x01});
  expect_prefix(dedicated.frame, std::array<std::uint8_t,2>{0x80,0x01});
}

TEST(EncosV119, QueryAndConfigurationManualVectors)
{
  auto q = encos_driver::protocol::encode_query(1, encos_driver::protocol::Query::position);
  auto accel = encos_driver::protocol::encode_config_acceleration(1, 20.0F, 0);
  auto comm = encos_driver::protocol::encode_config_communication_mode(1, CommunicationMode::can_fd, 1);
  auto timeout = encos_driver::protocol::encode_config_can_timeout(1, 500, 0);
  auto zero_offset = encos_driver::protocol::encode_config_zero_offset_angle(1, 10.0F, 0);
  ASSERT_TRUE(q); ASSERT_TRUE(accel); ASSERT_TRUE(comm); ASSERT_TRUE(timeout); ASSERT_TRUE(zero_offset);
  expect_prefix(q.frame, std::array<std::uint8_t,2>{0xE1,0x01});
  expect_prefix(accel.frame, std::array<std::uint8_t,4>{0xC0,0x01,0x07,0xD0});
  expect_prefix(comm.frame, std::array<std::uint8_t,3>{0xC1,0x02,0x01});
  expect_prefix(timeout.frame, std::array<std::uint8_t,4>{0xC0,0x0B,0x01,0xF4});
  expect_prefix(zero_offset.frame, std::array<std::uint8_t,4>{0xC0,0x11,0x03,0xE8});
}

TEST(EncosV119, SpecialManualVectors)
{
  auto zero = encos_driver::protocol::encode_set_zero(1);
  auto id = encos_driver::protocol::encode_set_can_id(1, 2);
  ASSERT_TRUE(zero); ASSERT_TRUE(id);
  EXPECT_EQ(zero.frame.can_id, 0x7FF);
  EXPECT_EQ(id.frame.can_id, 0x7FF);
  expect_prefix(zero.frame, std::array<std::uint8_t,4>{0x00,0x01,0x00,0x03});
  expect_prefix(id.frame, std::array<std::uint8_t,6>{0x00,0x01,0x00,0x04,0x00,0x02});
  const auto reset = encos_driver::protocol::encode_reset_can_id();
  expect_prefix(reset, std::array<std::uint8_t,6>{0x7F,0x7F,0x00,0x05,0x7F,0x7F});
  const auto query_id = encos_driver::protocol::encode_query_current_id();
  expect_prefix(query_id, std::array<std::uint8_t,4>{0xFF,0xFF,0x00,0x82});
}

TEST(EncosV119, FaultCodeFiveIsEncoderError)
{
  EXPECT_EQ(encos_driver::protocol::fault_string(5), "motor encoder error");
}
