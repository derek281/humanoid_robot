#include "humanoid_speaker/pcm_processor.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <stdexcept>

namespace humanoid_speaker
{

PcmProcessResult PcmProcessor::process_s16_le(
  std::vector<uint8_t> & data,
  double gain,
  bool muted)
{
  if (gain < 0.0 || gain > 1.0) {
    throw std::invalid_argument(
            "PCM gain must be in range 0.0 ... 1.0");
  }

  if ((data.size() % 2U) != 0U) {
    throw std::invalid_argument(
            "S16_LE payload must contain an even number of bytes");
  }

  PcmProcessResult result;

  result.samples_processed =
    static_cast<uint32_t>(data.size() / 2U);


  /*
   * Mute is applied after validation but before backend output.
   *
   * We retain the frame timing and payload size, but replace every
   * PCM sample with zero.
   */
  if (muted) {
    std::fill(
      data.begin(),
      data.end(),
      static_cast<uint8_t>(0));

    result.peak_abs = 0;
    result.rms = 0.0;

    return result;
  }


  double sum_squares = 0.0;
  int32_t peak_abs = 0;


  for (std::size_t i = 0; i < data.size(); i += 2U) {

    /*
     * Decode signed 16-bit little-endian PCM.
     */
    const uint16_t raw =
      static_cast<uint16_t>(data[i]) |
      static_cast<uint16_t>(
        static_cast<uint16_t>(data[i + 1U]) << 8U);

    const int16_t input_sample =
      static_cast<int16_t>(raw);


    /*
     * Apply software gain.
     */
    const double scaled =
      static_cast<double>(input_sample) * gain;

    long rounded =
      std::lround(scaled);


    /*
     * Clamp defensively even though gain is limited to <= 1.0.
     */
    rounded =
      std::clamp<long>(
      rounded,
      -32768L,
      32767L);


    const int16_t output_sample =
      static_cast<int16_t>(rounded);

    const uint16_t output_raw =
      static_cast<uint16_t>(output_sample);


    /*
     * Encode back to S16_LE.
     */
    data[i] =
      static_cast<uint8_t>(
      output_raw & 0x00FFU);

    data[i + 1U] =
      static_cast<uint8_t>(
      (output_raw >> 8U) & 0x00FFU);


    /*
     * Statistics are computed from the processed PCM.
     */
    const int32_t sample_i32 =
      static_cast<int32_t>(output_sample);

    const int32_t abs_value =
      sample_i32 == -32768 ?
      32768 :
      std::abs(sample_i32);

    peak_abs =
      std::max(
      peak_abs,
      abs_value);

    const double sample_double =
      static_cast<double>(output_sample);

    sum_squares +=
      sample_double * sample_double;
  }


  result.peak_abs =
    peak_abs;


  if (result.samples_processed > 0U) {
    result.rms =
      std::sqrt(
      sum_squares /
      static_cast<double>(
        result.samples_processed));
  }

  return result;
}

}  // namespace humanoid_speaker
