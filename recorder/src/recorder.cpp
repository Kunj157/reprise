// Keep the last moments of a robot in memory, and write them to a file when a goal fails.

#include <algorithm>
#include <chrono>
#include <ctime>
#include <filesystem>
#include <map>
#include <memory>
#include <optional>
#include <stdexcept>
#include <set>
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
#include "tf2_msgs/msg/tf_message.hpp"

#include "goals.hpp"
#include "window.hpp"

namespace fs = std::filesystem;
using namespace std::chrono_literals;

namespace reprise
{

// Each of these comes only once from its publisher, so it must not get too old.
const std::set<std::string> KEPT{"/map", "/tf_static"};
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
          path_end_ = path.poses.back();
          path_end_->header.frame_id = path.header.frame_id;
          path_time_ = now();
        }
      });
    search_ = create_wall_timer(1s, [this] {subscribe();});
  }

  /// Save a drive that failed in the last second. Call it once more before the program ends.
  void finish()
  {
    if (late_) {
      late_->cancel();
    }
    if (!end_) {
      return;
    }
    const auto end = *std::exchange(end_, std::nullopt);
    if (std::find(results_.begin(), results_.end(), end.result) != results_.end()) {
      try {
        save(end);
      } catch (const std::exception & error) {
        // A full disk or a missing folder must not stop the recorder.
        RCLCPP_ERROR(get_logger(), "Could not save the drive: %s", error.what());
      }
    }
    window_.end_drive();
  }

private:
  static constexpr size_t MEGABYTE = 1024 * 1024;
  using Data = std::shared_ptr<rclcpp::SerializedMessage>;

  struct End
  {
    std::string result;
    rclcpp::Time time;
    std::optional<geometry_msgs::msg::PoseStamped> goal;
  };

  struct Topic
  {
    std::string type;
    rclcpp::QoS qos;
    rclcpp::GenericSubscription::SharedPtr subscription;
  };

  void subscribe()
  {
    for (const auto & name : topics_) {
      try {
        subscribe(name);
      } catch (const std::exception & error) {
        // For example, the package of the message type is not installed. The other topics still count.
        if (failed_.insert(name).second) {
          RCLCPP_ERROR(get_logger(), "Cannot record %s: %s", name.c_str(), error.what());
        }
      }
    }
  }

  /// Publishers can appear at any time. A subscription that asks for more than one of them offers gets
  /// nothing from it, so it asks only for what all of them offer.
  void subscribe(const std::string & name)
  {
    const auto publishers = get_publishers_info_by_topic(name);
    if (publishers.empty()) {
      return;
    }
    auto qos = rclcpp::QoS(1000).reliable().transient_local();
    for (const auto & publisher : publishers) {
      if (publisher.qos_profile().reliability() != rclcpp::ReliabilityPolicy::Reliable) {
        qos.best_effort();
      }
      if (publisher.qos_profile().durability() != rclcpp::DurabilityPolicy::TransientLocal) {
        qos.durability_volatile();
      }
    }
    const auto old = subscribed_.find(name);
    if (old != subscribed_.end() && old->second.qos == qos) {
      return;
    }
    const auto type = publishers.front().topic_type();
    auto subscription = create_generic_subscription(
      name, type, qos, [this, name](Data data) {on_message(name, std::move(data));});
    subscribed_.insert_or_assign(name, Topic{type, qos, subscription});
    RCLCPP_INFO(get_logger(), "Records %s", name.c_str());
  }

  void on_message(const std::string & topic, Data data)
  {
    follow_clock();
    const auto bytes = data->size();
    Message<Data> message{topic, now().nanoseconds(), std::move(data), bytes};
    if (topic == "/tf_static") {
      // Each program sends its own transforms, so the names of the frames say what a message replaces.
      tf2_msgs::msg::TFMessage transforms;
      rclcpp::Serialization<tf2_msgs::msg::TFMessage>().deserialize_message(message.data.get(), &transforms);
      std::string frames;
      for (const auto & transform : transforms.transforms) {
        frames += transform.child_frame_id + "\n";
      }
      window_.keep(std::move(message), frames);
    } else if (KEPT.count(topic)) {
      window_.keep(std::move(message));
    } else {
      window_.push(std::move(message));
    }
  }

  /// A simulation can start again at time zero. Everything from before then has a wrong time.
  void follow_clock()
  {
    const auto time = now();
    if (time < clock_ - rclcpp::Duration(1s)) {
      RCLCPP_WARN(get_logger(), "The clock went back. The recorder starts again.");
      finish();
      window_.reset();
      goals_ = GoalFollower();
      path_end_.reset();
    }
    clock_ = time;
  }

  void on_status(const action_msgs::msg::GoalStatusArray & message)
  {
    follow_clock();
    std::vector<Goal> goals;
    for (const auto & status : message.status_list) {
      const auto & id = status.goal_info.goal_id.uuid;
      goals.push_back(
        {std::string(id.begin(), id.end()), rclcpp::Time(status.goal_info.stamp).nanoseconds(),
          static_cast<Status>(status.status)});
    }
    for (const auto & event : goals_.update(std::move(goals))) {
      if (event.started()) {
        finish();
        start_ = rclcpp::Time(std::min(event.accepted, now().nanoseconds()), RCL_ROS_TIME);
        window_.start_drive(start_.nanoseconds());
      } else {
        // A path from before this drive belongs to another goal.
        const bool known = path_end_ && path_time_ >= start_;
        end_ = End{RESULTS.at(event.status), now(), known ? path_end_ : std::nullopt};
        // The last steps of the behaviour tree can arrive after the result.
        late_ = create_wall_timer(1s, [this] {finish();});
      }
    }
  }

  void save(const End & end)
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
      for (const auto & [name, topic] : subscribed_) {
        writer.create_topic({0, name, topic.type, "cdr", {topic.qos}, ""});
      }
      for (const auto & message : window_.drive()) {
        writer.write(
          message.data, message.topic, subscribed_.at(message.topic).type,
          rclcpp::Time(message.time, RCL_ROS_TIME));
      }
      if (end.goal) {
        writer.write(*end.goal, "/reprise/goal", start_);
      } else {
        RCLCPP_WARN(get_logger(), "Nav2 found no path in this drive, so its goal is not known.");
      }
      writer.write(std_msgs::msg::String().set__data(end.result), "/reprise/result", end.time);
      writer.close();
    }
    if (!settings_.empty()) {
      std::error_code error;
      if (!fs::copy_file(settings_, unfinished / name / "nav2.yaml", error)) {
        // The recording is worth more than its settings.
        RCLCPP_ERROR(get_logger(), "Could not copy the Nav2 settings: %s", error.message().c_str());
      }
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
  std::map<std::string, Topic> subscribed_;
  std::set<std::string> failed_;
  rclcpp::Time clock_{0, 0, RCL_ROS_TIME};
  rclcpp::Time start_{0, 0, RCL_ROS_TIME};
  std::optional<geometry_msgs::msg::PoseStamped> path_end_;
  rclcpp::Time path_time_{0, 0, RCL_ROS_TIME};
  std::optional<End> end_;
  rclcpp::Subscription<action_msgs::msg::GoalStatusArray>::SharedPtr status_;
  rclcpp::Subscription<nav_msgs::msg::Path>::SharedPtr plan_;
  rclcpp::TimerBase::SharedPtr search_;
  rclcpp::TimerBase::SharedPtr late_;
};

}  // namespace reprise

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  const auto recorder = std::make_shared<reprise::Recorder>();
  rclcpp::spin(recorder);
  recorder->finish();
  rclcpp::shutdown();
}
