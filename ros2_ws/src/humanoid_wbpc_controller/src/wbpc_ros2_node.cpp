#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

#include "rclcpp/rclcpp.hpp"

#include "sensor_msgs/msg/imu.hpp"
#include "sensor_msgs/msg/joint_state.hpp"

#include "std_msgs/msg/string.hpp"

#include "trajectory_msgs/msg/joint_trajectory.hpp"

#include "humanoid_wbpc_controller/wbpc_balance_task.hpp"
#include "humanoid_wbpc_controller/wbpc_joint_state_adapter.hpp"
#include "humanoid_wbpc_controller/wbpc_jtc_interface.hpp"
#include "humanoid_wbpc_controller/wbpc_position_reference.hpp"
#include "humanoid_wbpc_controller/wbpc_standing_solver.hpp"

namespace humanoid_wbpc_controller
{

class WbpcRos2Node :
  public rclcpp::Node
{
public:
  WbpcRos2Node()
  :
    Node("humanoid_wbpc_controller_node")
  {
    /*
     * Runtime ownership.
     */
    declare_parameter<bool>(
      "runtime_enable",
      true);

    /*
     * CRITICAL:
     * Never command JTC during development/build validation.
     */
    declare_parameter<bool>(
      "direct_jtc_enable",
      false);

    declare_parameter<double>(
      "balance_timeout_sec",
      0.30);

    /*
     * Standing WBPC gains.
     */
    declare_parameter<double>(
      "balance_gain_x",
      0.45);

    declare_parameter<double>(
      "balance_gain_y",
      0.45);

    declare_parameter<double>(
      "pelvis_pitch_gain",
      0.20);

    declare_parameter<double>(
      "pelvis_roll_gain",
      0.20);

    declare_parameter<double>(
      "solver_damping",
      0.08);

    /*
     * Conservative initial bounds for MuJoCo qualification.
     */
    declare_parameter<double>(
      "max_joint_delta_rad",
      0.008);

    declare_parameter<double>(
      "max_solution_norm_rad",
      0.020);

    reference_publisher_ =
      create_publisher<
        trajectory_msgs::msg::JointTrajectory>(
          "/humanoid/control/wbpc/reference",
          10);

    /*
     * This publisher is physically connected only when the
     * direct_jtc_enable parameter is explicitly TRUE.
     */
    jtc_publisher_ =
      create_publisher<
        trajectory_msgs::msg::JointTrajectory>(
          "/position_trajectory_controller/joint_trajectory",
          10);

    status_publisher_ =
      create_publisher<
        std_msgs::msg::String>(
          "/humanoid/control/wbpc/status",
          10);

    joint_state_subscriber_ =
      create_subscription<
        sensor_msgs::msg::JointState>(
          "/joint_states",
          20,
          std::bind(
            &WbpcRos2Node::joint_state_callback,
            this,
            std::placeholders::_1));

    imu_subscriber_ =
      create_subscription<
        sensor_msgs::msg::Imu>(
          "/pelvis_imu_broadcaster/imu",
          20,
          std::bind(
            &WbpcRos2Node::imu_callback,
            this,
            std::placeholders::_1));

    /*
     * Layer 05-06 already publishes the calculated DCM/LIPM
     * correction and its runtime validity on this status topic.
     *
     * Layer 05-07 consumes the correction but does NOT perform
     * DCM/LIPM calculation itself.
     */
    balance_status_subscriber_ =
      create_subscription<
        std_msgs::msg::String>(
          "/humanoid/control/balance/status",
          20,
          std::bind(
            &WbpcRos2Node::balance_status_callback,
            this,
            std::placeholders::_1));

    /*
     * Per the project control-authority decision, ONLY the
     * joint-limit status controls software command authorization.
     *
     * E-stop, fall and thermal status are intentionally absent.
     */
    joint_limit_subscriber_ =
      create_subscription<
        std_msgs::msg::String>(
          "/humanoid/safety/joint_limit_status",
          20,
          std::bind(
            &WbpcRos2Node::joint_limit_callback,
            this,
            std::placeholders::_1));

    /*
     * 50-Hz WBPC output is sufficient for the initial integrated
     * standing qualification. ros2_control remains at its own
     * higher internal update rate.
     */
    timer_ =
      create_wall_timer(
        std::chrono::milliseconds(20),
        std::bind(
          &WbpcRos2Node::update,
          this));

    RCLCPP_INFO(
      get_logger(),
      "Layer 05-07 final standing WBPC runtime started; direct JTC output defaults OFF");
  }

private:
  static bool extract_bool(
    const std::string & text,
    const std::string & key,
    bool & value)
  {
    const std::string token =
      "\"" + key + "\":";

    auto pos =
      text.find(token);

    if(pos == std::string::npos)
    {
      return false;
    }

    pos += token.size();

    while(
      pos < text.size() &&
      std::isspace(
        static_cast<unsigned char>(
          text[pos])))
    {
      ++pos;
    }

    if(
      text.compare(
        pos,
        4,
        "true") == 0)
    {
      value = true;
      return true;
    }

    if(
      text.compare(
        pos,
        5,
        "false") == 0)
    {
      value = false;
      return true;
    }

    return false;
  }

  static bool extract_pair(
    const std::string & text,
    const std::string & key,
    double & first,
    double & second)
  {
    const std::string token =
      "\"" + key + "\":[";

    auto pos =
      text.find(token);

    if(pos == std::string::npos)
    {
      return false;
    }

    pos +=
      token.size();

    const char * begin =
      text.c_str() + pos;

    char * end = nullptr;

    first =
      std::strtod(
        begin,
        &end);

    if(end == begin)
    {
      return false;
    }

    while(
      *end != '\0' &&
      (
        *end == ' ' ||
        *end == '\t'))
    {
      ++end;
    }

    if(*end != ',')
    {
      return false;
    }

    begin =
      end + 1;

    second =
      std::strtod(
        begin,
        &end);

    if(end == begin)
    {
      return false;
    }

    return
      std::isfinite(first) &&
      std::isfinite(second);
  }

  void joint_state_callback(
    const sensor_msgs::msg::JointState::SharedPtr msg)
  {
    std::vector<double> position;
    std::vector<double> velocity;

    if(
      !joint_state_adapter_.convert(
        *msg,
        position,
        velocity))
    {
      joint_state_valid_ =
        false;

      return;
    }

    if(
      position.size() != 23 ||
      velocity.size() != 23)
    {
      joint_state_valid_ =
        false;

      return;
    }

    current_position_ =
      position;

    current_velocity_ =
      velocity;

    joint_state_valid_ =
      true;
  }

  void imu_callback(
    const sensor_msgs::msg::Imu::SharedPtr msg)
  {
    const double x =
      msg->orientation.x;

    const double y =
      msg->orientation.y;

    const double z =
      msg->orientation.z;

    const double w =
      msg->orientation.w;

    const double sinr_cosp =
      2.0 *
      (
        w * x +
        y * z);

    const double cosr_cosp =
      1.0 -
      2.0 *
      (
        x * x +
        y * y);

    pelvis_roll_ =
      std::atan2(
        sinr_cosp,
        cosr_cosp);

    const double sinp =
      2.0 *
      (
        w * y -
        z * x);

    if(
      std::abs(sinp) >= 1.0)
    {
      pelvis_pitch_ =
        std::copysign(
          1.5707963267948966,
          sinp);
    }
    else
    {
      pelvis_pitch_ =
        std::asin(
          sinp);
    }

    imu_valid_ =
      std::isfinite(pelvis_roll_) &&
      std::isfinite(pelvis_pitch_);
  }

  void balance_status_callback(
    const std_msgs::msg::String::SharedPtr msg)
  {
    bool runtime_valid =
      false;

    double correction_x =
      0.0;

    double correction_y =
      0.0;

    const bool runtime_field_ok =
      extract_bool(
        msg->data,
        "runtime_valid",
        runtime_valid);

    const bool correction_field_ok =
      extract_pair(
        msg->data,
        "correction",
        correction_x,
        correction_y);

    balance_status_received_ =
      runtime_field_ok &&
      correction_field_ok;

    if(
      !balance_status_received_)
    {
      balance_runtime_valid_ =
        false;

      return;
    }

    balance_runtime_valid_ =
      runtime_valid;

    balance_correction_x_ =
      correction_x;

    balance_correction_y_ =
      correction_y;

    balance_receive_time_ns_ =
      now().nanoseconds();
  }

  void joint_limit_callback(
    const std_msgs::msg::String::SharedPtr msg)
  {
    joint_limit_received_ =
      true;

    joint_limit_ok_ =
      (
        msg->data.find(
          "\"limit_status_name\":\"OK\"")
        !=
        std::string::npos
      ) ||
      (
        msg->data.find(
          "\"limit_status\":1")
        !=
        std::string::npos
      );
  }

  bool balance_fresh() const
  {
    if(
      !balance_status_received_ ||
      balance_receive_time_ns_ <= 0)
    {
      return false;
    }

    const double timeout =
      get_parameter(
        "balance_timeout_sec"
      ).as_double();

    const int64_t now_ns =
      now().nanoseconds();

    const double age =
      static_cast<double>(
        now_ns -
        balance_receive_time_ns_) *
      1.0e-9;

    return
      age >= 0.0 &&
      age <= timeout;
  }

  void capture_baseline()
  {
    standing_baseline_ =
      current_position_;

    baseline_pelvis_roll_ =
      pelvis_roll_;

    baseline_pelvis_pitch_ =
      pelvis_pitch_;

    baseline_captured_ =
      true;

    RCLCPP_INFO(
      get_logger(),
      "WBPC bumpless standing baseline captured from q_actual[23]");
  }

  void publish_status(
    bool controller_valid,
    bool solution_valid,
    double max_delta)
  {
    std_msgs::msg::String msg;

    std::ostringstream ss;

    ss
      << "{"
      << "\"schema\":1,"
      << "\"controller\":\"LAYER_05_07_FINAL_STANDING_WBPC\","
      << "\"runtime_enable\":"
      << (
        get_parameter(
          "runtime_enable"
        ).as_bool()
        ?
        "true"
        :
        "false"
      )
      << ","
      << "\"direct_jtc_enable\":"
      << (
        get_parameter(
          "direct_jtc_enable"
        ).as_bool()
        ?
        "true"
        :
        "false"
      )
      << ","
      << "\"controller_valid\":"
      << (
        controller_valid
        ?
        "true"
        :
        "false"
      )
      << ","
      << "\"solution_valid\":"
      << (
        solution_valid
        ?
        "true"
        :
        "false"
      )
      << ","
      << "\"balance_runtime_valid\":"
      << (
        balance_runtime_valid_
        ?
        "true"
        :
        "false"
      )
      << ","
      << "\"balance_fresh\":"
      << (
        balance_fresh()
        ?
        "true"
        :
        "false"
      )
      << ","
      << "\"joint_limit_received\":"
      << (
        joint_limit_received_
        ?
        "true"
        :
        "false"
      )
      << ","
      << "\"joint_limit_ok\":"
      << (
        joint_limit_ok_
        ?
        "true"
        :
        "false"
      )
      << ","
      << "\"baseline_captured\":"
      << (
        baseline_captured_
        ?
        "true"
        :
        "false"
      )
      << ","
      << "\"balance_correction\":["
      << balance_correction_x_
      << ","
      << balance_correction_y_
      << "],"
      << "\"pelvis_error\":["
      << (
        pelvis_roll_ -
        baseline_pelvis_roll_
      )
      << ","
      << (
        pelvis_pitch_ -
        baseline_pelvis_pitch_
      )
      << "],"
      << "\"max_joint_delta_rad\":"
      << max_delta
      << "}";

    msg.data =
      ss.str();

    status_publisher_->publish(
      msg);
  }

  void update()
  {
    const bool runtime_enable =
      get_parameter(
        "runtime_enable"
      ).as_bool();

    const bool direct_enable =
      get_parameter(
        "direct_jtc_enable"
      ).as_bool();

    if(!runtime_enable)
    {
      /*
       * Toggling runtime OFF then ON provides an explicit,
       * simple way to request a fresh bumpless baseline.
       */
      baseline_captured_ =
        false;

      publish_status(
        false,
        false,
        0.0);

      return;
    }

    const bool controller_valid =
      joint_state_valid_ &&
      imu_valid_ &&
      balance_runtime_valid_ &&
      balance_fresh();

    if(!controller_valid)
    {
      /*
       * This is controller-input validity, not global command
       * authorization. No new WBPC reference can be calculated
       * from invalid state/reference data.
       */
      publish_status(
        false,
        false,
        0.0);

      return;
    }

    if(!baseline_captured_)
    {
      capture_baseline();
    }

    /*
     * Layer 05-06 owns balance computation.
     *
     * WbpcBalanceTask is now part of the live runtime rather
     * than merely existing as an unused source file.
     */
    balance_task_.set_com_reference(
      {
        balance_correction_x_,
        balance_correction_y_,
        0.0
      });

    balance_task_.set_com_current(
      {
        0.0,
        0.0,
        0.0
      });

    const auto balance_error =
      balance_task_.compute_com_error();

    if(balance_error.size() != 3)
    {
      publish_status(
        true,
        false,
        0.0);

      return;
    }

    WbpcStandingSolverConfig config;

    config.balance_gain_x =
      get_parameter(
        "balance_gain_x"
      ).as_double();

    config.balance_gain_y =
      get_parameter(
        "balance_gain_y"
      ).as_double();

    config.pelvis_pitch_gain =
      get_parameter(
        "pelvis_pitch_gain"
      ).as_double();

    config.pelvis_roll_gain =
      get_parameter(
        "pelvis_roll_gain"
      ).as_double();

    config.damping =
      get_parameter(
        "solver_damping"
      ).as_double();

    config.max_joint_delta_rad =
      get_parameter(
        "max_joint_delta_rad"
      ).as_double();

    config.max_solution_norm_rad =
      get_parameter(
        "max_solution_norm_rad"
      ).as_double();

    standing_solver_.set_config(
      config);

    WbpcStandingTaskInput task_input;

    task_input.balance_x =
      balance_error[0];

    task_input.balance_y =
      balance_error[1];

    task_input.pelvis_pitch_error =
      pelvis_pitch_ -
      baseline_pelvis_pitch_;

    task_input.pelvis_roll_error =
      pelvis_roll_ -
      baseline_pelvis_roll_;

    std::vector<double> q_des;
    std::vector<double> dq_des;

    const bool solved =
      standing_solver_.resolve(
        standing_baseline_,
        task_input,
        q_des,
        dq_des);

    if(!solved)
    {
      publish_status(
        true,
        false,
        0.0);

      return;
    }

    /*
     * Existing Layer 05-07 reference container now becomes
     * part of the runtime validity chain.
     */
    if(
      !position_reference_.set_position(
        q_des) ||
      !position_reference_.set_velocity(
        dq_des))
    {
      publish_status(
        true,
        false,
        0.0);

      return;
    }

    trajectory_msgs::msg::JointTrajectory output;

    if(
      !jtc_interface_.create_command(
        position_reference_.position(),
        position_reference_.velocity(),
        output))
    {
      publish_status(
        true,
        false,
        0.0);

      return;
    }

    output.header.stamp =
      now();

    /*
     * Shadow/reference publication is always allowed when the
     * WBPC calculation itself is valid.
     */
    reference_publisher_->publish(
      output);

    /*
     * SOFTWARE COMMAND AUTHORIZATION:
     *
     * ONLY joint-limit status is used.
     *
     * No E-stop.
     * No fall state.
     * No thermal state.
     *
     * balance/state validity determines whether this controller
     * can calculate a new reference; it is NOT a system-wide
     * authorization interlock.
     */
    if(
      direct_enable &&
      joint_limit_received_ &&
      joint_limit_ok_)
    {
      jtc_publisher_->publish(
        output);
    }

    double max_delta =
      0.0;

    for(std::size_t i = 0;
        i < q_des.size();
        ++i)
    {
      max_delta =
        std::max(
          max_delta,
          std::abs(
            q_des[i] -
            standing_baseline_[i]));
    }

    publish_status(
      true,
      true,
      max_delta);
  }

  WbpcJointStateAdapter
    joint_state_adapter_;

  WbpcBalanceTask
    balance_task_;

  WbpcStandingSolver
    standing_solver_;

  WbpcPositionReference
    position_reference_;

  WbpcJtcInterface
    jtc_interface_;

  std::vector<double>
    current_position_;

  std::vector<double>
    current_velocity_;

  std::vector<double>
    standing_baseline_;

  bool joint_state_valid_{
    false};

  bool imu_valid_{
    false};

  bool balance_status_received_{
    false};

  bool balance_runtime_valid_{
    false};

  bool baseline_captured_{
    false};

  bool joint_limit_received_{
    false};

  bool joint_limit_ok_{
    false};

  double balance_correction_x_{
    0.0};

  double balance_correction_y_{
    0.0};

  double pelvis_roll_{
    0.0};

  double pelvis_pitch_{
    0.0};

  double baseline_pelvis_roll_{
    0.0};

  double baseline_pelvis_pitch_{
    0.0};

  int64_t balance_receive_time_ns_{
    0};

  rclcpp::Publisher<
    trajectory_msgs::msg::JointTrajectory>::SharedPtr
    reference_publisher_;

  rclcpp::Publisher<
    trajectory_msgs::msg::JointTrajectory>::SharedPtr
    jtc_publisher_;

  rclcpp::Publisher<
    std_msgs::msg::String>::SharedPtr
    status_publisher_;

  rclcpp::Subscription<
    sensor_msgs::msg::JointState>::SharedPtr
    joint_state_subscriber_;

  rclcpp::Subscription<
    sensor_msgs::msg::Imu>::SharedPtr
    imu_subscriber_;

  rclcpp::Subscription<
    std_msgs::msg::String>::SharedPtr
    balance_status_subscriber_;

  rclcpp::Subscription<
    std_msgs::msg::String>::SharedPtr
    joint_limit_subscriber_;

  rclcpp::TimerBase::SharedPtr
    timer_;
};

}

int main(
  int argc,
  char ** argv)
{
  rclcpp::init(
    argc,
    argv);

  auto node =
    std::make_shared<
      humanoid_wbpc_controller::WbpcRos2Node>();

  rclcpp::spin(
    node);

  rclcpp::shutdown();

  return 0;
}
