#ifndef HUMANOID_WBPC_JOINT_COMMAND_VALIDATOR_HPP_
#define HUMANOID_WBPC_JOINT_COMMAND_VALIDATOR_HPP_

#include <string>
#include <vector>


namespace humanoid_wbpc_controller
{

class WbpcJointCommandValidator
{

public:

  WbpcJointCommandValidator();


  bool validate(
    const std::vector<std::string>& joint_names,
    const std::vector<double>& positions,
    const std::vector<double>& velocities);


  std::string status() const;


private:

  std::vector<std::string> expected_joint_names_;

  std::string status_;

};

}

#endif
