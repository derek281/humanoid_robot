#ifndef HUMANOID_WBPC_CONTROLLER_WBPC_STANDING_SOLVER_HPP_
#define HUMANOID_WBPC_CONTROLLER_WBPC_STANDING_SOLVER_HPP_

#include <vector>

namespace humanoid_wbpc_controller
{

struct WbpcStandingTaskInput
{
  double balance_x{0.0};
  double balance_y{0.0};

  double pelvis_pitch_error{0.0};
  double pelvis_roll_error{0.0};
};

struct WbpcStandingSolverConfig
{
  double balance_gain_x{0.45};
  double balance_gain_y{0.45};

  double pelvis_pitch_gain{0.20};
  double pelvis_roll_gain{0.20};

  double damping{0.08};

  double max_joint_delta_rad{0.008};
  double max_solution_norm_rad{0.020};
};

class WbpcStandingSolver
{
public:
  WbpcStandingSolver();

  void set_config(
    const WbpcStandingSolverConfig & config);

  bool resolve(
    const std::vector<double> & standing_baseline,
    const WbpcStandingTaskInput & input,
    std::vector<double> & q_des,
    std::vector<double> & dq_des) const;

private:
  WbpcStandingSolverConfig config_;
};

}

#endif
