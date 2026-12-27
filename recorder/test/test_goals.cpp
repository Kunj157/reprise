#include "../src/goals.hpp"
#include "check.hpp"

using reprise::GoalFollower;
using reprise::Status;

void a_goal_starts_once_and_ends_once()
{
  GoalFollower goals;
  CHECK(goals.update({{"a", 1, Status::accepted}}).started);
  CHECK(!goals.update({{"a", 1, Status::executing}}).started);
  const auto end = goals.update({{"a", 1, Status::aborted}});
  CHECK(end.ended == Status::aborted && !end.started);
  CHECK(!goals.update({{"a", 1, Status::aborted}}).ended);
}

void a_goal_that_ended_before_the_recorder_started_is_no_news()
{
  GoalFollower goals;
  const auto change = goals.update({{"a", 1, Status::aborted}});
  CHECK(!change.started && !change.ended);
}

void a_new_goal_replaces_the_old_one_and_that_is_no_failure()
{
  GoalFollower goals;
  goals.update({{"a", 1, Status::executing}});
  CHECK(goals.update({{"a", 1, Status::executing}, {"b", 2, Status::accepted}}).started);
  CHECK(!goals.update({{"a", 1, Status::executing}, {"b", 2, Status::executing}}).started);
  const auto change = goals.update({{"a", 1, Status::aborted}, {"b", 2, Status::executing}});
  CHECK(!change.started && !change.ended);
  CHECK(goals.update({{"a", 1, Status::aborted}, {"b", 2, Status::succeeded}}).ended == Status::succeeded);
}

void both_changes_can_come_in_one_message()
{
  GoalFollower goals;
  goals.update({{"a", 1, Status::executing}});
  const auto replaced = goals.update({{"a", 1, Status::aborted}, {"b", 2, Status::executing}});
  CHECK(replaced.started && !replaced.ended);
  const auto next = goals.update({{"b", 2, Status::succeeded}, {"c", 3, Status::accepted}});
  CHECK(next.started && next.ended == Status::succeeded);
}

int main()
{
  a_goal_starts_once_and_ends_once();
  a_goal_that_ended_before_the_recorder_started_is_no_news();
  a_new_goal_replaces_the_old_one_and_that_is_no_failure();
  both_changes_can_come_in_one_message();
}
