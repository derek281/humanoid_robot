#pragma once

#include <type_traits>
#include <utility>

namespace encos_driver::robot1_adapter
{

template<class...> struct dependent_false : std::false_type {};

template<typename T, typename = void> struct has_joint_names : std::false_type {};
template<typename T> struct has_joint_names<T, std::void_t<decltype(std::declval<const T &>().joint_names)>> : std::true_type {};
template<typename T, typename = void> struct has_name : std::false_type {};
template<typename T> struct has_name<T, std::void_t<decltype(std::declval<const T &>().name)>> : std::true_type {};

template<typename T, typename = void> struct has_desired_position : std::false_type {};
template<typename T> struct has_desired_position<T, std::void_t<decltype(std::declval<const T &>().desired_position)>> : std::true_type {};
template<typename T, typename = void> struct has_position : std::false_type {};
template<typename T> struct has_position<T, std::void_t<decltype(std::declval<const T &>().position)>> : std::true_type {};

template<typename T, typename = void> struct has_desired_velocity : std::false_type {};
template<typename T> struct has_desired_velocity<T, std::void_t<decltype(std::declval<const T &>().desired_velocity)>> : std::true_type {};
template<typename T, typename = void> struct has_velocity : std::false_type {};
template<typename T> struct has_velocity<T, std::void_t<decltype(std::declval<const T &>().velocity)>> : std::true_type {};

template<typename T, typename = void> struct has_kp : std::false_type {};
template<typename T> struct has_kp<T, std::void_t<decltype(std::declval<const T &>().kp)>> : std::true_type {};
template<typename T, typename = void> struct has_stiffness : std::false_type {};
template<typename T> struct has_stiffness<T, std::void_t<decltype(std::declval<const T &>().stiffness)>> : std::true_type {};

template<typename T, typename = void> struct has_kd : std::false_type {};
template<typename T> struct has_kd<T, std::void_t<decltype(std::declval<const T &>().kd)>> : std::true_type {};
template<typename T, typename = void> struct has_damping : std::false_type {};
template<typename T> struct has_damping<T, std::void_t<decltype(std::declval<const T &>().damping)>> : std::true_type {};

template<typename T, typename = void> struct has_feedforward_torque : std::false_type {};
template<typename T> struct has_feedforward_torque<T, std::void_t<decltype(std::declval<const T &>().feedforward_torque)>> : std::true_type {};
template<typename T, typename = void> struct has_feedforward_torque_nm : std::false_type {};
template<typename T> struct has_feedforward_torque_nm<T, std::void_t<decltype(std::declval<const T &>().feedforward_torque_nm)>> : std::true_type {};
template<typename T, typename = void> struct has_tau_ff : std::false_type {};
template<typename T> struct has_tau_ff<T, std::void_t<decltype(std::declval<const T &>().tau_ff)>> : std::true_type {};
template<typename T, typename = void> struct has_effort : std::false_type {};
template<typename T> struct has_effort<T, std::void_t<decltype(std::declval<const T &>().effort)>> : std::true_type {};

template<typename T, typename = void> struct has_enabled : std::false_type {};
template<typename T> struct has_enabled<T, std::void_t<decltype(std::declval<const T &>().enabled)>> : std::true_type {};

template<typename MsgT>
decltype(auto) joint_names(const MsgT & m)
{
  if constexpr (has_joint_names<MsgT>::value) return (m.joint_names);
  else if constexpr (has_name<MsgT>::value) return (m.name);
  else static_assert(dependent_false<MsgT>::value, "JointImpedanceCommand needs joint_names[] or name[]");
}

template<typename MsgT>
decltype(auto) desired_position(const MsgT & m)
{
  if constexpr (has_desired_position<MsgT>::value) return (m.desired_position);
  else if constexpr (has_position<MsgT>::value) return (m.position);
  else static_assert(dependent_false<MsgT>::value, "JointImpedanceCommand needs desired_position[] or position[]");
}

template<typename MsgT>
decltype(auto) desired_velocity(const MsgT & m)
{
  if constexpr (has_desired_velocity<MsgT>::value) return (m.desired_velocity);
  else if constexpr (has_velocity<MsgT>::value) return (m.velocity);
  else static_assert(dependent_false<MsgT>::value, "JointImpedanceCommand needs desired_velocity[] or velocity[]");
}

template<typename MsgT>
decltype(auto) kp(const MsgT & m)
{
  if constexpr (has_kp<MsgT>::value) return (m.kp);
  else if constexpr (has_stiffness<MsgT>::value) return (m.stiffness);
  else static_assert(dependent_false<MsgT>::value, "JointImpedanceCommand needs kp[] or stiffness[]");
}

template<typename MsgT>
decltype(auto) kd(const MsgT & m)
{
  if constexpr (has_kd<MsgT>::value) return (m.kd);
  else if constexpr (has_damping<MsgT>::value) return (m.damping);
  else static_assert(dependent_false<MsgT>::value, "JointImpedanceCommand needs kd[] or damping[]");
}

template<typename MsgT>
decltype(auto) feedforward_torque(const MsgT & m)
{
  if constexpr (has_feedforward_torque<MsgT>::value) return (m.feedforward_torque);
  else if constexpr (has_feedforward_torque_nm<MsgT>::value) return (m.feedforward_torque_nm);
  else if constexpr (has_tau_ff<MsgT>::value) return (m.tau_ff);
  else if constexpr (has_effort<MsgT>::value) return (m.effort);
  else static_assert(dependent_false<MsgT>::value, "JointImpedanceCommand needs feedforward_torque[], feedforward_torque_nm[], tau_ff[] or effort[]");
}

template<typename MsgT>
decltype(auto) enabled(const MsgT & m)
{
  if constexpr (has_enabled<MsgT>::value) return (m.enabled);
  else static_assert(dependent_false<MsgT>::value, "JointImpedanceCommand needs enabled[]");
}

}  // namespace encos_driver::robot1_adapter
