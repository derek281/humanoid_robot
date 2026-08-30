#include "humanoid_speaker/virtual_speaker_backend.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <thread>

namespace humanoid_speaker
{

namespace
{

int16_t decode_s16_le(
  const uint8_t * data)
{
  const uint16_t value =
    static_cast<uint16_t>(data[0]) |
    (
      static_cast<uint16_t>(data[1])
      << 8U
    );

  return static_cast<int16_t>(value);
}

}  // namespace

VirtualSpeakerBackend::~VirtualSpeakerBackend()
{
  close();
}

bool VirtualSpeakerBackend::configure(
  const SpeakerBackendConfig & config,
  std::string & message)
{
  std::lock_guard<std::mutex> lock(mutex_);

  if (open_) {
    message =
      "cannot configure virtual backend while open";

    return false;
  }

  if (config.sample_rate == 0U) {
    message =
      "sample_rate must be greater than zero";

    return false;
  }

  if (config.channels != 1U) {
    message =
      "Layer 02-07 virtual backend currently requires mono audio";

    return false;
  }

  if (config.samples_per_channel == 0U) {
    message =
      "samples_per_channel must be greater than zero";

    return false;
  }

  if (config.encoding != "S16_LE") {
    message =
      "Layer 02-07 virtual backend requires S16_LE";

    return false;
  }

  config_ = config;

  if (config_.device.empty()) {
    config_.device =
      "virtual:speaker0";
  }

  configured_ = true;

  healthy_ = false;

  message =
    "virtual speaker backend configured";

  return true;
}

bool VirtualSpeakerBackend::open(
  std::string & message)
{
  std::lock_guard<std::mutex> lock(mutex_);

  if (!configured_) {
    message =
      "virtual backend must be configured before open";

    return false;
  }

  open_ = true;

  healthy_ = true;

  message =
    "virtual speaker device opened";

  return true;
}

SpeakerWriteResult VirtualSpeakerBackend::write(
  const uint8_t * data,
  std::size_t bytes)
{
  std::unique_lock<std::mutex> lock(mutex_);

  if (!open_) {
    return {
      SpeakerWriteStatus::NOT_OPEN,
      0U,
      "virtual speaker device is not open"
    };
  }

  if (!healthy_) {
    return {
      SpeakerWriteStatus::DISCONNECTED,
      0U,
      "virtual speaker device is unhealthy"
    };
  }

  if (data == nullptr || bytes == 0U) {
    return {
      SpeakerWriteStatus::INVALID_ARGUMENT,
      0U,
      "invalid PCM payload"
    };
  }

  constexpr std::size_t bytes_per_sample = 2U;

  const std::size_t expected_bytes =
    static_cast<std::size_t>(
      config_.samples_per_channel) *
    static_cast<std::size_t>(
      config_.channels) *
    bytes_per_sample;

  if (bytes != expected_bytes) {
    return {
      SpeakerWriteStatus::INVALID_ARGUMENT,
      0U,
      "PCM payload size does not match configured frame size"
    };
  }

  //
  // ----------------------------------------------------------
  // Analyze the PCM frame
  // ----------------------------------------------------------
  //

  const std::size_t sample_count =
    bytes / bytes_per_sample;

  int32_t peak_abs = 0;

  long double sum_squared = 0.0L;

  uint64_t zero_crossings = 0U;

  bool have_previous = false;

  int16_t previous_sample = 0;

  for (
    std::size_t sample_index = 0U;
    sample_index < sample_count;
    ++sample_index)
  {
    const std::size_t byte_index =
      sample_index * bytes_per_sample;

    const int16_t sample =
      decode_s16_le(
      data + byte_index);

    const int32_t sample_32 =
      static_cast<int32_t>(sample);

    //
    // Handle -32768 correctly.
    //

    const int32_t absolute_value =
      sample_32 < 0 ?
      -sample_32 :
      sample_32;

    peak_abs =
      std::max(
      peak_abs,
      absolute_value);

    const long double sample_ld =
      static_cast<long double>(
      sample_32);

    sum_squared +=
      sample_ld * sample_ld;

    //
    // Count sign transitions.
    //
    // Zero-valued samples are ignored as transition anchors.
    //

    if (sample != 0)
    {
      if (have_previous)
      {
        const bool previous_negative =
          previous_sample < 0;

        const bool current_negative =
          sample < 0;

        if (
          previous_negative !=
          current_negative)
        {
          ++zero_crossings;
        }
      }

      previous_sample =
        sample;

      have_previous = true;
    }
  }

  const double rms =
    sample_count > 0U ?
    std::sqrt(
      static_cast<double>(
        sum_squared /
        static_cast<long double>(
          sample_count))) :
    0.0;

  //
  // Frequency estimate using zero crossings.
  //
  // Each complete sine-wave period normally produces
  // two zero crossings.
  //

  const double frame_duration_seconds =
    static_cast<double>(
      config_.samples_per_channel) /
    static_cast<double>(
      config_.sample_rate);

  double estimated_frequency_hz = 0.0;

  if (
    frame_duration_seconds > 0.0 &&
    zero_crossings > 0U)
  {
    estimated_frequency_hz =
      static_cast<double>(
      zero_crossings) /
      (
        2.0 *
        frame_duration_seconds
      );
  }

  //
  // Store virtual-hardware telemetry.
  //

  last_peak_abs_ =
    peak_abs;

  last_rms_ =
    rms;

  last_frequency_hz_ =
    estimated_frequency_hz;

  ++write_count_;

  bytes_written_ +=
    static_cast<uint64_t>(
    bytes);

  //
  // ----------------------------------------------------------
  // Simulate real speaker hardware timing
  // ----------------------------------------------------------
  //
  // Canonical Layer 02-07 frame:
  //
  // 320 samples / 16000 Hz
  // = 0.020 seconds
  // = 20 ms
  //
  // The virtual hardware intentionally consumes audio at
  // real-time speed instead of draining the ROS queue instantly.
  //

  const auto playback_duration =
    std::chrono::duration<double>(
    frame_duration_seconds);

  lock.unlock();

  std::this_thread::sleep_for(
    playback_duration);

  return {
    SpeakerWriteStatus::OK,
    bytes,
    "virtual PCM frame played"
  };
}

bool VirtualSpeakerBackend::flush(
  std::string & message)
{
  std::lock_guard<std::mutex> lock(mutex_);

  if (!open_) {
    message =
      "virtual speaker device is not open";

    return false;
  }

  ++flush_count_;

  last_peak_abs_ = 0;

  last_rms_ = 0.0;

  last_frequency_hz_ = 0.0;

  message =
    "virtual speaker playback flushed";

  return true;
}

void VirtualSpeakerBackend::close() noexcept
{
  std::lock_guard<std::mutex> lock(mutex_);

  open_ = false;

  healthy_ = false;
}

bool VirtualSpeakerBackend::is_open() const noexcept
{
  std::lock_guard<std::mutex> lock(mutex_);

  return open_;
}

bool VirtualSpeakerBackend::healthy() const noexcept
{
  std::lock_guard<std::mutex> lock(mutex_);

  return healthy_;
}

std::string VirtualSpeakerBackend::backend_name() const
{
  return "virtual";
}

std::string VirtualSpeakerBackend::device_name() const
{
  std::lock_guard<std::mutex> lock(mutex_);

  return config_.device;
}

uint64_t VirtualSpeakerBackend::write_count() const noexcept
{
  std::lock_guard<std::mutex> lock(mutex_);

  return write_count_;
}

uint64_t VirtualSpeakerBackend::bytes_written() const noexcept
{
  std::lock_guard<std::mutex> lock(mutex_);

  return bytes_written_;
}

uint64_t VirtualSpeakerBackend::flush_count() const noexcept
{
  std::lock_guard<std::mutex> lock(mutex_);

  return flush_count_;
}

int32_t VirtualSpeakerBackend::last_peak_abs() const noexcept
{
  std::lock_guard<std::mutex> lock(mutex_);

  return last_peak_abs_;
}

double VirtualSpeakerBackend::last_rms() const noexcept
{
  std::lock_guard<std::mutex> lock(mutex_);

  return last_rms_;
}

double VirtualSpeakerBackend::last_frequency_hz() const noexcept
{
  std::lock_guard<std::mutex> lock(mutex_);

  return last_frequency_hz_;
}

}  // namespace humanoid_speaker
