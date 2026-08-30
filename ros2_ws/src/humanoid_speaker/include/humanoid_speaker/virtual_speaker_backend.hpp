#ifndef HUMANOID_SPEAKER__VIRTUAL_SPEAKER_BACKEND_HPP_
#define HUMANOID_SPEAKER__VIRTUAL_SPEAKER_BACKEND_HPP_

#include "humanoid_speaker/speaker_backend.hpp"

#include <cstddef>
#include <cstdint>
#include <mutex>
#include <string>

namespace humanoid_speaker
{

class VirtualSpeakerBackend final : public SpeakerBackend
{
public:
  VirtualSpeakerBackend() = default;

  ~VirtualSpeakerBackend() override;

  bool configure(
    const SpeakerBackendConfig & config,
    std::string & message) override;

  bool open(
    std::string & message) override;

  SpeakerWriteResult write(
    const uint8_t * data,
    std::size_t bytes) override;

  bool flush(
    std::string & message) override;

  void close() noexcept override;

  bool is_open() const noexcept override;

  bool healthy() const noexcept override;

  std::string backend_name() const override;

  std::string device_name() const override;

  //
  // Deterministic virtual-hardware telemetry.
  //
  uint64_t write_count() const noexcept;

  uint64_t bytes_written() const noexcept;

  uint64_t flush_count() const noexcept;

  int32_t last_peak_abs() const noexcept;

  double last_rms() const noexcept;

  double last_frequency_hz() const noexcept;

private:
  mutable std::mutex mutex_;

  SpeakerBackendConfig config_{};

  bool configured_{false};

  bool open_{false};

  bool healthy_{false};

  uint64_t write_count_{0U};

  uint64_t bytes_written_{0U};

  uint64_t flush_count_{0U};

  int32_t last_peak_abs_{0};

  double last_rms_{0.0};

  double last_frequency_hz_{0.0};
};

}  // namespace humanoid_speaker

#endif  // HUMANOID_SPEAKER__VIRTUAL_SPEAKER_BACKEND_HPP_
