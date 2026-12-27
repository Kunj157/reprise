#include "../src/files.hpp"

#include <cstdlib>
#include <iostream>

using namespace reprise;

#define CHECK(condition) \
  do { \
    if (!(condition)) { \
      std::cerr << __FILE__ << ":" << __LINE__ << ": " #condition "\n"; \
      return 1; \
    } \
  } while (false)

void put(const fs::path & file, const std::string & text)
{
  fs::create_directories(file.parent_path());
  std::ofstream(file) << text;
}

int main()
{
  std::string pattern = (fs::temp_directory_path() / "reprise-XXXXXX").string();
  const fs::path folder = mkdtemp(pattern.data());
  put(folder / "drive_2" / "drive_2_0.mcap", "abc");
  put(folder / "drive_1" / "drive_1_0.mcap", "");
  put(folder / "drive_0" / "drive_0_0.mcap", "");
  put(folder / "drive_0" / ANSWER, "{}");
  put(folder / "unfinished" / "drive_3" / "drive_3_0.mcap", "half");
  put(folder / "drive_4" / "metadata.yaml", "no recording");
  put(folder / "drive_5", "a file");

  auto found = waiting(folder);
  CHECK(found.size() == 2);
  CHECK(found[0].name == "drive_1");
  CHECK(found[1].file == folder / "drive_2" / "drive_2_0.mcap");

  // The sums of "abc" and of nothing, from FIPS 180-4.
  CHECK(sha256(found[1].file) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  CHECK(sha256(found[0].file) == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  CHECK(text_of(folder / "nothing").empty());

  save_answer(found[0], {{"state", "stored"}});
  CHECK(waiting(folder).size() == 1);

  Pause pause(8);
  for (const double full : {1, 2, 4, 8, 8, 8}) {
    const double seconds = pause.next();
    CHECK(seconds >= full / 2 && seconds <= full);
  }
  pause.success();
  CHECK(pause.next() <= 1);
  fs::remove_all(folder);
}
