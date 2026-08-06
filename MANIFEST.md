# Bundle Manifest

## ROS 2 package

```text
ros2_ws/src/humanoid_state_processing/
├── package.xml
├── setup.py
├── setup.cfg
├── resource/humanoid_state_processing
├── humanoid_state_processing/
│   ├── __init__.py
│   ├── humanoid_state_to_joint_state.py
│   ├── test_humanoid_state_to_joint_state.py
│   ├── test_asimov_validated_tf_pipeline.py
│   └── validate_asimov_live_tf_pipeline.py
├── launch/
│   ├── humanoid_state_to_joint_state.launch.py
│   └── asimov_validated_tf_pipeline.launch.py
├── tools/
│   └── finalize_layer_03_02_tf.py
└── evidence/layer_03_02/
    └── LAYER_03_02_TF_ACCEPTED
```

## Supporting interface snapshots

```text
supporting_contract_snapshot/
├── HumanoidState.msg
└── asimov_urdf_joint_frame_contract.json
```

## Architecture image

```text
architecture/layer_03_humanoid_state_architecture.png
```
