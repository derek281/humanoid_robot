# Launch files

This directory contains launch files for Layer 03 state-processing nodes.

The future `state_aggregator.launch.py` file will launch exactly one
`humanoid_state_aggregator` node and load its runtime parameter file.

It must not launch Layer 05 standing, balance, or walking components.
