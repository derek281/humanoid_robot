#ifndef HUMANOID_SPEAKER__PCM_PROCESSOR_HPP_
#define HUMANOID_SPEAKER__PCM_PROCESSOR_HPP_

#include <cstdint>
#include <vector>

namespace humanoid_speaker
{

struct PcmProcessResult
{
  uint32_t samples_processed{0};
  int32_t peak_abs{0};
  double rms{0.0};
};


class PcmProcessor
{
public:
  static PcmProcessResult process_s16_le(
    std::vector<uint8_t> & data,
    double gain,
    bool muted);
};

}  // namespace humanoid_speaker

#endif  // HUMANOID_SPEAKER__PCM_PROCESSOR_HPP_
