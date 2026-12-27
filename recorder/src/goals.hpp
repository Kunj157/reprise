// Follow the goals of an action server through its status messages. No ROS here.
#pragma once

#include <algorithm>
#include <cstdint>
#include <optional>
#include <set>
#include <string>
#include <utility>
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

inline bool has_ended(Status status)
{
  return status == Status::succeeded || status == Status::canceled || status == Status::aborted;
}

/// A goal started, or it ended with this status.
struct GoalEvent
{
  Status status;
  int64_t accepted;

  bool started() const {return !has_ended(status);}
};

/// The server works on one goal at a time. A new goal that arrives before the end of the old one replaces
/// it. The server then aborts the old goal, but that is no failure, so nothing says so here.
class GoalFollower
{
public:
  std::vector<GoalEvent> update(std::vector<Goal> goals)
  {
    std::stable_sort(
      goals.begin(), goals.end(), [](const auto & a, const auto & b) {return a.accepted < b.accepted;});
    std::vector<GoalEvent> events;
    for (const auto & goal : goals) {
      if (current_ == goal.id && has_ended(goal.status)) {
        events.push_back({goal.status, goal.accepted});
        current_.reset();
      }
    }
    std::set<std::string> known;
    for (const auto & goal : goals) {
      known.insert(goal.id);
      const bool old = known_.count(goal.id) || (first_ && has_ended(goal.status));
      if (old || goal.status == Status::unknown) {
        continue;
      }
      events.push_back({Status::accepted, goal.accepted});
      current_ = goal.id;
      if (has_ended(goal.status)) {
        // The goal ended so fast that no message showed it active.
        events.push_back({goal.status, goal.accepted});
        current_.reset();
      }
    }
    known_ = std::move(known);
    first_ = false;
    return events;
  }

private:
  bool first_ = true;
  std::optional<std::string> current_;
  std::set<std::string> known_;
};

}  // namespace reprise
