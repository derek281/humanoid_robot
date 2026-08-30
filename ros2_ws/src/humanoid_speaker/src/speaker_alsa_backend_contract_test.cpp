#include "humanoid_speaker/alsa_speaker_backend.hpp"

#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

namespace
{

int failures = 0;

void expect(
  bool condition,
  const std::string & description)
{
  if (condition)
  {
    std::cout
      << "[PASS] "
      << description
      << '\n';
  }
  else
  {
    std::cerr
      << "[FAIL] "
      << description
      << '\n';

    ++failures;
  }
}

}  // namespace


int main()
{
  using humanoid_speaker::AlsaSpeakerBackend;
  using humanoid_speaker::SpeakerBackendConfig;
  using humanoid_speaker::SpeakerWriteStatus;

  AlsaSpeakerBackend backend;

  SpeakerBackendConfig config;

  config.sample_rate =
    16000U;

  config.channels =
    1U;

  config.samples_per_channel =
    320U;

  config.encoding =
    "S16_LE";

  //
  // Intentionally nonexistent ALSA device.
  //
  config.device =
    "__humanoid_nonexistent_pcm__";

  std::string error;

  expect(
    backend.configure(
      config,
      error),
    "canonical ALSA backend configuration accepted");

  expect(
    backend.backend_name() ==
      "alsa",
    "backend_name reports alsa");

  expect(
    backend.device_name() ==
      "__humanoid_nonexistent_pcm__",
    "device_name reports configured device");

  expect(
    !backend.is_open(),
    "ALSA backend starts closed");

  expect(
    !backend.healthy(),
    "closed ALSA backend is not healthy");

  std::vector<uint8_t> pcm(
    640U,
    0U);

  const auto before_open =
    backend.write(
      pcm.data(),
      pcm.size());

  expect(
    before_open.status ==
      SpeakerWriteStatus::NOT_OPEN,
    "write before ALSA open returns NOT_OPEN");

  //
  // The nonexistent device MUST fail cleanly.
  //
  const bool opened =
    backend.open(
      error);

  expect(
    !opened,
    "nonexistent ALSA device open fails cleanly");

  expect(
    !error.empty(),
    "failed ALSA open returns diagnostic message");

  expect(
    !backend.is_open(),
    "failed ALSA open leaves backend closed");

  expect(
    !backend.healthy(),
    "failed ALSA open leaves backend unhealthy");

  //
  // Invalid encoding must be rejected.
  //
  SpeakerBackendConfig invalid =
    config;

  invalid.encoding =
    "FLOAT32";

  error.clear();

  expect(
    !backend.configure(
      invalid,
      error),
    "unsupported ALSA encoding rejected");

  expect(
    !error.empty(),
    "invalid ALSA encoding supplies error message");

  backend.close();

  expect(
    !backend.is_open(),
    "ALSA backend remains closed after close");

  std::cout << '\n';

  if (failures == 0)
  {
    std::cout
      << "LAYER 02-07.10 ALSA BACKEND CONTRACT RESULT: PASS\n";

    return 0;
  }

  std::cerr
    << "LAYER 02-07.10 ALSA BACKEND CONTRACT RESULT: FAIL\n";

  return 2;
}
