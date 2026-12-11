# Lifecycle states as observed by task memory.
string PROPOSED=proposed
string CONFIRMED=confirmed
string RUNNING=running
string SUCCEEDED=succeeded
string FAILED=failed
string REJECTED=rejected
string CANCELED=canceled

humanoid_skill_interfaces/SkillCommand command
string state
string reason

# Unix wall-clock times in nanoseconds. Camera acquisition time is in command.
uint64 created_at_ns
uint64 updated_at_ns
