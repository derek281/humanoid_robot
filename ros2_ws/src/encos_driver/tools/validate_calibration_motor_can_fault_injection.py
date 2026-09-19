#!/usr/bin/env python3
from pathlib import Path
import sys,yaml
EXPECTED=['MOTOR_DISCONNECTED','MOTOR_STUCK','MOTOR_ENCODER_INVALID','MOTOR_TIMEOUT','MOTOR_READ_FAILURE','CAN_BUS_OFF','CAN_DROP_TX','CAN_DROP_RX','CAN_RESPONSE_DELAY_TIMEOUT','CAN_WRONG_ROUTE']
def main():
 d=yaml.safe_load(Path(sys.argv[1]).read_text(encoding='utf-8'));fails=[]
 def c(x,m): print(('PASS: ' if x else 'FAIL: ')+m); fails.append(m) if not x else None
 c(d.get('schema_version')==1,'schema_version == 1');c(d.get('layer')=='09-10.33','layer identifier correct');c(d.get('mode')=='software_only','mode=software_only')
 s=d['scope'];c(s['fault_domain']==['MOTOR','CAN'],'scope is motor/CAN only');c(s['calibration_data_faults_in_this_layer'] is False,'data faults excluded');c(s['calibration_data_fault_layer']=='09-10.34','data faults deferred to 09-10.34')
 x=d['fault_injection_surface'];c(x['test_only'] is True,'fault surface test-only')
 for k in ('ros_service_created','ros_topic_created','dashboard_api_created','authorization_input_created'):c(x[k] is False,k+'=false')
 c(d['workflow_faults']==EXPECTED,'workflow fault matrix exact')
 b=d['fault_behavior'];c(b['operation_rejected'] is True,'faulted operation rejected');c(b['record_mutation_on_rejection'] is False,'no record mutation on rejection');c(b['fabricated_values_allowed'] is False,'no fabricated values');c(b['accidental_verified_state_allowed'] is False,'no accidental VERIFIED')
 r=d['recovery'];c(r['clear_fault_supported'] is True,'fault clear supported');c(r['retry_after_clear_required'] is True,'retry after clear required')
 iso=d['isolation'];c(iso['motor_fault_affects_only_target_joint'] is True,'motor fault joint-scoped');c(iso['can_fault_affects_only_target_bus'] is True,'CAN fault bus-scoped')
 a=d['authorization_policy'];c(a['policy']=='JOINT_LIMIT_ONLY','JOINT_LIMIT_ONLY');c(a['only_authorization_input']==['joint_limit_ok'],'joint_limit_ok only authorization input');c(a['fault_injection_used_as_authorization_input'] is False,'fault injection not authorization input')
 for k in ('estop_used_as_software_authorization','fall_used_as_software_authorization','thermal_used_as_software_authorization'):c(a[k] is False,k+'=false')
 q=d['command_policy']
 for k in ('direct_motor_command','direct_encos_command','direct_joint_trajectory_publish','live_public_action_goal_sent','live_internal_jtc_goal_sent'):c(q[k] is False,k+'=false')
 c(d['hardware_policy']['hardware_verification_claimed'] is False,'hardware verification not claimed');c(d['next_layer']['id']=='09-10.34','next layer=09-10.34')
 print('============================================================');print(' LAYER 09-10.33 MOTOR/CAN FAULT CONTRACT: '+('FAIL' if fails else 'PASS'));print('============================================================');return 1 if fails else 0
if __name__=='__main__': raise SystemExit(main())
