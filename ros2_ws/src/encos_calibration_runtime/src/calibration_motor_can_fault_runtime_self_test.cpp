#include <chrono>
#include <future>
#include <iostream>
#include <memory>
#include <string>
#include <thread>
#include "rclcpp/rclcpp.hpp"
#include "encos_calibration_msgs/srv/apply_calibration_step.hpp"
#include "encos_calibration_msgs/srv/end_calibration_session.hpp"
#include "encos_calibration_msgs/srv/get_calibration_database.hpp"
#include "encos_calibration_msgs/srv/start_calibration_session.hpp"
#include "encos_calibration_runtime/calibration_runtime_node.hpp"
#include "encos_driver/calibration_motor_can_fault_injection.hpp"
using namespace std::chrono_literals;
using encos_driver::calibration::CalibrationMotorCanFault;
namespace {int failures=0;void check(bool c,const std::string&m){std::cout<<(c?"PASS: ":"FAIL: ")<<m<<'\n';if(!c)++failures;}template<class F>bool ready(F&f){return f.wait_for(2s)==std::future_status::ready;}}
int main(int argc,char**argv){
 rclcpp::init(argc,argv);
 auto runtime=std::make_shared<encos_calibration_runtime::CalibrationRuntimeNode>();
 auto node=std::make_shared<rclcpp::Node>("layer09_10_33_runtime_fault_test_client");
 runtime->initialize_action_client(runtime);
 rclcpp::executors::MultiThreadedExecutor ex;ex.add_node(runtime);ex.add_node(node);std::thread th([&](){ex.spin();});
 using Start=encos_calibration_msgs::srv::StartCalibrationSession;using Step=encos_calibration_msgs::srv::ApplyCalibrationStep;using DB=encos_calibration_msgs::srv::GetCalibrationDatabase;using End=encos_calibration_msgs::srv::EndCalibrationSession;
 auto sc=node->create_client<Start>("/humanoid/calibration/session/start");auto pc=node->create_client<Step>("/humanoid/calibration/apply_step");auto dc=node->create_client<DB>("/humanoid/calibration/get_database");auto ec=node->create_client<End>("/humanoid/calibration/session/end");
 check(sc->wait_for_service(2s),"start service");check(pc->wait_for_service(2s),"apply service");check(dc->wait_for_service(2s),"database service");check(ec->wait_for_service(2s),"end service");
 auto sr=std::make_shared<Start::Request>();sr->requested_mode="VIRTUAL";sr->requested_joint="";auto sf=sc->async_send_request(sr);check(ready(sf),"session response");std::string sid;if(sf.valid()&&sf.wait_for(0ms)==std::future_status::ready){auto x=sf.get();check(x->success,"unbound VIRTUAL session accepted");sid=x->session_id;}
 auto send=[&](std::shared_ptr<Step::Request> r){auto f=pc->async_send_request(r);if(!ready(f)){++failures;return std::shared_ptr<Step::Response>();}return f.get();};
 auto map=[&](const std::string&j,const std::string&b){auto r=std::make_shared<Step::Request>();r->session_id=sid;r->operation="MAP";r->joint_name=j;r->bus_name_known=true;r->bus_name=b;r->motor_id_known=true;r->motor_id=7U;return r;};
 runtime->inject_virtual_calibration_fault_for_test(CalibrationMotorCanFault::CAN_BUS_OFF,"","virtual_can0");
 auto a=send(map("left_knee_joint","virtual_can0"));check(a&&!a->accepted&&a->current_state=="NOT_MAPPED","BUS_OFF rejects left without mutation");
 auto b=send(map("right_knee_joint","virtual_can1"));check(b&&b->accepted,"other CAN bus remains usable");
 runtime->clear_virtual_calibration_fault_for_test();a=send(map("left_knee_joint","virtual_can0"));check(a&&a->accepted&&a->current_state=="MAPPED","left MAP recovers");
 runtime->inject_virtual_calibration_fault_for_test(CalibrationMotorCanFault::MOTOR_DISCONNECTED,"left_knee_joint","virtual_can0");
 auto d=std::make_shared<Step::Request>();d->session_id=sid;d->operation="CALIBRATE_DIRECTION";d->joint_name="left_knee_joint";d->ros_reference_deltas={0.05,0.04,-0.05};d->motor_position_deltas={0.04,0.03,-0.04};auto dr=send(d);check(dr&&!dr->accepted&&dr->current_state=="MAPPED"&&!dr->joint_record.direction_sign_known,"motor disconnect preserves MAPPED");
 runtime->clear_virtual_calibration_fault_for_test();dr=send(d);check(dr&&dr->accepted&&dr->current_state=="DIRECTION_CALIBRATED","direction recovers");
 runtime->inject_virtual_calibration_fault_for_test(CalibrationMotorCanFault::MOTOR_ENCODER_INVALID,"left_knee_joint","virtual_can0");
 auto z=std::make_shared<Step::Request>();z->session_id=sid;z->operation="CALIBRATE_ZERO";z->joint_name="left_knee_joint";z->measured_motor_position_known=true;z->measured_motor_position_rad=0.25;z->desired_ros_reference_known=true;z->desired_ros_reference_rad=0.0;auto zr=send(z);check(zr&&!zr->accepted&&!zr->joint_record.zero_offset_known,"encoder invalid cannot fabricate zero");
 runtime->clear_virtual_calibration_fault_for_test();zr=send(z);check(zr&&zr->accepted&&zr->current_state=="ZERO_CALIBRATED","zero recovers");
 runtime->inject_virtual_calibration_fault_for_test(CalibrationMotorCanFault::CAN_DROP_RX,"","virtual_can0");
 auto mn=std::make_shared<Step::Request>();mn->session_id=sid;mn->operation="CAPTURE_MINIMUM_LIMIT";mn->joint_name="left_knee_joint";mn->measured_motor_position_known=true;mn->measured_motor_position_rad=-0.75;auto mnr=send(mn);check(mnr&&!mnr->accepted&&!mnr->joint_record.mechanical_min_known,"DROP_RX cannot fabricate minimum");
 runtime->clear_virtual_calibration_fault_for_test();mnr=send(mn);check(mnr&&mnr->accepted,"minimum recovers");
 runtime->inject_virtual_calibration_fault_for_test(CalibrationMotorCanFault::MOTOR_READ_FAILURE,"left_knee_joint","virtual_can0");
 auto mx=std::make_shared<Step::Request>();mx->session_id=sid;mx->operation="CAPTURE_MAXIMUM_LIMIT";mx->joint_name="left_knee_joint";mx->measured_motor_position_known=true;mx->measured_motor_position_rad=1.25;auto mxr=send(mx);check(mxr&&!mxr->accepted&&!mxr->joint_record.mechanical_max_known,"read failure cannot fabricate maximum");
 runtime->clear_virtual_calibration_fault_for_test();mxr=send(mx);check(mxr&&mxr->accepted,"maximum recovers");
 runtime->inject_virtual_calibration_fault_for_test(CalibrationMotorCanFault::MOTOR_TIMEOUT,"left_knee_joint","virtual_can0");
 auto li=std::make_shared<Step::Request>();li->session_id=sid;li->operation="GENERATE_OPERATING_LIMITS";li->joint_name="left_knee_joint";li->lower_margin_known=true;li->lower_margin_rad=0.05;li->upper_margin_known=true;li->upper_margin_rad=0.05;auto lir=send(li);check(lir&&!lir->accepted&&lir->joint_record.validation_state=="NOT_VALIDATED","timeout cannot create VALID");
 runtime->clear_virtual_calibration_fault_for_test();lir=send(li);check(lir&&lir->accepted&&lir->current_state=="VALIDATED","operating limits recover");
 runtime->inject_virtual_calibration_fault_for_test(CalibrationMotorCanFault::CAN_DROP_TX,"","virtual_can0");
 auto v=std::make_shared<Step::Request>();v->session_id=sid;v->operation="VALIDATE";v->joint_name="left_knee_joint";auto vr=send(v);check(vr&&!vr->accepted&&vr->current_state=="VALIDATED"&&vr->joint_record.verification_state=="NOT_VERIFIED"&&!vr->joint_record.hardware_verified,"DROP_TX cannot create VERIFIED/HARDWARE_VERIFIED");
 runtime->clear_virtual_calibration_fault_for_test();vr=send(v);check(vr&&vr->accepted&&vr->current_state=="VERIFIED"&&vr->joint_record.verification_state=="VIRTUAL_VERIFIED"&&!vr->joint_record.hardware_verified,"verification recovers as virtual only");
 auto dbq=std::make_shared<DB::Request>();auto dbf=dc->async_send_request(dbq);check(ready(dbf),"database response");if(dbf.valid()&&dbf.wait_for(0ms)==std::future_status::ready){auto db=dbf.get();check(db->success,"database success");check(db->database.error_joint_count==0U,"no ERROR records fabricated");check(db->database.verified_joint_count==1U,"only left knee verified");check(!db->database.hardware_verified,"database hardware_verified=false");}
 auto er=std::make_shared<End::Request>();er->session_id=sid;er->save_before_close=false;auto ef=ec->async_send_request(er);check(ready(ef),"end response");if(ef.valid()&&ef.wait_for(0ms)==std::future_status::ready)check(ef.get()->success,"session closes cleanly");
 ex.cancel();if(th.joinable())th.join();
 std::cout<<"============================================================\n";if(failures){std::cout<<" LAYER 09-10.33 RUNTIME MOTOR/CAN FAULT INJECTION: FAIL\n FAILURE_COUNT="<<failures<<"\n============================================================\n";rclcpp::shutdown();return 1;}std::cout<<" LAYER 09-10.33 RUNTIME MOTOR/CAN FAULT INJECTION: PASS\n============================================================\n";rclcpp::shutdown();return 0;
}
