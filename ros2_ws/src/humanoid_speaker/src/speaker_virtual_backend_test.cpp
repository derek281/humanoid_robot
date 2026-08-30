#include "humanoid_speaker/virtual_speaker_backend.hpp"

#include <cmath>
#include <cstdint>
#include <iostream>
#include <numbers>
#include <string>
#include <vector>

namespace
{

bool check(
  bool condition,
  const std::string & description)
{
  if (condition) {
    std::cout
      << "[PASS] "
      << description
      << '\n';

    return true;
  }

  std::cerr
    << "[FAIL] "
    << description
    << '\n';

  return false;
}

void encode_s16_le(
  std::vector<uint8_t> & data,
  std::size_t sample_index,
  int16_t sample)
{
  const uint16_t encoded =
    static_cast<uint16_t>(
    sample);

  const std::size_t offset =
    sample_index * 2U;

  data[offset] =
    static_cast<uint8_t>(
    encoded & 0xFFU);

  data[offset + 1U] =
    static_cast<uint8_t>(
    (encoded >> 8U) & 0xFFU);
}

}  // namespace

int main()
{
  using humanoid_speaker::SpeakerBackendConfig;
  using humanoid_speaker::SpeakerWriteStatus;
  using humanoid_speaker::VirtualSpeakerBackend;

  bool all_ok = true;

  VirtualSpeakerBackend backend;

  SpeakerBackendConfig config;

  config.sample_rate = 16000U;

  config.channels = 1U;

  config.samples_per_channel = 320U;

  config.encoding =
    "S16_LE";

  config.device =
    "virtual:speaker0";

  std::string message;

  all_ok &= check(
    backend.configure(
      config,
      message),
    "virtual backend accepts canonical configuration");

  all_ok &= check(
    backend.backend_name() ==
    "virtual",
    "backend_name is virtual");

  all_ok &= check(
    backend.device_name() ==
    "virtual:speaker0",
    "device_name is virtual:speaker0");

  all_ok &= check(
    backend.open(
      message),
    "virtual device opens");

  all_ok &= check(
    backend.is_open(),
    "virtual device reports open");

  all_ok &= check(
    backend.healthy(),
    "virtual device reports healthy");

  //
  // ----------------------------------------------------------
  // Generate one canonical 440 Hz sine-wave frame
  // ----------------------------------------------------------
  //

  constexpr double pi =
    3.14159265358979323846;

  constexpr double frequency_hz =
    440.0;

  constexpr double amplitude =
    8192.0;

  std::vector<uint8_t> pcm(
    640U,
    0U);

  for (
    std::size_t i = 0U;
    i < 320U;
    ++i)
  {
    const double angle =
      2.0 *
      pi *
      frequency_hz *
      static_cast<double>(i) /
      16000.0;

    const int16_t sample =
      static_cast<int16_t>(
      std::lround(
        amplitude *
        std::sin(angle)));

    encode_s16_le(
      pcm,
      i,
      sample);
  }

  const auto result =
    backend.write(
      pcm.data(),
      pcm.size());

  all_ok &= check(
    result.status ==
    SpeakerWriteStatus::OK,
    "virtual write returns OK");

  all_ok &= check(
    result.success(),
    "virtual write success helper returns true");

  all_ok &= check(
    result.bytes_consumed ==
    640U,
    "virtual backend consumes 640 bytes");

  all_ok &= check(
    backend.write_count() ==
    1U,
    "virtual write count increments");

  all_ok &= check(
    backend.bytes_written() ==
    640U,
    "virtual byte count increments");

  const int32_t peak =
    backend.last_peak_abs();

  all_ok &= check(
    peak >= 8100 &&
    peak <= 8200,
    "virtual analyzer detects expected sine peak");

  const double rms =
    backend.last_rms();

  all_ok &= check(
    rms >= 5600.0 &&
    rms <= 6000.0,
    "virtual analyzer detects expected sine RMS");

  const double estimated_frequency =
    backend.last_frequency_hz();

  std::cout
    << "Measured peak: "
    << peak
    << '\n';

  std::cout
    << "Measured RMS: "
    << rms
    << '\n';

  std::cout
    << "Estimated frequency: "
    << estimated_frequency
    << " Hz\n";

  all_ok &= check(
    estimated_frequency >= 400.0 &&
    estimated_frequency <= 500.0,
    "virtual analyzer identifies approximately 440 Hz");

  all_ok &= check(
    backend.flush(
      message),
    "virtual backend flush succeeds");

  all_ok &= check(
    backend.flush_count() ==
    1U,
    "virtual flush count increments");

  all_ok &= check(
    backend.last_peak_abs() ==
    0,
    "flush clears virtual peak");

  all_ok &= check(
    backend.last_rms() ==
    0.0,
    "flush clears virtual RMS");

  backend.close();

  all_ok &= check(
    !backend.is_open(),
    "virtual device closes");

  all_ok &= check(
    !backend.healthy(),
    "virtual device becomes unhealthy after close");

  std::cout << '\n';

  if (all_ok) {
    std::cout
      << "LAYER 02-07.06 VIRTUAL SPEAKER BACKEND RESULT: PASS\n";

    return 0;
  }

  std::cerr
    << "LAYER 02-07.06 VIRTUAL SPEAKER BACKEND RESULT: FAIL\n";

  return 2;
}
