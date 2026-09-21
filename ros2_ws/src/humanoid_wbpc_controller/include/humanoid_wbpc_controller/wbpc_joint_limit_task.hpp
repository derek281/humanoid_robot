#ifndef HUMANOID_WBPC_JOINT_LIMIT_TASK_HPP_
#define HUMANOID_WBPC_JOINT_LIMIT_TASK_HPP_

#include <vector>


namespace humanoid_wbpc_controller
{


class WbpcJointLimitTask
{

public:

  WbpcJointLimitTask();


  void set_limits(
    const std::vector<double> & minimum,
    const std::vector<double> & maximum);


  bool check(
    const std::vector<double> & position) const;


private:

  std::vector<double>
  minimum_limits_;


  std::vector<double>
  maximum_limits_;

};


}


#endif
