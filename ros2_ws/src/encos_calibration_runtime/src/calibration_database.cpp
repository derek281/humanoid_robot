#include "encos_calibration_runtime/calibration_runtime_node.hpp"

#include <cerrno>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <limits>
#include <set>
#include <sstream>
#include <stdexcept>
#include <system_error>
#include <vector>

#include <fcntl.h>
#include <unistd.h>
#include <openssl/sha.h>
#include <yaml-cpp/yaml.h>

namespace encos_calibration_runtime
{
namespace
{
using namespace encos_driver::calibration;

std::string sha256(const std::string & bytes)
{
  unsigned char digest[SHA256_DIGEST_LENGTH];
  SHA256(reinterpret_cast<const unsigned char *>(bytes.data()), bytes.size(), digest);
  std::ostringstream out;
  for (const auto byte : digest)
  {
    out << std::hex << std::setfill('0') << std::setw(2) << static_cast<unsigned>(byte);
  }
  return out.str();
}

template<typename T>
T read_enum(const YAML::Node & node, std::initializer_list<T> values)
{
  const auto text = node.as<std::string>();
  for (const auto value : values)
  {
    if (text == to_string(value)) {return value;}
  }
  throw std::runtime_error("invalid calibration enum: " + text);
}

template<typename T>
std::optional<T> read_optional(const YAML::Node & node, const std::string & key)
{
  const bool known = node[key + "_known"].as<bool>();
  const T value = node[key].as<T>();
  return known ? std::optional<T>(value) : std::nullopt;
}

void validate_record(const CalibrationRecord & record, const YAML::Node & node)
{
  if (record.schema_version != 1U || !record.mapping_complete())
  {
    throw std::runtime_error("invalid schema or incomplete mapping: " + record.joint_name);
  }
  if (record.direction_sign && !record.direction_known())
  {
    throw std::runtime_error("invalid direction_sign: " + record.joint_name);
  }
  for (const auto value : {record.encoder_zero, record.ros_zero, record.zero_offset,
      record.mechanical_min, record.mechanical_max, record.operating_min, record.operating_max})
  {
    if (value && !std::isfinite(*value))
    {
      throw std::runtime_error("non-finite calibration value: " + record.joint_name);
    }
  }
  const auto state = record.calibration_state;
  if (state >= CalibrationState::DIRECTION_CALIBRATED &&
    state <= CalibrationState::VERIFIED && !record.direction_known())
  {
    throw std::runtime_error("calibrated state requires direction: " + record.joint_name);
  }
  if (state >= CalibrationState::ZERO_CALIBRATED &&
    state <= CalibrationState::VERIFIED && !record.zero_known())
  {
    throw std::runtime_error("calibrated state requires zero: " + record.joint_name);
  }
  if (record.encoder_zero || record.ros_zero || record.zero_offset)
  {
    if (!record.direction_known() || !record.zero_known() ||
      std::abs(*record.zero_offset - (*record.ros_zero -
        *record.direction_sign * *record.encoder_zero)) > 1.0e-12)
    {
      throw std::runtime_error("inconsistent zero relationship: " + record.joint_name);
    }
  }
  if (state >= CalibrationState::MIN_LIMIT_CALIBRATED &&
    state <= CalibrationState::VERIFIED && !record.mechanical_min)
  {
    throw std::runtime_error("calibrated state requires minimum limit");
  }
  if (state >= CalibrationState::MAX_LIMIT_CALIBRATED &&
    state <= CalibrationState::VERIFIED && !record.mechanical_limits_valid())
  {
    throw std::runtime_error("calibrated state requires mechanical limits");
  }
  if ((state == CalibrationState::VALIDATED || state == CalibrationState::VERIFIED) &&
    (!record.operating_limits_valid() || record.validation_state != ValidationState::VALID))
  {
    throw std::runtime_error("validated state requires valid operating limits");
  }
  if (state == CalibrationState::VERIFIED &&
    record.verification_state != VerificationState::VIRTUAL_VERIFIED &&
    record.verification_state != VerificationState::HARDWARE_VERIFIED)
  {
    throw std::runtime_error("verified state requires verification");
  }
  if (node["hardware_verified"].as<bool>() !=
    VirtualJointByJointCalibrationWorkflow::hardware_verified(record))
  {
    throw std::runtime_error("inconsistent hardware verification: " + record.joint_name);
  }
}
}  // namespace

void CalibrationRuntimeNode::load_database()
{
  namespace fs = std::filesystem;
  using namespace encos_driver::calibration;
  try
  {
    const fs::path path(database_path_);
    if (path.has_parent_path()) {fs::create_directories(path.parent_path());}
    if (!fs::exists(path))
    {
      RCLCPP_INFO(get_logger(), "No calibration database found, creating bootstrap ENCOS identity");
      return;
    }
    std::ifstream input(path, std::ios::binary);
    if (!input) {throw std::runtime_error("cannot open " + database_path_);}
    const std::string bytes{std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
    if (input.bad()) {throw std::runtime_error("cannot read " + database_path_);}
    const auto document = YAML::Load(bytes);
    if (document["schema_version"].as<unsigned>() != 1U ||
      document["database_type"].as<std::string>() != "persistent_runtime_calibration")
    {
      throw std::runtime_error("unsupported calibration database format");
    }
    const auto joints = document["joints"];
    if (!joints.IsSequence() || joints.size() != virtual_workflow_.record_count())
    {
      throw std::runtime_error("database must contain all 23 command joints");
    }
    // Parse and validate the entire snapshot before replacing any live record.
    std::vector<CalibrationRecord> records;
    std::set<std::string> names;
    for (const auto & node : joints)
    {
      CalibrationRecord record;
      record.joint_name = node["joint_name"].as<std::string>();
      const auto * identity = virtual_workflow_.record(record.joint_name);
      if (!identity || !names.insert(record.joint_name).second)
      {
        throw std::runtime_error("unknown or duplicate joint: " + record.joint_name);
      }
      record.bus_name = read_optional<std::string>(node, "bus_name");
      record.motor_id = read_optional<std::uint16_t>(node, "motor_id");
      // The virtual workflow uses virtual_canN for the fixed logical busN identity.
      if (record.bus_name == "bus0") {record.bus_name = "virtual_can0";}
      if (record.bus_name == "bus1") {record.bus_name = "virtual_can1";}
      if (record.bus_name != identity->bus_name || record.motor_id != identity->motor_id)
      {
        throw std::runtime_error("fixed ENCOS identity mismatch: " + record.joint_name);
      }
      record.mapping_status = read_enum<MappingStatus>(node["mapping_status"], {
        MappingStatus::UNMAPPED,
        MappingStatus::MAPPED});
      record.calibration_state = read_enum<CalibrationState>(node["calibration_state"], {
        CalibrationState::UNINITIALIZED,
        CalibrationState::NOT_MAPPED,
        CalibrationState::MAPPED,
        CalibrationState::DIRECTION_CALIBRATED,
        CalibrationState::ZERO_CALIBRATED,
        CalibrationState::MIN_LIMIT_CALIBRATED,
        CalibrationState::MAX_LIMIT_CALIBRATED,
        CalibrationState::VALIDATED,
        CalibrationState::VERIFIED,
        CalibrationState::ERROR});
      record.validation_state = read_enum<ValidationState>(node["validation_state"], {
        ValidationState::NOT_VALIDATED,
        ValidationState::VALID,
        ValidationState::INVALID});
      record.verification_state = read_enum<VerificationState>(node["verification_state"], {
        VerificationState::NOT_VERIFIED,
        VerificationState::VIRTUAL_VERIFIED,
        VerificationState::HARDWARE_VERIFIED,
        VerificationState::FAILED});
      record.direction_sign = read_optional<int>(node, "direction_sign");
      record.encoder_zero = read_optional<double>(node, "encoder_zero");
      record.ros_zero = read_optional<double>(node, "ros_zero");
      record.zero_offset = read_optional<double>(node, "zero_offset");
      record.mechanical_min = read_optional<double>(node, "mechanical_min");
      record.mechanical_max = read_optional<double>(node, "mechanical_max");
      record.operating_min = read_optional<double>(node, "operating_min");
      record.operating_max = read_optional<double>(node, "operating_max");
      record.timestamp = node["timestamp"].as<std::string>();
      record.schema_version = node["schema_version"].as<std::uint32_t>();
      validate_record(record, node);
      records.push_back(std::move(record));
    }
    const auto digest = sha256(bytes);
    for (auto & record : records)
    {
      *virtual_workflow_.mutable_record(record.joint_name) = std::move(record);
    }
    database_sha256_ = digest;
    RCLCPP_INFO(get_logger(), "Loaded persistent ENCOS calibration database: %s", database_path_.c_str());
  }
  catch (const std::exception & error)
  {
    RCLCPP_ERROR(get_logger(), "Failed to load calibration database, using bootstrap identity: %s",
      error.what());
  }
}

bool CalibrationRuntimeNode::save_database(std::string & error)
{
  namespace fs = std::filesystem;
  int fd = -1;
  std::string temporary_path;
  try
  {
    YAML::Node document;
    document["schema_version"] = 1U;
    document["database_type"] = "persistent_runtime_calibration";
    document["joints"] = YAML::Node(YAML::NodeType::Sequence);
    for (const auto & record : make_database_message().joints)
    {
      YAML::Node node;
      node["joint_name"] = record.joint_name;
      node["bus_name_known"] = record.bus_name_known;
      node["bus_name"] = record.bus_name;
      node["motor_id_known"] = record.motor_id_known;
      node["motor_id"] = record.motor_id;
      node["mapping_status"] = record.mapping_status;
      node["direction_sign_known"] = record.direction_sign_known;
      node["direction_sign"] = static_cast<int>(record.direction_sign);
      node["encoder_zero_known"] = record.encoder_zero_known;
      node["encoder_zero"] = record.encoder_zero;
      node["ros_zero_known"] = record.ros_zero_known;
      node["ros_zero"] = record.ros_zero;
      node["zero_offset_known"] = record.zero_offset_known;
      node["zero_offset"] = record.zero_offset;
      node["mechanical_min_known"] = record.mechanical_min_known;
      node["mechanical_min"] = record.mechanical_min;
      node["mechanical_max_known"] = record.mechanical_max_known;
      node["mechanical_max"] = record.mechanical_max;
      node["operating_min_known"] = record.operating_min_known;
      node["operating_min"] = record.operating_min;
      node["operating_max_known"] = record.operating_max_known;
      node["operating_max"] = record.operating_max;
      node["calibration_state"] = record.calibration_state;
      node["validation_state"] = record.validation_state;
      node["verification_state"] = record.verification_state;
      node["timestamp"] = record.timestamp;
      node["schema_version"] = record.schema_version;
      node["hardware_verified"] = record.hardware_verified;
      document["joints"].push_back(node);
    }
    YAML::Emitter emitter;
    emitter.SetDoublePrecision(std::numeric_limits<double>::max_digits10);
    emitter << document;
    if (!emitter.good()) {throw std::runtime_error(emitter.GetLastError());}
    const std::string bytes = std::string(emitter.c_str()) + "\n";
    const auto digest = sha256(bytes);
    const fs::path path(database_path_);
    const auto parent = path.has_parent_path() ? path.parent_path() : fs::path(".");
    fs::create_directories(parent);
    std::string pattern = database_path_ + ".tmp.XXXXXX";
    std::vector<char> name(pattern.begin(), pattern.end());
    name.push_back('\0');
    fd = ::mkstemp(name.data());
    if (fd < 0) {throw std::system_error(errno, std::generic_category(), "create database temporary file");}
    temporary_path = name.data();
    std::size_t offset = 0;
    while (offset < bytes.size())
    {
      const auto count = ::write(fd, bytes.data() + offset, bytes.size() - offset);
      if (count < 0 && errno == EINTR) {continue;}
      if (count <= 0) {throw std::system_error(errno, std::generic_category(), "write database");}
      offset += static_cast<std::size_t>(count);
    }
    if (::fsync(fd) != 0) {throw std::system_error(errno, std::generic_category(), "sync database");}
    const int close_result = ::close(fd);
    fd = -1;
    if (close_result != 0) {throw std::system_error(errno, std::generic_category(), "close database");}
    fs::rename(temporary_path, path);
    temporary_path.clear();
    // Rename is the commit point. A directory sync failure cannot undo that commit.
    const int directory_fd = ::open(parent.c_str(), O_RDONLY | O_DIRECTORY);
    if (directory_fd < 0 || ::fsync(directory_fd) != 0)
    {
      RCLCPP_WARN(get_logger(), "Database saved, but directory sync failed: %s", parent.c_str());
    }
    if (directory_fd >= 0) {::close(directory_fd);}
    database_sha256_ = digest;
    RCLCPP_INFO(get_logger(), "Saved ENCOS calibration database: %s", database_path_.c_str());
    return true;
  }
  catch (const std::exception & exception)
  {
    if (fd >= 0) {::close(fd);}
    if (!temporary_path.empty())
    {
      std::error_code ignored;
      fs::remove(temporary_path, ignored);
    }
    error = std::string("Failed to save ENCOS calibration database: ") + exception.what();
    RCLCPP_ERROR(get_logger(), "%s", error.c_str());
    return false;
  }
}
}  // namespace encos_calibration_runtime
