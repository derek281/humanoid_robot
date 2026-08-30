#ifndef HUMANOID_SPEAKER__ALSA_SPEAKER_BACKEND_HPP_
#define HUMANOID_SPEAKER__ALSA_SPEAKER_BACKEND_HPP_

#include "humanoid_speaker/speaker_backend.hpp"

#include <alsa/asoundlib.h>

#include <cstddef>
#include <cstdint>
#include <string>

namespace humanoid_speaker
{

class AlsaSpeakerBackend final : public SpeakerBackend
{
public:
  AlsaSpeakerBackend() = default;

  ~AlsaSpeakerBackend() override;

  bool configure(
    const SpeakerBackendConfig & config,
    std::string & error) override;

  bool open(
    std::string & error) override;

  SpeakerWriteResult write(
    const uint8_t * data,
    std::size_t bytes) override;

  bool flush(
    std::string & error) override;

  void close() noexcept override;

  bool is_open() const noexcept override;

  bool healthy() const noexcept override;

  std::string backend_name() const override;

  std::string device_name() const override;

private:
  void close_handle() noexcept;

  SpeakerBackendConfig config_{};

  snd_pcm_t * pcm_{nullptr};

  bool configured_{false};

  bool healthy_{false};

  unsigned int latency_us_{100000U};
};

}  // namespace humanoid_speaker

#endif  // HUMANOID_SPEAKER__ALSA_SPEAKER_BACKEND_HPP_
