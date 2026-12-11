#include <rclcpp/rclcpp.hpp>

#include <sensor_msgs/msg/joint_state.hpp>
#include <sensor_msgs/msg/imu.hpp>

#include <geometry_msgs/msg/point.hpp>

#include <std_msgs/msg/string.hpp>

#include <trajectory_msgs/msg/joint_trajectory.hpp>

#include <humanoid_control_msgs/msg/floating_base_state.hpp>
#include <humanoid_control_msgs/msg/contact_state.hpp>
#include <humanoid_control_msgs/msg/odom_com_state.hpp>

#include "humanoid_balance_controller/robot_state_interface.hpp"
#include "humanoid_balance_controller/lipm_model.hpp"
#include "humanoid_balance_controller/lipm_state.hpp"
#include "humanoid_balance_controller/dcm_model.hpp"
#include "humanoid_balance_controller/dcm_state.hpp"
#include "humanoid_balance_controller/dcm_error_model.hpp"
#include "humanoid_balance_controller/dcm_error_state.hpp"
#include "humanoid_balance_controller/balance_feedback_controller.hpp"
#include "humanoid_balance_controller/balance_correction_state.hpp"
#include "humanoid_balance_controller/balance_reference_generator.hpp"
#include "humanoid_balance_controller/balance_reference_state.hpp"
#include "humanoid_balance_controller/standing_balance_reference.hpp"
#include "humanoid_balance_controller/jtc_balance_adapter.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <iomanip>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>

using namespace std::chrono_literals;

namespace humanoid_balance_controller
{

class BalanceControllerNode :
    public rclcpp::Node
{
public:

    BalanceControllerNode()
    :
        Node("humanoid_balance_controller_node")
    {
        declare_parameter<bool>(
            "visual_test_enable",
            false
        );

        declare_parameter<bool>(
            "direct_jtc_enable",
            false
        );

        declare_parameter<double>(
            "dcm_reference_x",
            0.0
        );

        declare_parameter<double>(
            "dcm_reference_y",
            0.0
        );

        declare_parameter<double>(
            "visual_joint_gain",
            2.0
        );

        declare_parameter<double>(
            "max_ankle_pitch_offset",
            0.06
        );


        joint_sub_ =
            create_subscription<
                sensor_msgs::msg::JointState
            >(
                "/joint_states",
                10,

                std::bind(
                    &BalanceControllerNode::joint_callback,
                    this,
                    std::placeholders::_1
                )
            );


        imu_sub_ =
            create_subscription<
                sensor_msgs::msg::Imu
            >(
                "/pelvis_imu_broadcaster/imu",
                10,

                std::bind(
                    &BalanceControllerNode::imu_callback,
                    this,
                    std::placeholders::_1
                )
            );


        floating_base_sub_ =
            create_subscription<
                humanoid_control_msgs::msg::FloatingBaseState
            >(
                "/humanoid/state/floating_base",
                10,

                std::bind(
                    &BalanceControllerNode::floating_base_callback,
                    this,
                    std::placeholders::_1
                )
            );


        contact_sub_ =
            create_subscription<
                humanoid_control_msgs::msg::ContactState
            >(
                "/humanoid/state/contact",
                10,

                std::bind(
                    &BalanceControllerNode::contact_callback,
                    this,
                    std::placeholders::_1
                )
            );


        const auto com_odom_topic =
            declare_parameter<std::string>("com_odom_topic", "");
        if(com_odom_topic.empty())
        {
            com_sub_ = create_subscription<geometry_msgs::msg::Point>(
                "/humanoid/state/com", 10,
                std::bind(&BalanceControllerNode::com_callback, this, std::placeholders::_1));
        }
        else
        {
            com_odom_sub_ = create_subscription<humanoid_control_msgs::msg::OdomComState>(
                com_odom_topic, 10,
                std::bind(&BalanceControllerNode::com_odom_callback, this, std::placeholders::_1));
        }


        candidate_pub_ =
            create_publisher<
                trajectory_msgs::msg::JointTrajectory
            >(
                "/humanoid/control/balance/jtc_candidate",
                10
            );


        jtc_pub_ =
            create_publisher<
                trajectory_msgs::msg::JointTrajectory
            >(
                "/position_trajectory_controller/joint_trajectory",
                10
            );


        status_pub_ =
            create_publisher<
                std_msgs::msg::String
            >(
                "/humanoid/control/balance/status",
                10
            );


        timer_ =
            create_wall_timer(
                4ms,

                std::bind(
                    &BalanceControllerNode::update,
                    this
                )
            );


        RCLCPP_INFO(
            get_logger(),
            "NEW Layer 05-06 DCM/LIPM runtime started "
            "(visual_test_enable=false, direct_jtc_enable=false)"
        );
    }


private:

    static const std::vector<std::string> &
    command_joint_names()
    {
        static const std::vector<std::string> names =
        {
            "left_hip_pitch_joint",
            "left_hip_roll_joint",
            "left_hip_yaw_joint",
            "left_knee_joint",
            "left_ankle_pitch_joint",
            "left_ankle_roll_joint",

            "right_hip_pitch_joint",
            "right_hip_roll_joint",
            "right_hip_yaw_joint",
            "right_knee_joint",
            "right_ankle_pitch_joint",
            "right_ankle_roll_joint",

            "waist_yaw_joint",
            "neck_yaw_joint",
            "neck_pitch_joint",

            "right_shoulder_pitch_joint",
            "right_shoulder_roll_joint",
            "right_shoulder_yaw_joint",
            "right_elbow_joint",

            "left_shoulder_pitch_joint",
            "left_shoulder_roll_joint",
            "left_shoulder_yaw_joint",
            "left_elbow_joint"
        };

        return names;
    }


    void joint_callback(
        const sensor_msgs::msg::JointState::SharedPtr msg
    )
    {
        state_.update_joint_state(*msg);

        const std::size_t count =
            std::min(
                msg->name.size(),
                msg->position.size()
            );

        for(std::size_t i = 0; i < count; ++i)
        {
            joint_position_[msg->name[i]] =
                msg->position[i];
        }

        joint_received_ = true;
    }


    void imu_callback(
        const sensor_msgs::msg::Imu::SharedPtr msg
    )
    {
        state_.update_imu(*msg);
    }


    void floating_base_callback(
        const humanoid_control_msgs::msg::FloatingBaseState::SharedPtr msg
    )
    {
        state_.update_floating_base(*msg);

        /*
         * IMPORTANT COM-state contract:
         *
         * Do NOT use pelvis_twist_in_pelvis as COM velocity.
         *
         * DCM requires COM position and COM velocity to describe
         * the same physical point in a consistent frame:
         *
         *   xi = c + c_dot / omega0
         *
         * COM velocity comes from the fused odom COM state or
         * from the legacy COM position stream in com_callback().
         *
         * FloatingBaseState remains an input for the other
         * balance-controller state requirements only.
         */
        floating_base_received_ = true;
    }


    void contact_callback(
        const humanoid_control_msgs::msg::ContactState::SharedPtr msg
    )
    {
        state_.update_contact(*msg);

        contact_valid_ =
            msg->estimate_valid &&
            msg->left_contact &&
            msg->right_contact;
    }


    void com_odom_callback(const humanoid_control_msgs::msg::OdomComState::SharedPtr msg)
    {
        const auto & position = msg->position_odom;
        const auto & velocity = msg->velocity_odom;
        com_received_ = msg->estimate_valid && msg->header.frame_id == "odom" &&
            msg->header.stamp.sec >= 0 && msg->header.stamp.nanosec < 1000000000u &&
            std::isfinite(position.x) && std::isfinite(position.y) &&
            std::isfinite(velocity.x) && std::isfinite(velocity.y) &&
            std::isfinite(msg->height_above_support_m) && msg->height_above_support_m > 0.0;
        if(!com_received_)
        {
            return;
        }

        com_x_ = position.x;
        com_y_ = position.y;
        com_z_ = msg->height_above_support_m;
        com_velocity_x_ = velocity.x;
        com_velocity_y_ = velocity.y;
        com_odom_stamp_ = rclcpp::Time(msg->header.stamp, get_clock()->get_clock_type());
        com_odom_received_at_ = std::chrono::steady_clock::now();
    }

    void com_callback(
        const geometry_msgs::msg::Point::SharedPtr msg
    )
    {
        const double next_com_x =
            msg->x;

        const double next_com_y =
            msg->y;

        const double next_com_z =
            msg->z;

        if(!std::isfinite(next_com_x) || !std::isfinite(next_com_y) ||
            !std::isfinite(next_com_z))
        {
            com_received_ = false;
            com_history_valid_ = false;
            return;
        }

        /*
         * geometry_msgs/Point has no header, therefore use the
         * receiving node's ROS clock for the finite difference.
         *
         * This is intentionally preferable to mixing COM position
         * with pelvis velocity. Both c and c_dot now originate from
         * the SAME COM-position signal.
         */
        const double current_time_sec =
            this->get_clock()->now().seconds();

        if(com_history_valid_)
        {
            const double dt =
                current_time_sec -
                previous_com_time_sec_;

            /*
             * Reject duplicate timestamps and long discontinuities.
             *
             * The COM stream is normally much faster than 4 Hz, so
             * dt >= 0.25 s is treated as a discontinuity rather than
             * differentiated.
             */
            if(
                dt > 1.0e-4 &&
                dt < 0.25
            )
            {
                const double raw_velocity_x =
                    (
                        next_com_x -
                        previous_com_x_
                    ) /
                    dt;

                const double raw_velocity_y =
                    (
                        next_com_y -
                        previous_com_y_
                    ) /
                    dt;

                /*
                 * Small first-order filter.
                 *
                 * This primarily prevents numerical differentiation
                 * noise from entering DCM:
                 *
                 *   xi = c + c_dot / omega0
                 */
                constexpr double alpha =
                    0.25;

                com_velocity_x_ =
                    alpha *
                    raw_velocity_x +
                    (
                        1.0 -
                        alpha
                    ) *
                    com_velocity_x_;

                com_velocity_y_ =
                    alpha *
                    raw_velocity_y +
                    (
                        1.0 -
                        alpha
                    ) *
                    com_velocity_y_;
            }
            else
            {
                com_velocity_x_ =
                    0.0;

                com_velocity_y_ =
                    0.0;
            }
        }
        else
        {
            com_velocity_x_ =
                0.0;

            com_velocity_y_ =
                0.0;
        }

        com_x_ =
            next_com_x;

        com_y_ =
            next_com_y;

        com_z_ =
            next_com_z;

        previous_com_x_ =
            next_com_x;

        previous_com_y_ =
            next_com_y;

        previous_com_time_sec_ =
            current_time_sec;

        com_history_valid_ =
            true;

        com_received_ =
            true;
    }


    bool command_joints_available() const
    {
        if(!joint_received_)
        {
            return false;
        }

        for(
            const auto & name :
            command_joint_names()
        )
        {
            if(joint_position_.find(name) ==
               joint_position_.end())
            {
                return false;
            }
        }

        return true;
    }


    std::vector<double>
    current_command_positions() const
    {
        std::vector<double> q;

        q.reserve(23);

        for(
            const auto & name :
            command_joint_names()
        )
        {
            q.push_back(
                joint_position_.at(name)
            );
        }

        return q;
    }


    std::vector<double>
    baseline_command_positions() const
    {
        std::vector<double> q;

        q.reserve(23);

        for(
            const auto & name :
            command_joint_names()
        )
        {
            q.push_back(
                baseline_position_.at(name)
            );
        }

        return q;
    }


    void capture_baseline()
    {
        baseline_position_.clear();

        for(
            const auto & name :
            command_joint_names()
        )
        {
            baseline_position_[name] =
                joint_position_.at(name);
        }

        baseline_captured_ = true;

        RCLCPP_INFO(
            get_logger(),
            "Visual-test baseline captured from live 23-joint state"
        );
    }


    static double clamp_value(
        const double value,
        const double limit
    )
    {
        return
            std::max(
                -limit,
                std::min(
                    limit,
                    value
                )
            );
    }


    void publish_status(
        const double ankle_pitch_offset,
        const bool visual_enable,
        const bool direct_enable
    )
    {
        std_msgs::msg::String msg;

        std::ostringstream ss;

        ss
            << std::fixed
            << std::setprecision(6)

            << "{"
            << "\"schema\":1,"
            << "\"controller\":\"NEW_LAYER_05_06_DCM_LIPM\","
            << "\"runtime_valid\":true,"

            << "\"visual_test_enable\":"
            << (visual_enable ? "true" : "false")
            << ","

            << "\"direct_jtc_enable\":"
            << (direct_enable ? "true" : "false")
            << ","

            << "\"com\":["
            << com_x_ << ","
            << com_y_ << ","
            << com_z_
            << "],"

            << "\"com_velocity\":["
            << com_velocity_x_ << ","
            << com_velocity_y_
            << "],"
            << "\"com_velocity_source\":\""
            << (com_odom_sub_ ? "ODOM_COM_STATE" : "FINITE_DIFFERENCE_COM_POINT")
            << "\","
            << "\"omega0\":"
            << lipm_state_.omega0
            << ","

            << "\"dcm_actual\":["
            << dcm_state_.dcm_position.x()
            << ","
            << dcm_state_.dcm_position.y()
            << "],"

            << "\"dcm_reference\":["
            << dcm_error_state_.reference_dcm.x()
            << ","
            << dcm_error_state_.reference_dcm.y()
            << "],"

            << "\"dcm_error\":["
            << dcm_error_state_.error.x()
            << ","
            << dcm_error_state_.error.y()
            << "],"

            << "\"correction\":["
            << correction_state_.correction.x()
            << ","
            << correction_state_.correction.y()
            << "],"

            << "\"pelvis_reference_offset\":["
            << balance_reference_state_.pelvis_position_offset.x()
            << ","
            << balance_reference_state_.pelvis_position_offset.y()
            << ","
            << balance_reference_state_.pelvis_position_offset.z()
            << "],"

            << "\"temporary_ankle_pitch_offset\":"
            << ankle_pitch_offset

            << "}";

        msg.data = ss.str();

        status_pub_->publish(msg);
        invalid_status_published_ = false;
    }

    void publish_invalid_status(const char * reason)
    {
        if(invalid_status_published_ && ++publish_counter_ < 12)
        {
            return;
        }

        publish_counter_ = 0;
        invalid_status_published_ = true;
        std_msgs::msg::String msg;
        msg.data = std::string(
            "{\"schema\":1,\"controller\":\"NEW_LAYER_05_06_DCM_LIPM\","
            "\"runtime_valid\":false,\"correction\":[0.0,0.0],\"reason\":\"") +
            reason + "\"}";
        status_pub_->publish(msg);
    }


    void update()
    {
        const bool visual_enable =
            get_parameter(
                "visual_test_enable"
            ).as_bool();

        const bool direct_enable =
            get_parameter(
                "direct_jtc_enable"
            ).as_bool();


        const double com_age = com_odom_sub_ ? now().seconds() - com_odom_stamp_.seconds() : 0.0;
        const bool com_fresh = !com_odom_sub_ ||
            (com_odom_stamp_.nanoseconds() > 0 && com_age >= 0.0 && com_age <= 0.30 &&
            std::chrono::steady_clock::now() - com_odom_received_at_ <= 300ms);
        const bool runtime_valid =
            state_.is_valid() &&
            com_received_ &&
            com_fresh &&
            floating_base_received_ &&
            contact_valid_ &&
            command_joints_available();


        if(!runtime_valid)
        {
            publish_invalid_status(com_received_ && !com_fresh ? "STALE_COM" : "INVALID_INPUT");
            RCLCPP_WARN_THROTTLE(
                get_logger(),
                *get_clock(),
                5000,
                "NEW Layer 05-06 runtime waiting for valid "
                "joint/IMU/floating-base/contact/COM state"
            );

            return;
        }


        lipm_state_.com_position.x() =
            com_x_;

        lipm_state_.com_position.y() =
            com_y_;

        lipm_state_.com_velocity.x() =
            com_velocity_x_;

        lipm_state_.com_velocity.y() =
            com_velocity_y_;

        lipm_state_.support_point.x() =
            0.0;

        lipm_state_.support_point.y() =
            0.0;

        lipm_state_.com_height =
            (com_z_ > 0.20) ?
            com_z_ :
            0.85;


        lipm_model_.update(
            lipm_state_
        );


        dcm_state_.com_position =
            lipm_state_.com_position;

        dcm_state_.com_velocity =
            lipm_state_.com_velocity;

        dcm_state_.omega0 =
            lipm_state_.omega0;


        dcm_model_.update(
            dcm_state_
        );


        if(!dcm_state_.valid || !std::isfinite(dcm_state_.omega0) ||
            !dcm_state_.dcm_position.allFinite())
        {
            publish_invalid_status("INVALID_DCM");
            return;
        }


        dcm_error_state_.actual_dcm =
            dcm_state_.dcm_position;

        dcm_error_state_.reference_dcm.x() =
            get_parameter(
                "dcm_reference_x"
            ).as_double();

        dcm_error_state_.reference_dcm.y() =
            get_parameter(
                "dcm_reference_y"
            ).as_double();


        dcm_error_model_.update(
            dcm_error_state_
        );


        correction_state_.dcm_error =
            dcm_error_state_.error;


        balance_feedback_controller_.update(
            correction_state_
        );
        if(!correction_state_.correction.allFinite())
        {
            publish_invalid_status("INVALID_CORRECTION");
            return;
        }


        balance_reference_generator_.update(
            correction_state_,
            balance_reference_state_
        );


        if(
            visual_enable &&
            !baseline_captured_
        )
        {
            capture_baseline();
        }


        bool return_to_baseline = false;

        if(
            !visual_enable &&
            last_visual_enable_ &&
            baseline_captured_
        )
        {
            return_to_baseline = true;
        }


        std::vector<double> target;

        if(
            visual_enable ||
            return_to_baseline
        )
        {
            target =
                baseline_command_positions();
        }
        else
        {
            target =
                current_command_positions();
        }


        double ankle_pitch_offset = 0.0;

        if(visual_enable)
        {
            const double visual_gain =
                get_parameter(
                    "visual_joint_gain"
                ).as_double();

            const double max_offset =
                std::fabs(
                    get_parameter(
                        "max_ankle_pitch_offset"
                    ).as_double()
                );


            ankle_pitch_offset =
                clamp_value(
                    correction_state_.correction.x()
                    * visual_gain,
                    max_offset
                );


            /*
             * MuJoCo validation-only mapping.
             *
             * Left/right ankle pitch axes are mirrored in the
             * current ASIMOV model, so a symmetric sagittal
             * correction uses opposite numeric signs.
             *
             * This is NOT the production WBPC conversion.
             */
            target[4] -=
                ankle_pitch_offset;

            target[10] +=
                ankle_pitch_offset;
        }


        StandingBalanceReference standing_reference;

        standing_reference.joint_position =
            target;

        standing_reference.joint_velocity.assign(
            23,
            0.0
        );

        standing_reference.valid =
            true;


        auto trajectory =
            jtc_adapter_.create_command(
                standing_reference
            );


        trajectory.header.stamp =
            now();


        const bool publish_cycle =
            (++publish_counter_ >= 12);


        if(
            publish_cycle ||
            return_to_baseline
        )
        {
            publish_counter_ = 0;

            candidate_pub_->publish(
                trajectory
            );


            if(
                direct_enable &&
                (
                    visual_enable ||
                    return_to_baseline
                )
            )
            {
                jtc_pub_->publish(
                    trajectory
                );
            }


            publish_status(
                ankle_pitch_offset,
                visual_enable,
                direct_enable
            );
        }


        if(return_to_baseline)
        {
            RCLCPP_INFO(
                get_logger(),
                "Visual validation disabled: baseline return sent"
            );

            baseline_captured_ =
                false;
        }


        last_visual_enable_ =
            visual_enable;


        RCLCPP_INFO_THROTTLE(
            get_logger(),
            *get_clock(),
            5000,
            "NEW Layer 05-06 DCM/LIPM runtime VALID"
        );
    }


    RobotStateInterface state_;

    LIPMModel lipm_model_;
    LIPMState lipm_state_;

    DCMModel dcm_model_;
    DCMState dcm_state_;

    DCMErrorModel dcm_error_model_;
    DCMErrorState dcm_error_state_;

    BalanceFeedbackController
        balance_feedback_controller_;

    BalanceCorrectionState
        correction_state_;

    BalanceReferenceGenerator
        balance_reference_generator_;

    BalanceReferenceState
        balance_reference_state_;

    JTCBalanceAdapter
        jtc_adapter_;


    rclcpp::Subscription<
        sensor_msgs::msg::JointState
    >::SharedPtr joint_sub_;

    rclcpp::Subscription<
        sensor_msgs::msg::Imu
    >::SharedPtr imu_sub_;

    rclcpp::Subscription<
        humanoid_control_msgs::msg::FloatingBaseState
    >::SharedPtr floating_base_sub_;

    rclcpp::Subscription<
        humanoid_control_msgs::msg::ContactState
    >::SharedPtr contact_sub_;

    rclcpp::Subscription<
        geometry_msgs::msg::Point
    >::SharedPtr com_sub_;
    rclcpp::Subscription<humanoid_control_msgs::msg::OdomComState>::SharedPtr com_odom_sub_;
    rclcpp::Time com_odom_stamp_;
    std::chrono::steady_clock::time_point com_odom_received_at_;
    bool invalid_status_published_ {false};


    rclcpp::Publisher<
        trajectory_msgs::msg::JointTrajectory
    >::SharedPtr candidate_pub_;

    rclcpp::Publisher<
        trajectory_msgs::msg::JointTrajectory
    >::SharedPtr jtc_pub_;

    rclcpp::Publisher<
        std_msgs::msg::String
    >::SharedPtr status_pub_;


    rclcpp::TimerBase::SharedPtr timer_;


    std::unordered_map<
        std::string,
        double
    > joint_position_;

    std::unordered_map<
        std::string,
        double
    > baseline_position_;


    bool joint_received_ {false};
    bool floating_base_received_ {false};
    bool com_received_ {false};
    bool contact_valid_ {false};

    bool baseline_captured_ {false};
    bool last_visual_enable_ {false};

    int publish_counter_ {0};

    double com_x_ {0.0};
    double com_y_ {0.0};
    double com_z_ {0.85};

    /*
     * Coherent COM-state history.
     *
     * c and c_dot must refer to the same point and frame.
     */
    double com_velocity_x_ {0.0};
    double com_velocity_y_ {0.0};

    double previous_com_x_ {0.0};
    double previous_com_y_ {0.0};

    double previous_com_time_sec_ {0.0};

    bool com_history_valid_ {false};
};


}  // namespace humanoid_balance_controller


int main(
    int argc,
    char ** argv
)
{
    rclcpp::init(
        argc,
        argv
    );

    auto node =
        std::make_shared<
            humanoid_balance_controller::BalanceControllerNode
        >();

    rclcpp::spin(
        node
    );

    rclcpp::shutdown();

    return 0;
}
