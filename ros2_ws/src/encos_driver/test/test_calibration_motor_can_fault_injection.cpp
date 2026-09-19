#include <iostream>
#include <string>
#include <utility>
#include <vector>
#include "encos_driver/calibration_motor_can_fault_injection.hpp"
#include "encos_driver/calibration_request_validation.hpp"
#include "encos_driver/virtual_joint_by_joint_calibration_workflow.hpp"
using namespace encos_driver::calibration;
namespace {
int failures=0;
void check(bool c,const std::string&m){std::cout<<(c?"PASS: ":"FAIL: ")<<m<<'\n'; if(!c)++failures;}
ApplyCalibrationStepRequestView base(const std::string&j,const std::string&o){ApplyCalibrationStepRequestView r;r.session_id="layer09_10_33";r.joint_name=j;r.operation=o;return r;}
ApplyCalibrationStepRequestView mapr(const std::string&j,const std::string&b,std::uint16_t id=7U){auto r=base(j,"MAP");r.bus_name_known=true;r.bus_name=b;r.motor_id_known=true;r.motor_id=id;return r;}
bool dir(VirtualJointByJointCalibrationWorkflow&w,const std::string&j){auto r=base(j,"CALIBRATE_DIRECTION");r.ros_reference_deltas={0.05,0.04,-0.05};r.motor_position_deltas={0.04,0.03,-0.04};return w.apply(r).accepted;}
bool zero(VirtualJointByJointCalibrationWorkflow&w,const std::string&j){auto r=base(j,"CALIBRATE_ZERO");r.measured_motor_position_known=true;r.measured_motor_position_rad=0.25;r.desired_ros_reference_known=true;r.desired_ros_reference_rad=0.0;return w.apply(r).accepted;}
bool minv(VirtualJointByJointCalibrationWorkflow&w,const std::string&j){auto r=base(j,"CAPTURE_MINIMUM_LIMIT");r.measured_motor_position_known=true;r.measured_motor_position_rad=-0.75;return w.apply(r).accepted;}
bool maxv(VirtualJointByJointCalibrationWorkflow&w,const std::string&j){auto r=base(j,"CAPTURE_MAXIMUM_LIMIT");r.measured_motor_position_known=true;r.measured_motor_position_rad=1.25;return w.apply(r).accepted;}
bool limits(VirtualJointByJointCalibrationWorkflow&w,const std::string&j){auto r=base(j,"GENERATE_OPERATING_LIMITS");r.lower_margin_known=true;r.lower_margin_rad=0.05;r.upper_margin_known=true;r.upper_margin_rad=0.05;return w.apply(r).accepted;}
bool verify(VirtualJointByJointCalibrationWorkflow&w,const std::string&j){return w.apply(base(j,"VALIDATE")).accepted;}
}
int main(){
 std::cout<<"============================================================\n LAYER 09-10.33 — CALIBRATION MOTOR/CAN FAULT TEST\n============================================================\n";
 const std::vector<std::pair<CalibrationMotorCanFault,std::string>> faults={
  {CalibrationMotorCanFault::MOTOR_DISCONNECTED,"MOTOR_DISCONNECTED"},{CalibrationMotorCanFault::MOTOR_STUCK,"MOTOR_STUCK"},{CalibrationMotorCanFault::MOTOR_ENCODER_INVALID,"MOTOR_ENCODER_INVALID"},{CalibrationMotorCanFault::MOTOR_TIMEOUT,"MOTOR_TIMEOUT"},{CalibrationMotorCanFault::MOTOR_READ_FAILURE,"MOTOR_READ_FAILURE"},{CalibrationMotorCanFault::CAN_BUS_OFF,"CAN_BUS_OFF"},{CalibrationMotorCanFault::CAN_DROP_TX,"CAN_DROP_TX"},{CalibrationMotorCanFault::CAN_DROP_RX,"CAN_DROP_RX"},{CalibrationMotorCanFault::CAN_RESPONSE_DELAY_TIMEOUT,"CAN_RESPONSE_DELAY_TIMEOUT"},{CalibrationMotorCanFault::CAN_WRONG_ROUTE,"CAN_WRONG_ROUTE"}};
 for(const auto &f:faults){
  VirtualJointByJointCalibrationWorkflow w;
  w.inject_motor_can_fault_for_test(f.first,"left_knee_joint","virtual_can0");
  auto x=w.apply(mapr("left_knee_joint","virtual_can0"));
  check(!x.accepted && x.current_state=="NOT_MAPPED" && !x.record.bus_name.has_value() && !x.record.motor_id.has_value() && x.record.verification_state==VerificationState::NOT_VERIFIED,f.second+" rejects before mutation");
  w.clear_motor_can_fault_for_test();
  auto y=w.apply(mapr("left_knee_joint","virtual_can0"));
  check(y.accepted && y.current_state=="MAPPED",f.second+" recovers after clear");
 }
 {
  VirtualJointByJointCalibrationWorkflow w;
  w.inject_motor_can_fault_for_test(CalibrationMotorCanFault::CAN_BUS_OFF,"","virtual_can0");
  auto l=w.apply(mapr("left_knee_joint","virtual_can0"));
  auto r=w.apply(mapr("right_knee_joint","virtual_can1"));
  check(!l.accepted,"CAN_BUS_OFF rejects affected bus");
  check(r.accepted,"CAN_BUS_OFF leaves other bus usable");
 }
 {
  VirtualJointByJointCalibrationWorkflow w;
  w.inject_motor_can_fault_for_test(CalibrationMotorCanFault::MOTOR_DISCONNECTED,"left_knee_joint","virtual_can0");
  auto l=w.apply(mapr("left_knee_joint","virtual_can0"));
  auto r=w.apply(mapr("right_knee_joint","virtual_can1"));
  check(!l.accepted,"motor fault rejects target joint");
  check(r.accepted,"motor fault leaves unrelated joint usable");
 }
 {
  VirtualJointByJointCalibrationWorkflow w;
  check(w.apply(mapr("left_knee_joint","virtual_can0")).accepted,"recovery chain MAP");
  w.inject_motor_can_fault_for_test(CalibrationMotorCanFault::MOTOR_DISCONNECTED,"left_knee_joint","virtual_can0");
  auto d=base("left_knee_joint","CALIBRATE_DIRECTION");d.ros_reference_deltas={0.05,0.04,-0.05};d.motor_position_deltas={0.04,0.03,-0.04};
  auto dr=w.apply(d); check(!dr.accepted && dr.current_state=="MAPPED" && !dr.record.direction_sign.has_value(),"direction fault preserves MAPPED");
  w.clear_motor_can_fault_for_test(); check(dir(w,"left_knee_joint"),"direction recovery");
  w.inject_motor_can_fault_for_test(CalibrationMotorCanFault::MOTOR_ENCODER_INVALID,"left_knee_joint","virtual_can0");
  auto z=base("left_knee_joint","CALIBRATE_ZERO");z.measured_motor_position_known=true;z.measured_motor_position_rad=0.25;z.desired_ros_reference_known=true;z.desired_ros_reference_rad=0.0;
  auto zr=w.apply(z); check(!zr.accepted && zr.current_state=="DIRECTION_CALIBRATED" && !zr.record.zero_offset.has_value(),"encoder fault cannot fabricate zero");
  w.clear_motor_can_fault_for_test(); check(zero(w,"left_knee_joint"),"zero recovery");
  w.inject_motor_can_fault_for_test(CalibrationMotorCanFault::CAN_DROP_RX,"","virtual_can0");
  auto mn=base("left_knee_joint","CAPTURE_MINIMUM_LIMIT");mn.measured_motor_position_known=true;mn.measured_motor_position_rad=-0.75;auto mnr=w.apply(mn);check(!mnr.accepted && !mnr.record.mechanical_min.has_value(),"DROP_RX cannot fabricate minimum");
  w.clear_motor_can_fault_for_test(); check(minv(w,"left_knee_joint"),"minimum recovery");
  w.inject_motor_can_fault_for_test(CalibrationMotorCanFault::MOTOR_READ_FAILURE,"left_knee_joint","virtual_can0");
  auto mx=base("left_knee_joint","CAPTURE_MAXIMUM_LIMIT");mx.measured_motor_position_known=true;mx.measured_motor_position_rad=1.25;auto mxr=w.apply(mx);check(!mxr.accepted && !mxr.record.mechanical_max.has_value(),"read failure cannot fabricate maximum");
  w.clear_motor_can_fault_for_test(); check(maxv(w,"left_knee_joint"),"maximum recovery");
  w.inject_motor_can_fault_for_test(CalibrationMotorCanFault::CAN_RESPONSE_DELAY_TIMEOUT,"","virtual_can0");
  auto li=base("left_knee_joint","GENERATE_OPERATING_LIMITS");li.lower_margin_known=true;li.lower_margin_rad=0.05;li.upper_margin_known=true;li.upper_margin_rad=0.05;auto lir=w.apply(li);check(!lir.accepted && lir.current_state=="MAX_LIMIT_CALIBRATED" && lir.record.validation_state==ValidationState::NOT_VALIDATED,"timeout cannot create VALID");
  w.clear_motor_can_fault_for_test(); check(limits(w,"left_knee_joint"),"operating-limit recovery");
  w.inject_motor_can_fault_for_test(CalibrationMotorCanFault::CAN_DROP_TX,"","virtual_can0");
  auto vr=w.apply(base("left_knee_joint","VALIDATE"));check(!vr.accepted && vr.current_state=="VALIDATED" && vr.record.verification_state==VerificationState::NOT_VERIFIED,"DROP_TX cannot create VERIFIED");
  w.clear_motor_can_fault_for_test(); check(verify(w,"left_knee_joint"),"verification recovery");
  const auto *rec=w.record("left_knee_joint");check(rec && rec->calibration_state==CalibrationState::VERIFIED && rec->verification_state==VerificationState::VIRTUAL_VERIFIED && !VirtualJointByJointCalibrationWorkflow::hardware_verified(*rec),"recovered record VERIFIED/VIRTUAL_VERIFIED/hardware=false");
 }
 std::cout<<"============================================================\n";
 if(failures){std::cout<<" LAYER 09-10.33 CALIBRATION MOTOR/CAN FAULT INJECTION: FAIL\n FAILURE_COUNT="<<failures<<"\n============================================================\n";return 1;}
 std::cout<<" LAYER 09-10.33 CALIBRATION MOTOR/CAN FAULT INJECTION: PASS\n============================================================\n";return 0;
}
