// Send the recordings of the recorder to the server. After a network loss, it continues where it stopped.

#include <atomic>
#include <chrono>
#include <csignal>
#include <cstdlib>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <thread>

#include "files.hpp"
#include "http.hpp"

namespace
{

using nlohmann::json;
using namespace reprise;

std::atomic<bool> stopped{false};

/// The server answered, but the answer does not help now. A later try can work.
struct TryLater : std::runtime_error
{
  using std::runtime_error::runtime_error;
};

struct Options
{
  fs::path folder;
  std::string server;
  std::string token;
  std::string release;
  double longest_pause = 60;
  bool once = false;
};

void say(const std::string & text) {std::cout << text << std::endl;}

class Uploader
{
public:
  explicit Uploader(Options options)
  : options_(std::move(options)) {}

  /// Send one recording until the server gives its final answer.
  void send(const Recording & recording)
  {
    const auto size = fs::file_size(recording.file);
    json announcement{
      {"name", recording.name}, {"release", options_.release}, {"size", size},
      {"settings", text_of(recording.folder / "nav2.yaml")}, {"sha256", sha256(recording.file)}};
    // A simulated drive has a file with the ID of the recording that it repeats.
    std::istringstream original(text_of(recording.folder / "rebuild_of"));
    if (std::string id; original >> id) {
      announcement["rebuild_of"] = id;
    }
    // Invalid UTF-8 in the settings must not stop the upload.
    const auto body = announcement.dump(-1, ' ', false, json::error_handler_t::replace);
    const auto answer = http_.get_or_post(options_.server + "/uploads", options_.token, &body);
    if (answer.status == 413 || answer.status == 422) {
      // The server can never take this file, so a new try is useless.
      return finish(recording, {{"state", "refused"}, {"refusal", answer.body}});
    }
    auto upload = parse(answer);
    // Each round sends what is missing. A second round is only necessary after a bad transfer.
    for (int round = 0; upload.at("state") == "uploading"; ++round) {
      if (round == 3) {
        throw TryLater("the file arrived damaged three times");
      }
      for (const auto & part : upload.at("missing")) {
        if (stopped) {
          return;
        }
        const auto sent = http_.put(part.at("link"), recording.file, part.at("first_byte"), part.at("size"));
        if (sent.status != 200) {
          throw TryLater("the storage answered " + std::to_string(sent.status));
        }
        say(recording.name + ": part " + std::to_string(part.at("number").get<int>()) + " sent");
      }
      const std::string nothing;
      const auto id = upload.at("id").get<std::string>();
      upload = parse(http_.get_or_post(options_.server + "/uploads/" + id + "/complete", options_.token, &nothing));
    }
    finish(recording, {{"id", upload.at("id")}, {"state", upload.at("state")}, {"refusal", upload.at("refusal")}});
  }

private:
  static json parse(const Answer & answer)
  {
    if (answer.status == 401) {
      throw TryLater("the server does not know the token of this robot");
    }
    if (answer.status != 200 && answer.status != 201) {
      throw TryLater("the server answered " + std::to_string(answer.status));
    }
    return json::parse(answer.body);
  }

  static void finish(const Recording & recording, const json & answer)
  {
    save_answer(recording, answer);
    say(recording.name + ": " + answer.at("state").get<std::string>());
  }

  Options options_;
  Http http_;
};

void wait(double seconds)
{
  const auto end = std::chrono::steady_clock::now() + std::chrono::duration<double>(seconds);
  while (!stopped && std::chrono::steady_clock::now() < end) {
    std::this_thread::sleep_for(std::chrono::milliseconds(100));
  }
}

int run(const Options & options)
{
  Uploader uploader(options);
  Pause pause(options.longest_pause);
  while (!stopped) {
    bool failed = false;
    for (const auto & recording : waiting(options.folder)) {
      if (stopped) {
        break;
      }
      try {
        uploader.send(recording);
        pause.success();
      } catch (const std::exception & error) {
        // Also a file that cannot be read must not stop the other recordings.
        std::cerr << recording.name << ": " << error.what() << std::endl;
        failed = true;
      }
    }
    if (options.once) {
      return failed ? 1 : 0;
    }
    wait(failed ? pause.next() : std::min(5.0, options.longest_pause));
  }
  return 0;
}

constexpr const char * USAGE =
  "Usage: reprise-uploader FOLDER --server URL --release VERSION [--longest-pause SECONDS] [--once]\n"
  "FOLDER is the folder of the recorder. The environment variable REPRISE_ROBOT_TOKEN holds the token.\n";

Options read_options(int argc, char ** argv)
{
  Options options;
  std::map<std::string, std::string> values;
  for (int i = 1; i < argc; ++i) {
    const std::string word = argv[i];
    if (word == "--once") {
      options.once = true;
    } else if (word.starts_with("--") && i + 1 < argc) {
      values[word] = argv[++i];
    } else if (options.folder.empty() && !word.starts_with("--")) {
      options.folder = word;
    } else {
      throw std::invalid_argument("unknown: " + word);
    }
  }
  // The token is no option, because everybody on the computer can see the options of a program.
  const char * token = std::getenv("REPRISE_ROBOT_TOKEN");
  options.token = token ? token : "";
  options.server = values["--server"];
  options.release = values["--release"];
  if (values.count("--longest-pause")) {
    options.longest_pause = std::stod(values["--longest-pause"]);
  }
  for (const auto & [name, value] : values) {
    if (name != "--server" && name != "--release" && name != "--longest-pause") {
      throw std::invalid_argument("unknown: " + name);
    }
  }
  if (options.token.empty() || options.server.empty() || options.release.empty()) {
    throw std::invalid_argument("the token, --server or --release is missing");
  }
  if (!fs::is_directory(options.folder)) {
    throw std::invalid_argument("no folder: " + options.folder.string());
  }
  return options;
}

}  // namespace

int main(int argc, char ** argv)
{
  Options options;
  try {
    options = read_options(argc, argv);
  } catch (const std::exception & error) {
    std::cerr << error.what() << "\n" << USAGE;
    return 2;
  }
  std::signal(SIGINT, [](int) {stopped = true;});
  std::signal(SIGTERM, [](int) {stopped = true;});
  curl_global_init(CURL_GLOBAL_DEFAULT);
  const int result = run(options);
  curl_global_cleanup();
  return result;
}
