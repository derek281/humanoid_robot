# Launch files

This directory contains launch files for Layer 03 state-processing nodes.

[`humanoid_state_aggregator.launch.py`](humanoid_state_aggregator.launch.py) launches one
`humanoid_state_aggregator` node and loads its runtime parameter file. It
accepts `config_file`, `log_level`, and `use_sim_time`. Set `use_sim_time:=true`
when the sources use the simulator clock. The default uses the system clock.

Standing, balance, and walking use their own launch files.
