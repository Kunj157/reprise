// Keep the last moments of a robot in memory, and write them to a file when a goal fails.

#include <algorithm>
#include <chrono>
#include <ctime>
#include <filesystem>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "action_msgs/msg/goal_status_array.hpp"
#include "geometry_msgs/msg/pose_stamped.hpp"
#include "nav_msgs/msg/path.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rosbag2_cpp/writer.hpp"
#include "rosbag2_storage/storage_options.hpp"
#include "rosbag2_storage/topic_metadata.hpp"
#include "std_msgs/msg/string.hpp"

#include "goals.hpp"
#include "window.hpp"

namespace fs = std::filesystem;
using namespace std::chrono_literals;

namespace reprise
{

const std::map<Status, std::string> RESULTS{
  {Status::succeeded, "succeeded"}, {Status::canceled, "canceled"}, {Status::aborted, "aborted"}};

class Recorder : public rclcpp::Node
{
public:
  Recorder()
  : Node("reprise_recorder"),
    topics_(declare_parameter<std::vector<std::string>>(
        "topics", {"/scan", "/odom", "/tf", "/tf_static", "/map", "/cmd_vel", "/behavior_tree_log"})),
    folder_(declare_parameter<std::string>("folder", "recordings")),
    settings_(declare_parameter<std::string>("settings_file", "")),
    results_(declare_parameter<std::vector<std::string>>("results", {"aborted"})),
    min_free_(static_cast<uintmax_t>(declare_parameter<int>("min_free_megabytes", 1000)) * MEGABYTE),
    window_(
      rclcpp::Duration::from_seconds(declare_parameter<double>("seconds_before", 5.0)).nanoseconds(),
      static_cast<size_t>(declare_parameter<int>("max_megabytes", 200)) * MEGABYTE)
  {
    const auto action = declare_parameter<std::string>("action", "/navigate_to_pose");
    const auto plan = declare_parameter<std::string>("plan_topic", "/plan");
    if (!settings_.empty() && !fs::is_regular_file(settings_)) {
      throw std::runtime_error("settings_file does not exist: " + settings_.string());
    }
    status_ = create_subscription<action_msgs::msg::GoalStatusArray>(
      action + "/_action/status", rclcpp::QoS(10).reliable().transient_local(),
      [this](const action_msgs::msg::GoalStatusArray & message) {on_status(message);});
    // Nav2 does not publish the goal itself. The path of the planner ends there.
    plan_ = create_subscription<nav_msgs::msg::Path>(
      plan, rclcpp::QoS(10), [this](const nav_msgs::msg::Path & path) {
        if (!path.poses.empty()) {
          goal_ = path.poses.back();
          goal_->header.frame_id = path.header.frame_id;
        }
      });
    search_ = create_wall_timer(1s, [this] {subscribe();});
  }

private:
  static constexpr size_t MEGABYTE = 1024 * 1024;
  using Data = std::shared_ptr<rclcpp::SerializedMessage>;

  /// Topics can appear at any time. The recorder follows the settings of their publishers.
  void subscribe()
  {
    for (const auto & topic : topics_) {
      const auto publishers = get_publishers_info_by_topic(topic);
      if (types_.count(topic) || publishers.empty()) {
        continue;
      }
      const auto all = [&publishers](auto test) {
          return std::all_of(publishers.begin(), publishers.end(), test);
        };
      const bool reliable = all([](const auto & publisher) {
            return publisher.qos_profile().reliability() == rclcpp::ReliabilityPolicy::Reliable;
          });
      const bool kept = all([](const auto & publisher) {
            return publisher.qos_profile().durability() == rclcpp::DurabilityPolicy::TransientLocal;
          });
      auto qos = rclcpp::QoS(1000);
      reliable ? qos.reliable() : qos.best_effort();
      if (kept) {
        qos.transient_local();
      }
      const auto type = publishers.front().topic_type();
      // Each program sends its own fixed transforms. Of the other kept topics, only the last message counts.
      const size_t count = topic == "/tf_static" ? 100 : 1;
      subscriptions_.push_back(create_generic_subscription(
          topic, type, qos, [this, topic, kept, count](Data data) {
            Message<Data> message{topic, now().nanoseconds(), data, data->size()};
            kept ? window_.keep(std::move(message), count) : window_.push(std::move(message));
          }));
      types_.emplace(topic, std::make_pair(type, qos));
      RCLCPP_INFO(get_logger(), "Records %s", topic.c_str());
    }
  }

  void on_status(const action_msgs::msg::GoalStatusArray & message)
  {
    std::vector<Goal> goals;
    for (const auto & status : message.status_list) {
      const auto & id = status.goal_info.goal_id.uuid;
      goals.push_back(
        {std::string(id.begin(), id.end()), rclcpp::Time(status.goal_info.stamp).nanoseconds(),
          static_cast<Status>(status.status)});
    }
    const auto change = goals_.update(goals);
    if (change.ended) {
      end_ = {*change.ended, now()};
      // The last steps of the behaviour tree can arrive after the result.
      late_ = create_wall_timer(1s, [this] {finish();});
    }
    if (change.started) {
      finish();
      start_ = now();
      goal_.reset();
      window_.start_drive(start_.nanoseconds());
    }
  }

  void finish()
  {
    if (late_) {
      late_->cancel();
    }
    if (!end_) {
      return;
    }
    const auto [status, time] = *end_;
    end_.reset();
    const auto & result = RESULTS.at(status);
    if (std::find(results_.begin(), results_.end(), result) != results_.end()) {
      try {
        save(result, time);
      } catch (const std::exception & error) {
        // A full disk or a missing folder must not stop the recorder.
        RCLCPP_ERROR(get_logger(), "Could not save the drive: %s", error.what());
      }
    }
    window_.end_drive();
  }

  void save(const std::string & result, const rclcpp::Time & time)
  {
    // A reader never sees a recording that is only half written: it gets its name at the end.
    const auto unfinished = folder_ / "unfinished";
    fs::create_directories(unfinished);
    if (fs::space(folder_).available < min_free_) {
      throw std::runtime_error("the disk has less free space than min_free_megabytes");
    }
    const auto name = free_name();
    fs::remove_all(unfinished / name);
    {
      rosbag2_cpp::Writer writer;
      rosbag2_storage::StorageOptions storage;
      storage.uri = (unfinished / name).string();
      storage.storage_id = "mcap";
      writer.open(storage);
      for (const auto & [topic, type] : types_) {
        writer.create_topic({0, topic, type.first, "cdr", {type.second}, ""});
      }
      for (const auto & message : window_.drive()) {
        writer.write(
          message.data, message.topic, types_.at(message.topic).first,
          rclcpp::Time(message.time, RCL_ROS_TIME));
      }
      if (goal_) {
        writer.write(*goal_, "/reprise/goal", start_);
      } else {
        RCLCPP_WARN(get_logger(), "Nav2 found no path in this drive, so its goal is not known.");
      }
      writer.write(std_msgs::msg::String().set__data(result), "/reprise/result", time);
      writer.close();
    }
    if (!settings_.empty()) {
      fs::copy_file(settings_, unfinished / name / "nav2.yaml");
    }
    fs::rename(unfinished / name, folder_ / name);
    if (!window_.complete()) {
      RCLCPP_WARN(get_logger(), "The start of the drive is lost. Set a larger max_megabytes.");
    }
    RCLCPP_INFO(get_logger(), "Saved %s", (folder_ / name).c_str());
  }

  std::string free_name() const
  {
    const auto seconds = std::time(nullptr);
    std::tm utc{};
    gmtime_r(&seconds, &utc);
    char text[32];
    std::strftime(text, sizeof(text), "drive_%Y%m%dT%H%M%SZ", &utc);
    std::string name = text;
    for (int number = 2; fs::exists(folder_ / name); ++number) {
      name = std::string(text) + "_" + std::to_string(number);
    }
    return name;
  }

  std::vector<std::string> topics_;
  fs::path folder_;
  fs::path settings_;
  std::vector<std::string> results_;
  uintmax_t min_free_;
  Window<Data> window_;
  GoalFollower goals_;
  std::map<std::string, std::pair<std::string, rclcpp::QoS>> types_;
  rclcpp::Time start_{0, 0, RCL_ROS_TIME};
  std::optional<geometry_msgs::msg::PoseStamped> goal_;
  std::optional<std::pair<Status, rclcpp::Time>> end_;
  std::vector<rclcpp::GenericSubscription::SharedPtr> subscriptions_;
  rclcpp::Subscription<action_msgs::msg::GoalStatusArray>::SharedPtr status_;
  rclcpp::Subscription<nav_msgs::msg::Path>::SharedPtr plan_;
  rclcpp::TimerBase::SharedPtr search_;
  rclcpp::TimerBase::SharedPtr late_;
};

}  // namespace reprise

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<reprise::Recorder>());
  rclcpp::shutdown();
}
