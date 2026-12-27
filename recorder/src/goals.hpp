// Follow the goals of an action server through its status messages. No ROS here.
#pragma once

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace reprise
{

// The numbers of action_msgs/msg/GoalStatus.
enum class Status : int8_t { unknown, accepted, executing, canceling, succeeded, canceled, aborted };

struct Goal
{
  std::string id;
  int64_t accepted;  // when the server took the goal
  Status status;
};

inline bool is_active(Status status)
{
  return status == Status::accepted || status == Status::executing || status == Status::canceling;
}

class GoalFollower
{
public:
  struct Change
  {
    bool started = false;
    std::optional<Status> ended;  // the end of the goal before
  };

  /// A new goal replaces the old one. The server then aborts the old goal, but that is no failure.
  Change update(const std::vector<Goal> & goals)
  {
    Change change;
    if (current_) {
      for (const auto & goal : goals) {
        if (goal.id == current_->id && !is_active(goal.status)) {
          change.ended = goal.status;
        }
      }
    }
    const Goal * newest = nullptr;
    for (const auto & goal : goals) {
      const bool newer = !current_ || goal.accepted > current_->accepted;
      if (is_active(goal.status) && newer && goal.id != last_ &&
        (!newest || goal.accepted > newest->accepted))
      {
        newest = &goal;
      }
    }
    if (newest) {
      change.started = true;
      if (change.ended == Status::aborted) {
        change.ended.reset();
      }
      current_ = *newest;
    } else if (change.ended) {
      last_ = current_->id;
      current_.reset();
    }
    return change;
  }

private:
  std::optional<Goal> current_;
  std::string last_;
};

}  // namespace reprise
