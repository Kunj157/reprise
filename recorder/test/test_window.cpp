#include "../src/window.hpp"
#include "check.hpp"

using reprise::Message;
using Window = reprise::Window<int>;

constexpr int64_t SECOND = 1'000'000'000;

Message<int> scan(int64_t second, size_t bytes = 1)
{
  return {"/scan", second * SECOND, static_cast<int>(second), bytes};
}

void between_drives_only_the_last_moments_stay()
{
  Window window(5 * SECOND, 1000);
  for (int64_t second = 0; second <= 100; ++second) {
    window.push(scan(second));
  }
  CHECK(window.bytes() == 6);
}

void a_drive_stays_from_the_moments_before_it_to_its_end()
{
  Window window(5 * SECOND, 1000);
  for (int64_t second = 0; second <= 100; ++second) {
    if (second == 20) {
      window.start_drive(20 * SECOND);
    }
    window.push(scan(second));
  }
  const auto drive = window.drive();
  CHECK(drive.front().data == 15);
  CHECK(drive.back().data == 100);
  CHECK(drive.size() == 86);
  CHECK(window.complete());
  window.end_drive();
  CHECK(window.bytes() == 6);
}

void the_map_stays_although_it_came_long_ago()
{
  Window window(5 * SECOND, 1000);
  window.keep({"/map", 0, 1, 1});
  window.keep({"/map", 1, 2, 1});
  window.keep({"/tf_static", 0, 3, 1}, "scanner");
  for (int again = 0; again < 200; ++again) {
    window.keep({"/tf_static", 0, 4, 1}, "wheel");
  }
  for (int64_t second = 0; second <= 100; ++second) {
    window.push(scan(second));
  }
  window.start_drive(100 * SECOND);
  const auto drive = window.drive();
  CHECK(drive.size() == 3 + 6);
  CHECK(drive[0].topic == "/map" && drive[0].data == 2);
  CHECK(drive[0].time == 95 * SECOND);
  CHECK(drive[1].data == 3 && drive[2].data == 4);
}

void a_drive_that_is_too_large_loses_its_start_and_says_so()
{
  Window window(5 * SECOND, 50);
  window.start_drive(0);
  for (int64_t second = 0; second <= 49; ++second) {
    window.push(scan(second));
  }
  CHECK(window.complete());
  window.push(scan(50));
  CHECK(!window.complete());
  CHECK(window.bytes() == 50);
  window.start_drive(50 * SECOND);
  CHECK(window.complete());
}

void a_clock_that_starts_again_during_a_drive_loses_only_the_old_times()
{
  Window window(5 * SECOND, 1000);
  window.keep({"/map", 100 * SECOND, 1, 1});
  window.start_drive(100 * SECOND);
  window.push(scan(100));
  window.reset();
  window.push(scan(1));
  window.start_drive(1 * SECOND);
  window.push(scan(2));
  const auto drive = window.drive();
  CHECK(drive.size() == 3);
  CHECK(drive[0].topic == "/map" && drive[1].data == 1 && drive[2].data == 2);
}

void no_message_gets_a_time_before_zero()
{
  Window window(5 * SECOND, 1000);
  window.keep({"/map", 0, 1, 1});
  window.start_drive(2 * SECOND);
  CHECK(window.drive().front().time == 0);
}

int main()
{
  no_message_gets_a_time_before_zero();
  between_drives_only_the_last_moments_stay();
  a_drive_stays_from_the_moments_before_it_to_its_end();
  the_map_stays_although_it_came_long_ago();
  a_drive_that_is_too_large_loses_its_start_and_says_so();
  a_clock_that_starts_again_during_a_drive_loses_only_the_old_times();
}
