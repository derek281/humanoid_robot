#include "humanoid_wbpc_controller/wbpc_standing_solver.hpp"

#include <algorithm>
#include <cmath>

#include <Eigen/Dense>

namespace humanoid_wbpc_controller
{

WbpcStandingSolver::WbpcStandingSolver()
{
}

void WbpcStandingSolver::set_config(
  const WbpcStandingSolverConfig & config)
{
  config_ = config;
}

bool WbpcStandingSolver::resolve(
  const std::vector<double> & standing_baseline,
  const WbpcStandingTaskInput & input,
  std::vector<double> & q_des,
  std::vector<double> & dq_des) const
{
  constexpr int kJointCount = 23;
  constexpr int kTaskCount = 4;

  if(standing_baseline.size() != kJointCount)
  {
    return false;
  }

  if(
    !std::isfinite(input.balance_x) ||
    !std::isfinite(input.balance_y) ||
    !std::isfinite(input.pelvis_pitch_error) ||
    !std::isfinite(input.pelvis_roll_error))
  {
    return false;
  }

  if(
    config_.damping <= 0.0 ||
    config_.max_joint_delta_rad <= 0.0 ||
    config_.max_solution_norm_rad <= 0.0)
  {
    return false;
  }

  /*
   * Canonical command-joint order:
   *
   *  0 left_hip_yaw
   *  1 left_hip_roll
   *  2 left_hip_pitch
   *  3 left_knee
   *  4 left_ankle_pitch
   *  5 left_ankle_roll
   *
   *  6 right_hip_yaw
   *  7 right_hip_roll
   *  8 right_hip_pitch
   *  9 right_knee
   * 10 right_ankle_pitch
   * 11 right_ankle_roll
   *
   * 12 waist_yaw
   *
   * 13 left_shoulder_pitch
   * 14 left_shoulder_roll
   * 15 left_shoulder_yaw
   * 16 left_elbow
   *
   * 17 right_shoulder_pitch
   * 18 right_shoulder_roll
   * 19 right_shoulder_yaw
   * 20 right_elbow
   *
   * 21 neck_yaw
   * 22 neck_pitch
   *
   * The standing solver modifies only lower-body balance
   * coordinates. All other joints remain at the captured
   * standing posture.
   */

  Eigen::Matrix<double, kTaskCount, kJointCount> J;
  J.setZero();

  /*
   * Task 0:
   * sagittal COM/DCM correction.
   *
   * This distributes correction across hip, knee and ankle
   * instead of the previous ankle-only visual test.
   */
  J(0, 2)  = -0.35;
  J(0, 3)  =  0.15;
  J(0, 4)  = -1.00;

  J(0, 8)  =  0.35;
  J(0, 9)  = -0.15;
  J(0, 10) =  1.00;

  /*
   * Task 1:
   * lateral COM/DCM correction.
   *
   * Q03 isolated-task identification showed that sharing
   * hip-roll coordinates with the pelvis-roll task produces
   * opposing hip corrections in the DLS solution.
   *
   * Final fixed-feet allocation:
   * lateral DCM -> ankle-roll coordinates only.
   */
  J(1, 1)  =  0.00;
  J(1, 5)  =  1.00;

  J(1, 7)  =  0.00;
  J(1, 11) = -1.00;

  /*
   * Task 2:
   * pelvis pitch stabilization.
   */
  J(2, 2)  = -0.80;
  J(2, 4)  =  0.25;

  J(2, 8)  =  0.80;
  J(2, 10) = -0.25;

  /*
   * Task 3:
   * pelvis roll stabilization.
   *
   * Q03 isolated-task identification showed that sharing
   * ankle-roll coordinates with the lateral DCM task couples
   * the two objectives through the DLS solution.
   *
   * Final fixed-feet allocation:
   * pelvis roll -> hip-roll coordinates only.
   */
  J(3, 1)  = -0.80;
  J(3, 5)  =  0.00;

  J(3, 7)  =  0.80;
  J(3, 11) =  0.00;

  Eigen::Matrix<double, kTaskCount, 1> task_command;

  task_command <<
    config_.balance_gain_x *
      input.balance_x,

    config_.balance_gain_y *
      input.balance_y,

    -config_.pelvis_pitch_gain *
      input.pelvis_pitch_error,

    -config_.pelvis_roll_gain *
      input.pelvis_roll_error;

  const double lambda2 =
    config_.damping *
    config_.damping;

  Eigen::Matrix<double, kTaskCount, kTaskCount> regularized =
    J * J.transpose();

  regularized +=
    lambda2 *
    Eigen::Matrix<double, kTaskCount, kTaskCount>::Identity();

  Eigen::Matrix<double, kJointCount, 1> delta_q =
    J.transpose() *
    regularized.ldlt().solve(
      task_command);

  if(!delta_q.allFinite())
  {
    return false;
  }

  /*
   * Per-joint position-increment bound.
   */
  for(int i = 0; i < kJointCount; ++i)
  {
    delta_q(i) =
      std::clamp(
        delta_q(i),
        -config_.max_joint_delta_rad,
        config_.max_joint_delta_rad);
  }

  /*
   * Whole-solution bound.
   */
  const double norm =
    delta_q.norm();

  if(
    norm >
    config_.max_solution_norm_rad &&
    norm > 1.0e-12)
  {
    delta_q *=
      config_.max_solution_norm_rad /
      norm;
  }

  q_des =
    standing_baseline;

  dq_des.assign(
    kJointCount,
    0.0);

  for(int i = 0; i < kJointCount; ++i)
  {
    q_des[i] +=
      delta_q(i);

    if(!std::isfinite(q_des[i]))
    {
      return false;
    }
  }

  return true;
}

}
