#include "humanoid_speaker/alsa_speaker_backend.hpp"

#include <cerrno>
#include <cstddef>
#include <cstdint>
#include <string>

namespace humanoid_speaker
{

AlsaSpeakerBackend::~AlsaSpeakerBackend()
{
  close();
}

bool AlsaSpeakerBackend::configure(
  const SpeakerBackendConfig & config,
  std::string & error)
{
  error.clear();

  if (config.sample_rate == 0U)
  {
    error =
      "ALSA sample_rate must be greater than zero";

    return false;
  }

  if (config.channels == 0U)
  {
    error =
      "ALSA channels must be greater than zero";

    return false;
  }

  if (config.samples_per_channel == 0U)
  {
    error =
      "ALSA samples_per_channel must be greater than zero";

    return false;
  }

  if (config.encoding != "S16_LE")
  {
    error =
      "ALSA backend currently supports only S16_LE";

    return false;
  }

  if (config.device.empty())
  {
    error =
      "ALSA device must not be empty";

    return false;
  }

  close_handle();

  config_ =
    config;

  configured_ =
    true;

  healthy_ =
    false;

  return true;
}


bool AlsaSpeakerBackend::open(
  std::string & error)
{
  error.clear();

  if (!configured_)
  {
    error =
      "ALSA backend has not been configured";

    return false;
  }

  if (pcm_ != nullptr)
  {
    if (healthy_)
    {
      return true;
    }

    close_handle();
  }

  int result =
    snd_pcm_open(
      &pcm_,
      config_.device.c_str(),
      SND_PCM_STREAM_PLAYBACK,
      0);

  if (result < 0)
  {
    error =
      "snd_pcm_open(" +
      config_.device +
      ") failed: " +
      snd_strerror(result);

    pcm_ =
      nullptr;

    healthy_ =
      false;

    return false;
  }

  result =
    snd_pcm_set_params(
      pcm_,
      SND_PCM_FORMAT_S16_LE,
      SND_PCM_ACCESS_RW_INTERLEAVED,
      static_cast<unsigned int>(
        config_.channels),
      static_cast<unsigned int>(
        config_.sample_rate),
      1,
      latency_us_);

  if (result < 0)
  {
    error =
      "snd_pcm_set_params failed: " +
      std::string(
        snd_strerror(result));

    close_handle();

    return false;
  }

  result =
    snd_pcm_prepare(
      pcm_);

  if (result < 0)
  {
    error =
      "snd_pcm_prepare failed: " +
      std::string(
        snd_strerror(result));

    close_handle();

    return false;
  }

  healthy_ =
    true;

  return true;
}


SpeakerWriteResult AlsaSpeakerBackend::write(
  const uint8_t * data,
  std::size_t bytes)
{
  if (
    pcm_ == nullptr ||
    !healthy_)
  {
    return {
      SpeakerWriteStatus::NOT_OPEN,
      0U,
      "ALSA PCM device is not open"
    };
  }

  if (data == nullptr)
  {
    return {
      SpeakerWriteStatus::INVALID_ARGUMENT,
      0U,
      "ALSA write data pointer is null"
    };
  }

  const std::size_t bytes_per_sample =
    2U;

  const std::size_t frame_bytes =
    static_cast<std::size_t>(
      config_.channels) *
    bytes_per_sample;

  if (frame_bytes == 0U)
  {
    return {
      SpeakerWriteStatus::INVALID_ARGUMENT,
      0U,
      "ALSA frame size is zero"
    };
  }

  const std::size_t expected_bytes =
    static_cast<std::size_t>(
      config_.samples_per_channel) *
    frame_bytes;

  if (bytes != expected_bytes)
  {
    return {
      SpeakerWriteStatus::INVALID_ARGUMENT,
      0U,
      "ALSA payload size mismatch"
    };
  }

  snd_pcm_uframes_t frames_remaining =
    static_cast<snd_pcm_uframes_t>(
      config_.samples_per_channel);

  std::size_t bytes_consumed =
    0U;

  while (frames_remaining > 0U)
  {
    const auto * cursor =
      data +
      bytes_consumed;

    const snd_pcm_sframes_t result =
      snd_pcm_writei(
        pcm_,
        cursor,
        frames_remaining);

    //
    // ------------------------------------------------------------
    // ALSA underrun
    // ------------------------------------------------------------
    //
    // -EPIPE means an XRUN/underrun.
    //
    // Recover the PCM state but report UNDERRUN upward so that
    // /speaker_output increments underrun_count.
    //
    if (result == -EPIPE)
    {
      const int prepare_result =
        snd_pcm_prepare(
          pcm_);

      if (prepare_result < 0)
      {
        healthy_ =
          false;

        return {
          SpeakerWriteStatus::IO_ERROR,
          bytes_consumed,
          "ALSA underrun recovery failed: " +
          std::string(
            snd_strerror(
              prepare_result))
        };
      }

      return {
        SpeakerWriteStatus::UNDERRUN,
        bytes_consumed,
        "ALSA playback underrun recovered"
      };
    }

    //
    // Device removed / stream invalid.
    //
    if (
      result == -ENODEV ||
      result == -ENXIO ||
      result == -EBADFD)
    {
      const std::string message =
        "ALSA playback device disconnected: " +
        std::string(
          snd_strerror(
            static_cast<int>(
              result)));

      close_handle();

      return {
        SpeakerWriteStatus::DISCONNECTED,
        bytes_consumed,
        message
      };
    }

    //
    // Suspend or another recoverable ALSA error.
    //
    if (result < 0)
    {
      const int recover_result =
        snd_pcm_recover(
          pcm_,
          static_cast<int>(
            result),
          1);

      if (recover_result >= 0)
      {
        continue;
      }

      const std::string message =
        "ALSA write/recovery failed: " +
        std::string(
          snd_strerror(
            recover_result));

      healthy_ =
        false;

      return {
        SpeakerWriteStatus::IO_ERROR,
        bytes_consumed,
        message
      };
    }

    if (result == 0)
    {
      healthy_ =
        false;

      return {
        SpeakerWriteStatus::IO_ERROR,
        bytes_consumed,
        "ALSA write returned zero frames"
      };
    }

    const std::size_t written_frames =
      static_cast<std::size_t>(
        result);

    const std::size_t written_bytes =
      written_frames *
      frame_bytes;

    bytes_consumed +=
      written_bytes;

    frames_remaining -=
      static_cast<snd_pcm_uframes_t>(
        result);
  }

  return {
    SpeakerWriteStatus::OK,
    bytes_consumed,
    "ALSA frame written successfully"
  };
}


bool AlsaSpeakerBackend::flush(
  std::string & error)
{
  error.clear();

  if (pcm_ == nullptr)
  {
    error =
      "ALSA PCM device is not open";

    return false;
  }

  int result =
    snd_pcm_drop(
      pcm_);

  if (result < 0)
  {
    error =
      "snd_pcm_drop failed: " +
      std::string(
        snd_strerror(result));

    healthy_ =
      false;

    return false;
  }

  result =
    snd_pcm_prepare(
      pcm_);

  if (result < 0)
  {
    error =
      "snd_pcm_prepare after flush failed: " +
      std::string(
        snd_strerror(result));

    healthy_ =
      false;

    return false;
  }

  healthy_ =
    true;

  return true;
}


void AlsaSpeakerBackend::close() noexcept
{
  close_handle();
}


void AlsaSpeakerBackend::close_handle() noexcept
{
  if (pcm_ != nullptr)
  {
    snd_pcm_drop(
      pcm_);

    snd_pcm_close(
      pcm_);

    pcm_ =
      nullptr;
  }

  healthy_ =
    false;
}


bool AlsaSpeakerBackend::is_open() const noexcept
{
  return
    pcm_ != nullptr;
}


bool AlsaSpeakerBackend::healthy() const noexcept
{
  return
    pcm_ != nullptr &&
    healthy_;
}


std::string AlsaSpeakerBackend::backend_name() const
{
  return "alsa";
}


std::string AlsaSpeakerBackend::device_name() const
{
  return config_.device;
}

}  // namespace humanoid_speaker
