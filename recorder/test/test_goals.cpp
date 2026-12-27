#include "../src/goals.hpp"
#include "check.hpp"

using reprise::GoalFollower;
using reprise::Status;

void a_goal_starts_once_and_ends_once()
{
  GoalFollower goals;
  const auto start = goals.update({{"a", 1, Status::accepted}});
  CHECK(start.size() == 1 && start[0].started() && start[0].accepted == 1);
  CHECK(goals.update({{"a", 1, Status::executing}}).empty());
  const auto end = goals.update({{"a", 1, Status::aborted}});
  CHECK(end.size() == 1 && end[0].status == Status::aborted);
  CHECK(goals.update({{"a", 1, Status::aborted}}).empty());
}

void a_goal_that_ended_before_the_recorder_started_is_no_news()
{
  GoalFollower goals;
  CHECK(goals.update({{"a", 1, Status::aborted}}).empty());
  CHECK(goals.update({{"a", 1, Status::aborted}, {"b", 2, Status::accepted}}).size() == 1);
}

void a_goal_that_fails_at_once_is_a_failure()
{
  GoalFollower goals;
  goals.update({});
  const auto events = goals.update({{"a", 1, Status::aborted}});
  CHECK(events.size() == 2 && events[0].started() && events[1].status == Status::aborted);
}

void a_new_goal_replaces_the_old_one_and_that_is_no_failure()
{
  GoalFollower goals;
  goals.update({{"a", 1, Status::executing}});
  // Both goals can have the same time, because a simulated clock moves in steps.
  CHECK(goals.update({{"a", 1, Status::executing}, {"b", 1, Status::accepted}}).size() == 1);
  CHECK(goals.update({{"a", 1, Status::executing}, {"b", 1, Status::executing}}).empty());
  CHECK(goals.update({{"a", 1, Status::aborted}, {"b", 1, Status::executing}}).empty());
  const auto end = goals.update({{"a", 1, Status::aborted}, {"b", 1, Status::succeeded}});
  CHECK(end.size() == 1 && end[0].status == Status::succeeded);
}

void the_old_goal_does_not_start_again_when_the_new_one_ends_first()
{
  GoalFollower goals;
  goals.update({{"a", 1, Status::executing}});
  goals.update({{"a", 1, Status::executing}, {"b", 2, Status::executing}});
  CHECK(goals.update({{"a", 1, Status::executing}, {"b", 2, Status::aborted}}).size() == 1);
  CHECK(goals.update({{"a", 1, Status::executing}, {"b", 2, Status::aborted}}).empty());
}

void a_failure_and_the_next_goal_can_come_in_one_message()
{
  GoalFollower goals;
  goals.update({{"a", 1, Status::executing}});
  const auto events = goals.update({{"b", 2, Status::accepted}, {"a", 1, Status::aborted}});
  CHECK(events.size() == 2);
  CHECK(events[0].status == Status::aborted && events[0].accepted == 1);
  CHECK(events[1].started() && events[1].accepted == 2);
}

void an_unknown_status_is_no_end()
{
  GoalFollower goals;
  goals.update({{"a", 1, Status::executing}});
  CHECK(goals.update({{"a", 1, Status::unknown}}).empty());
  CHECK(goals.update({{"a", 1, Status::aborted}}).size() == 1);
}

int main()
{
  a_goal_starts_once_and_ends_once();
  a_goal_that_ended_before_the_recorder_started_is_no_news();
  a_goal_that_fails_at_once_is_a_failure();
  a_new_goal_replaces_the_old_one_and_that_is_no_failure();
  the_old_goal_does_not_start_again_when_the_new_one_ends_first();
  a_failure_and_the_next_goal_can_come_in_one_message();
  an_unknown_status_is_no_end();
}
