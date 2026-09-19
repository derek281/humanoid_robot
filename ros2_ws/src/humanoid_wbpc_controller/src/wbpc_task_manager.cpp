#include "humanoid_wbpc_controller/wbpc_task_manager.hpp"


namespace humanoid_wbpc_controller
{


WbpcTaskManager::WbpcTaskManager()
{

  tasks_ =
  {
    {"joint_limit", 1, true},
    {"balance", 2, true},
    {"com", 3, true},
    {"foot_pose", 4, true},
    {"posture", 5, true},
    {"null_space", 6, true}
  };

}



std::vector<WbpcTask>
WbpcTaskManager::get_tasks() const
{
  return tasks_;
}



bool WbpcTaskManager::enable_task(
  const std::string & name)
{

  for(auto & task : tasks_)
  {

    if(task.name == name)
    {
      task.enabled = true;
      return true;
    }

  }

  return false;

}



bool WbpcTaskManager::disable_task(
  const std::string & name)
{

  for(auto & task : tasks_)
  {

    if(task.name == name)
    {
      task.enabled = false;
      return true;
    }

  }

  return false;

}


}
