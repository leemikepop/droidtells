#include "probes/abi.h"

#include <android/api-level.h>
#include <sys/auxv.h>
#include <sys/utsname.h>

#include <cerrno>
#include <cstdio>
#include <cstring>

namespace droidtells {
namespace {

constexpr const char* kCompiledAbi =
#if defined(__aarch64__)
    "arm64-v8a";
#elif defined(__arm__)
    "armeabi-v7a";
#elif defined(__x86_64__)
    "x86_64";
#elif defined(__i386__)
    "x86";
#else
    "";
#endif

// Binary translators whose libraries show up in a translated process's address space.
constexpr const char* kTranslators[] = {"libndk_translation.so", "libhoudini.so", "libnb.so"};

std::string errno_message(const char* what) { return std::string(what) + ": " + std::strerror(errno); }

void collect_uname(RawSignals& out) {
    struct utsname u {};
    if (uname(&u) != 0) {
        std::string message = errno_message("uname");
        out.push_back(error("native.uname.sysname", message));
        out.push_back(error("native.uname.release", message));
        out.push_back(error("native.uname.machine", message));
        return;
    }
    auto add = [&out](const char* key, const char* value) {
        out.push_back(value[0] == '\0' ? absent(key) : present(key, value));
    };
    add("native.uname.sysname", u.sysname);
    add("native.uname.release", u.release);
    add("native.uname.machine", u.machine);
}

void collect_hwcap(RawSignals& out) {
    char buf[32];
    std::snprintf(buf, sizeof buf, "0x%lx", getauxval(AT_HWCAP));
    out.push_back(present("native.hwcap", buf));
}

void collect_translators(RawSignals& out) {
    FILE* maps = std::fopen("/proc/self/maps", "re");
    if (maps == nullptr) {
        out.push_back(error("native.maps.translators", errno_message("open /proc/self/maps")));
        return;
    }
    std::vector<std::string> found;
    char line[4096];
    while (std::fgets(line, sizeof line, maps) != nullptr) {
        line[std::strcspn(line, "\n")] = '\0';
        const char* path = std::strchr(line, '/');
        if (path == nullptr) continue;
        const char* base = std::strrchr(path, '/') + 1;
        for (const char* name : kTranslators) {
            if (std::strcmp(base, name) != 0) continue;
            bool seen = false;
            for (const auto& f : found) seen = seen || f == name;
            if (!seen) found.emplace_back(name);
        }
    }
    std::fclose(maps);

    std::string joined;
    for (const auto& f : found) {
        if (!joined.empty()) joined += ',';
        joined += f;
    }
    // An empty list is still a present value; NativeCollector turns "" into [].
    out.push_back({"native.maps.translators", "present", joined});
}

void collect_api_level(RawSignals& out) {
    int level = android_get_device_api_level();
    if (level < 0) {
        out.push_back(error("native.device_api_level", "android_get_device_api_level returned -1"));
    } else {
        out.push_back(present("native.device_api_level", std::to_string(level)));
    }
}

}  // namespace

void collect_abi(RawSignals& out) {
    if (kCompiledAbi[0] == '\0') {
        out.push_back(error("native.compiled_abi", "unknown target architecture"));
    } else {
        out.push_back(present("native.compiled_abi", kCompiledAbi));
    }
    collect_uname(out);
    collect_hwcap(out);
    collect_translators(out);
    collect_api_level(out);
}

}  // namespace droidtells
