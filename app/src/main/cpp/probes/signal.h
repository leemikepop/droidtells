#pragma once

#include <string>
#include <utility>
#include <vector>

namespace droidtells {

// One collected value, flattened by jni_entry.cpp into the [key, status, value] triple that
// NativeCollector decodes. For "error" the value is the message.
struct RawSignal {
    std::string key;
    std::string status;  // "present" | "absent" | "error"
    std::string value;
};

using RawSignals = std::vector<RawSignal>;

inline RawSignal present(std::string key, std::string value) {
    return {std::move(key), "present", std::move(value)};
}

inline RawSignal absent(std::string key) { return {std::move(key), "absent", ""}; }

inline RawSignal error(std::string key, std::string message) {
    return {std::move(key), "error", std::move(message)};
}

}  // namespace droidtells
