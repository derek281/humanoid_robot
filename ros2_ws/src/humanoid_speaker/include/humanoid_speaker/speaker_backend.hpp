#ifndef HUMANOID_SPEAKER__SPEAKER_BACKEND_HPP_
#define HUMANOID_SPEAKER__SPEAKER_BACKEND_HPP_

#include <cstddef>
#include <cstdint>
#include <string>

namespace humanoid_speaker
{

struct SpeakerBackendConfig
{
  uint32_t sample_rate{16000};
  uint16_t channels{1};
  uint32_t samples_per_channel{320};

  std::string encoding{"S16_LE"};
  std::string device{"default"};
};

enum class SpeakerWriteStatus : uint8_t
{
  OK = 0,
  UNDERRUN,
  DISCONNECTED,
  NOT_OPEN,
  INVALID_ARGUMENT,
  IO_ERROR
};

struct SpeakerWriteResult
{
  SpeakerWriteStatus status{SpeakerWriteStatus::IO_ERROR};

  std::size_t bytes_consumed{0};

  std::string message;

  bool success() const noexcept
  {
    return status == SpeakerWriteStatus::OK;
  }
};

class SpeakerBackend
{
public:
  virtual ~SpeakerBackend() = default;

  //
  // Store and validate the hardware-independent stream configuration.
  //
  virtual bool configure(
    const SpeakerBackendConfig & config,
    std::string & message) = 0;

  //
  // Open the physical or virtual playback device.
  //
  virtual bool open(
    std::string & message) = 0;

  //
  // Write one processed PCM payload.
  //
  // The payload passed here has already gone through:
  //
  //   ROS validation
  //   timestamp validation
  //   queueing
  //   gain processing
  //   mute processing
  //
  virtual SpeakerWriteResult write(
    const uint8_t * data,
    std::size_t bytes) = 0;

  //
  // Discard pending backend/device audio where possible.
  //
  virtual bool flush(
    std::string & message) = 0;

  //
  // Close/release the playback device.
  //
  virtual void close() noexcept = 0;

  //
  // Backend status.
  //
  virtual bool is_open() const noexcept = 0;

  virtual bool healthy() const noexcept = 0;

  virtual std::string backend_name() const = 0;

  virtual std::string device_name() const = 0;
};

}  // namespace humanoid_speaker

#endif  // HUMANOID_SPEAKER__SPEAKER_BACKEND_HPP_
