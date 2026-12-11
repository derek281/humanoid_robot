string PENDING=pending
string APPROVED=approved
string REJECTED=rejected
string EXPIRED=expired
string BYPASSED=bypassed
string FAILED=failed

string confirmation_id
humanoid_skill_interfaces/SkillCommand command
string state
string reason
# Display time in Unix nanoseconds. The window is enforced by a steady clock.
uint64 expires_at_ns
