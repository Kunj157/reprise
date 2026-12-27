// Messages that the recorder keeps in memory. No ROS here, so the tests run without it.
#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <map>
#include <string>
#include <utility>
#include <vector>

namespace reprise
{

template<typename Data>
struct Message
{
  std::string topic;
  int64_t time;  // nanoseconds
  Data data;
  size_t bytes;
};

/// Between two drives, the window holds the last moments. During a drive, it holds the whole drive.
template<typename Data>
class Window
{
public:
  Window(int64_t lead, size_t max_bytes)
  : lead_(lead), max_bytes_(max_bytes) {}

  void push(Message<Data> message)
  {
    newest_ = std::max(newest_, message.time);
    bytes_ += message.bytes;
    messages_.push_back(std::move(message));
    drop_old();
  }

  /// Keep a message that its publisher sends only once, such as the map. It never gets too old.
  /// Only a newer message with the same topic and part replaces it.
  void keep(Message<Data> message, const std::string & part = "")
  {
    auto key = std::make_pair(message.topic, part);
    kept_.insert_or_assign(std::move(key), std::move(message));
  }

  /// Forget all times, because the clock of a simulation started again. Kept messages stay.
  void reset()
  {
    messages_.clear();
    bytes_ = 0;
    newest_ = 0;
    driving_ = false;
  }

  void start_drive(int64_t time)
  {
    drive_start_ = time;
    driving_ = true;
    complete_ = true;
  }

  void end_drive()
  {
    driving_ = false;
    drop_old();
  }

  /// False if the drive did not fit into the memory limit, so that its start is lost.
  bool complete() const {return complete_;}

  /// Return the drive and the moments before it, from old to new. Kept messages come first.
  std::vector<Message<Data>> drive() const
  {
    // A simulated clock starts at zero, and a recording cannot hold a time before that.
    const auto from = std::max<int64_t>(drive_start_ - lead_, 0);
    std::vector<Message<Data>> found;
    for (const auto & [key, message] : kept_) {
      found.push_back(message);
      found.back().time = from;
    }
    for (const auto & message : messages_) {
      if (message.time >= from) {
        found.push_back(message);
      }
    }
    std::stable_sort(
      found.begin(), found.end(), [](const auto & a, const auto & b) {return a.time < b.time;});
    return found;
  }

  size_t bytes() const {return bytes_;}

private:
  void drop_old()
  {
    const auto from = (driving_ ? drive_start_ : newest_) - lead_;
    while (!messages_.empty() && (messages_.front().time < from || bytes_ > max_bytes_)) {
      if (driving_ && messages_.front().time >= from) {
        complete_ = false;
      }
      bytes_ -= messages_.front().bytes;
      messages_.pop_front();
    }
  }

  int64_t lead_;
  size_t max_bytes_;
  size_t bytes_ = 0;
  int64_t newest_ = 0;
  int64_t drive_start_ = 0;
  bool driving_ = false;
  bool complete_ = true;
  std::deque<Message<Data>> messages_;
  std::map<std::pair<std::string, std::string>, Message<Data>> kept_;
};

}  // namespace reprise
