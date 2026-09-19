#ifndef HUMANOID_WBPC_FOOT_POSE_TASK_HPP_
#define HUMANOID_WBPC_FOOT_POSE_TASK_HPP_

#include <vector>


namespace humanoid_wbpc_controller
{


class WbpcFootPoseTask
{

public:

  WbpcFootPoseTask();


  void set_left_reference(
    const std::vector<double> & pose);


  void set_right_reference(
    const std::vector<double> & pose);


  std::vector<double>
  left_error(
    const std::vector<double> & current);


  std::vector<double>
  right_error(
    const std::vector<double> & current);


private:

  std::vector<double>
  left_reference_;


  std::vector<double>
  right_reference_;

};


}


#endif
