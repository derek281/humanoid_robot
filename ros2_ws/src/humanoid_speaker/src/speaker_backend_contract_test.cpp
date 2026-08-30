#include "humanoid_speaker/speaker_backend.hpp"

#include <algorithm>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

namespace
{

using humanoid_speaker::SpeakerBackend;
using humanoid_speaker::SpeakerBackendConfig;
using humanoid_speaker::SpeakerWriteResult;
using humanoid_speaker::SpeakerWriteStatus;

class TestSpeakerBackend final : public SpeakerBackend
{
public:
  bool configure(
    const SpeakerBackendConfig & config,
    std::string & message) override
  {
    if (config.sample_rate == 0U) {
      message = "sample_rate must be nonzero";
      return false;
    }

    if (config.channels == 0U) {
      message = "channels must be nonzero";
      return false;
    }

    if (config.samples_per_channel == 0U) {
      message = "samples_per_channel must be nonzero";
      return false;
    }

    if (config.encoding != "S16_LE") {
      message = "test backend requires S16_LE";
      return false;
    }

    config_ = config;
    configured_ = true;

    message = "configured";
    return true;
  }

  bool open(
    std::string & message) override
  {
    if (!configured_) {
      message = "backend is not configured";
      return false;
    }

    open_ = true;
    healthy_ = true;

    message = "opened";
    return true;
  }

  SpeakerWriteResult write(
    const uint8_t * data,
    std::size_t bytes) override
  {
    if (!open_) {
      return {
        SpeakerWriteStatus::NOT_OPEN,
        0U,
        "backend is not open"
      };
    }

    if (data == nullptr || bytes == 0U) {
      return {
        SpeakerWriteStatus::INVALID_ARGUMENT,
        0U,
        "invalid PCM payload"
      };
    }

    last_payload_.assign(data, data + bytes);
    ++write_count_;

    return {
      SpeakerWriteStatus::OK,
      bytes,
      "PCM accepted"
    };
  }

  bool flush(
    std::string & message) override
  {
    if (!open_) {
      message = "backend is not open";
      return false;
    }

    ++flush_count_;
    last_payload_.clear();

    message = "flushed";
    return true;
  }

  void close() noexcept override
  {
    open_ = false;
    healthy_ = false;
  }

  bool is_open() const noexcept override
  {
    return open_;
  }

  bool healthy() const noexcept override
  {
    return healthy_;
  }

  std::string backend_name() const override
  {
    return "test";
  }

  std::string device_name() const override
  {
    return config_.device;
  }

  std::size_t write_count() const noexcept
  {
    return write_count_;
  }

  std::size_t flush_count() const noexcept
  {
    return flush_count_;
  }

  const std::vector<uint8_t> & last_payload() const noexcept
  {
    return last_payload_;
  }

private:
  SpeakerBackendConfig config_{};

  bool configured_{false};
  bool open_{false};
  bool healthy_{false};

  std::size_t write_count_{0U};
  std::size_t flush_count_{0U};

  std::vector<uint8_t> last_payload_{};
};

bool check(
  bool condition,
  const std::string & description)
{
  if (condition) {
    std::cout << "[PASS] " << description << '\n';
    return true;
  }

  std::cerr << "[FAIL] " << description << '\n';
  return false;
}

}  // namespace

int main()
{
  bool all_ok = true;

  TestSpeakerBackend backend;

  //
  // 1. Write before open must fail.
  //
  {
    const uint8_t dummy[2] = {0x00, 0x00};

    const auto result = backend.write(dummy, sizeof(dummy));

    all_ok &= check(
      result.status == SpeakerWriteStatus::NOT_OPEN,
      "write before open returns NOT_OPEN");
  }

  //
  // 2. Configure canonical Layer 02-07 format.
  //
  SpeakerBackendConfig config;

  config.sample_rate = 16000;
  config.channels = 1;
  config.samples_per_channel = 320;
  config.encoding = "S16_LE";
  config.device = "test:speaker0";

  std::string message;

  all_ok &= check(
    backend.configure(config, message),
    "canonical backend configuration accepted");

  all_ok &= check(
    backend.backend_name() == "test",
    "backend_name reports test");

  all_ok &= check(
    backend.device_name() == "test:speaker0",
    "device_name reports configured device");

  //
  // 3. Open.
  //
  all_ok &= check(
    backend.open(message),
    "backend opens after configuration");

  all_ok &= check(
    backend.is_open(),
    "is_open is true after open");

  all_ok &= check(
    backend.healthy(),
    "healthy is true after open");

  //
  // 4. Write exactly one canonical 20 ms frame.
  //
  std::vector<uint8_t> pcm(640U, 0U);

  //
  // Put a deterministic signed 16-bit value into the first sample.
  // 10000 decimal = 0x2710, little endian = 0x10 0x27.
  //
  pcm[0] = 0x10;
  pcm[1] = 0x27;

  const auto write_result =
    backend.write(pcm.data(), pcm.size());

  all_ok &= check(
    write_result.status == SpeakerWriteStatus::OK,
    "write returns OK");

  all_ok &= check(
    write_result.success(),
    "write result success helper returns true");

  all_ok &= check(
    write_result.bytes_consumed == 640U,
    "backend consumes complete 640-byte frame");

  all_ok &= check(
    backend.write_count() == 1U,
    "backend write count increments");

  all_ok &= check(
    backend.last_payload() == pcm,
    "backend receives PCM bytes unchanged");

  //
  // 5. Flush.
  //
  all_ok &= check(
    backend.flush(message),
    "backend flush succeeds");

  all_ok &= check(
    backend.flush_count() == 1U,
    "flush count increments");

  all_ok &= check(
    backend.last_payload().empty(),
    "flush clears pending test payload");

  //
  // 6. Close.
  //
  backend.close();

  all_ok &= check(
    !backend.is_open(),
    "is_open becomes false after close");

  all_ok &= check(
    !backend.healthy(),
    "healthy becomes false after close");

  std::cout << '\n';

  if (all_ok) {
    std::cout
      << "LAYER 02-07.05 SPEAKER BACKEND CONTRACT RESULT: PASS\n";

    return 0;
  }

  std::cerr
    << "LAYER 02-07.05 SPEAKER BACKEND CONTRACT RESULT: FAIL\n";

  return 2;
}
