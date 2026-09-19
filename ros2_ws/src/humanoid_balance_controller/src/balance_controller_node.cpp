#include <rclcpp/rclcpp.hpp>


#include <sensor_msgs/msg/joint_state.hpp>

#include <sensor_msgs/msg/imu.hpp>


#include <humanoid_control_msgs/msg/floating_base_state.hpp>

#include <humanoid_control_msgs/msg/contact_state.hpp>


#include "humanoid_balance_controller/robot_state_interface.hpp"



using namespace humanoid_balance_controller;



class BalanceControllerNode :
public rclcpp::Node
{

public:


    BalanceControllerNode()
    :
    Node(
        "humanoid_balance_controller_node"
    )
    {


        joint_sub_ =
        create_subscription
        <sensor_msgs::msg::JointState>
        (
            "/joint_states",
            10,

            std::bind(
                &BalanceControllerNode::joint_callback,
                this,
                std::placeholders::_1
            )
        );



        imu_sub_ =
        create_subscription
        <sensor_msgs::msg::Imu>
        (
            "/pelvis_imu_broadcaster/imu",
            10,

            std::bind(
                &BalanceControllerNode::imu_callback,
                this,
                std::placeholders::_1
            )
        );



        floating_base_sub_ =
        create_subscription
        <humanoid_control_msgs::msg::FloatingBaseState>
        (
            "/humanoid/state/floating_base",
            10,

            std::bind(
                &BalanceControllerNode::floating_base_callback,
                this,
                std::placeholders::_1
            )
        );



        contact_sub_ =
        create_subscription
        <humanoid_control_msgs::msg::ContactState>
        (
            "/humanoid/state/contact",
            10,

            std::bind(
                &BalanceControllerNode::contact_callback,
                this,
                std::placeholders::_1
            )
        );



        timer_ =
        create_wall_timer(
            std::chrono::milliseconds(4),

            std::bind(
                &BalanceControllerNode::update,
                this
            )
        );


    }



private:


    void joint_callback(
        const sensor_msgs::msg::JointState::SharedPtr msg
    )
    {

        state_.update_joint_state(*msg);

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

    }



    void contact_callback(
        const humanoid_control_msgs::msg::ContactState::SharedPtr msg
    )
    {

        state_.update_contact(*msg);

    }



    void update()
    {

        if(state_.is_valid())
        {

            RCLCPP_INFO_THROTTLE(
                get_logger(),
                *get_clock(),
                5000,

                "Robot state VALID"
            );

        }
        else
        {

            RCLCPP_WARN_THROTTLE(
                get_logger(),
                *get_clock(),
                5000,

                "Robot state INVALID"
            );

        }

    }



    RobotStateInterface state_;



    rclcpp::Subscription
    <sensor_msgs::msg::JointState>::SharedPtr
    joint_sub_;



    rclcpp::Subscription
    <sensor_msgs::msg::Imu>::SharedPtr
    imu_sub_;



    rclcpp::Subscription
    <humanoid_control_msgs::msg::FloatingBaseState>::SharedPtr
    floating_base_sub_;



    rclcpp::Subscription
    <humanoid_control_msgs::msg::ContactState>::SharedPtr
    contact_sub_;



    rclcpp::TimerBase::SharedPtr timer_;


};



int main(
    int argc,
    char **argv
)
{

    rclcpp::init(
        argc,
        argv
    );


    auto node =
    std::make_shared
    <BalanceControllerNode>();


    rclcpp::spin(node);


    rclcpp::shutdown();


    return 0;

}
