// The recordings in the folder of the recorder, and which of them still have to go to the server.
#pragma once

#include <openssl/evp.h>

#include <algorithm>
#include <array>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <memory>
#include <nlohmann/json.hpp>
#include <optional>
#include <random>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace reprise
{

namespace fs = std::filesystem;

/// This file in the folder of a recording says that the server gave its final answer.
constexpr const char * ANSWER = "upload.json";

struct Recording
{
  std::string name;
  fs::path folder;
  fs::path file;
};

/// The folders that the recorder finished and the server has not answered yet, the oldest first.
inline std::vector<Recording> waiting(const fs::path & folder)
{
  std::vector<Recording> found;
  for (const auto & entry : fs::directory_iterator(folder)) {
    const auto name = entry.path().filename().string();
    // The recorder works in "unfinished" and gives a folder its name at the end.
    if (!entry.is_directory() || !name.starts_with("drive_") || fs::exists(entry.path() / ANSWER)) {
      continue;
    }
    std::vector<fs::path> files;
    for (const auto & part : fs::directory_iterator(entry.path())) {
      if (part.path().extension() == ".mcap") {
        files.push_back(part.path());
      }
    }
    if (files.size() == 1) {
      found.push_back({name, entry.path(), files.front()});
    }
  }
  std::ranges::sort(found, {}, &Recording::name);
  return found;
}

inline std::string sha256(const fs::path & file)
{
  std::ifstream stream(file, std::ios::binary);
  const std::unique_ptr<EVP_MD_CTX, decltype(&EVP_MD_CTX_free)> context(EVP_MD_CTX_new(), EVP_MD_CTX_free);
  if (!stream || !context || EVP_DigestInit_ex(context.get(), EVP_sha256(), nullptr) != 1) {
    throw std::runtime_error("cannot read " + file.string());
  }
  std::vector<char> buffer(1 << 20);
  while (stream.read(buffer.data(), static_cast<std::streamsize>(buffer.size())) || stream.gcount() > 0) {
    EVP_DigestUpdate(context.get(), buffer.data(), static_cast<size_t>(stream.gcount()));
  }
  if (stream.bad()) {
    throw std::runtime_error("cannot read " + file.string());
  }
  std::array<unsigned char, EVP_MAX_MD_SIZE> sum{};
  unsigned int length = 0;
  EVP_DigestFinal_ex(context.get(), sum.data(), &length);
  std::string text;
  for (unsigned int i = 0; i < length; ++i) {
    constexpr const char * digits = "0123456789abcdef";
    text += digits[sum[i] >> 4];
    text += digits[sum[i] & 15];
  }
  return text;
}

inline std::string text_of(const fs::path & file)
{
  std::ifstream stream(file, std::ios::binary);
  std::ostringstream text;
  if (stream) {
    text << stream.rdbuf();
  }
  return text.str();
}

/// Save the answer in one step, so that a power loss leaves either no answer or a whole one.
inline void save_answer(const Recording & recording, const nlohmann::json & answer)
{
  const auto half = recording.folder / (std::string(ANSWER) + ".half");
  {
    std::ofstream stream(half);
    stream << answer.dump(1) << "\n";
    if (!stream.flush()) {
      throw std::runtime_error("cannot write " + half.string());
    }
  }
  fs::rename(half, recording.folder / ANSWER);
}

/// How long to wait after some failures in a row. The random part keeps a fleet from asking all at once.
class Pause
{
public:
  explicit Pause(double longest)
  : longest_(longest) {}

  void success() {failures_ = 0;}

  double next()
  {
    const double full = std::min(longest_, static_cast<double>(1U << std::min(failures_++, 20U)));
    return std::uniform_real_distribution<>(full / 2, full)(random_);
  }

private:
  double longest_;
  unsigned failures_ = 0;
  std::mt19937 random_{std::random_device{}()};
};

}  // namespace reprise
