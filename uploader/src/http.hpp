// HTTP requests with libcurl.
#pragma once

#include <curl/curl.h>

#include <algorithm>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <memory>
#include <stdexcept>
#include <string>

namespace reprise
{

/// The request got no answer. A later try can work.
struct NetworkError : std::runtime_error
{
  using std::runtime_error::runtime_error;
};

struct Answer
{
  long status = 0;
  std::string body;
};

class Http
{
public:
  Http()
  : curl_(curl_easy_init(), curl_easy_cleanup)
  {
    if (!curl_) {
      throw std::runtime_error("cannot start libcurl");
    }
  }

  Answer get_or_post(const std::string & url, const std::string & token, const std::string * body)
  {
    prepare(url);
    Headers headers;
    headers.add("Authorization: Bearer " + token);
    headers.add("Content-Type: application/json");
    set(CURLOPT_HTTPHEADER, headers.list);
    if (body) {
      set(CURLOPT_POST, 1L);
      set(CURLOPT_POSTFIELDS, body->c_str());
      set(CURLOPT_POSTFIELDSIZE_LARGE, static_cast<curl_off_t>(body->size()));
    }
    // The server checks a whole recording before it answers.
    set(CURLOPT_TIMEOUT, 300L);
    return run();
  }

  /// Send one part of a file. It never holds the whole part in memory.
  Answer put(const std::string & url, const std::filesystem::path & file, std::uint64_t first, std::uint64_t size)
  {
    Part part{std::ifstream(file, std::ios::binary), size};
    if (!part.stream.seekg(static_cast<std::streamoff>(first))) {
      throw std::runtime_error("cannot read " + file.string());
    }
    prepare(url);
    set(CURLOPT_UPLOAD, 1L);
    set(CURLOPT_INFILESIZE_LARGE, static_cast<curl_off_t>(size));
    set(CURLOPT_READFUNCTION, &Http::read);
    set(CURLOPT_READDATA, &part);
    // A dead connection gives no error by itself, so 20 seconds with almost no data end it.
    set(CURLOPT_LOW_SPEED_LIMIT, 1000L);
    set(CURLOPT_LOW_SPEED_TIME, 20L);
    return run();
  }

private:
  struct Headers
  {
    curl_slist * list = nullptr;
    void add(const std::string & line) {list = curl_slist_append(list, line.c_str());}
    Headers() = default;
    Headers(const Headers &) = delete;
    Headers & operator=(const Headers &) = delete;
    ~Headers() {curl_slist_free_all(list);}
  };

  struct Part
  {
    std::ifstream stream;
    std::uint64_t left;
  };

  template<typename Value>
  void set(CURLoption option, Value value)
  {
    if (curl_easy_setopt(curl_.get(), option, value) != CURLE_OK) {
      throw std::runtime_error("this libcurl does not know an option");
    }
  }

  void prepare(const std::string & url)
  {
    curl_easy_reset(curl_.get());
    set(CURLOPT_URL, url.c_str());
    set(CURLOPT_NOSIGNAL, 1L);
    set(CURLOPT_CONNECTTIMEOUT, 10L);
    set(CURLOPT_PROTOCOLS_STR, "http,https");
  }

  Answer run()
  {
    Answer answer;
    set(CURLOPT_WRITEFUNCTION, &Http::write);
    set(CURLOPT_WRITEDATA, &answer.body);
    const auto result = curl_easy_perform(curl_.get());
    if (result != CURLE_OK) {
      throw NetworkError(curl_easy_strerror(result));
    }
    curl_easy_getinfo(curl_.get(), CURLINFO_RESPONSE_CODE, &answer.status);
    return answer;
  }

  static size_t write(char * data, size_t one, size_t count, void * body)
  {
    static_cast<std::string *>(body)->append(data, one * count);
    return one * count;
  }

  static size_t read(char * buffer, size_t one, size_t count, void * data)
  {
    auto & part = *static_cast<Part *>(data);
    const auto size = std::min<std::uint64_t>(one * count, part.left);
    part.stream.read(buffer, static_cast<std::streamsize>(size));
    if (static_cast<std::uint64_t>(part.stream.gcount()) != size) {
      return CURL_READFUNC_ABORT;
    }
    part.left -= size;
    return size;
  }

  std::unique_ptr<CURL, decltype(&curl_easy_cleanup)> curl_;
};

}  // namespace reprise
