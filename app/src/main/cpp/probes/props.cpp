#include "probes/props.h"

#include <sys/system_properties.h>

namespace droidtells {
namespace {

constexpr const char* kProps[] = {
    "ro.product.first_api_level",
    "ro.product.cpu.abilist",
    "ro.dalvik.vm.isa.arm",
    "ro.dalvik.vm.isa.arm64",
    "ro.enable.native.bridge.exec",
    "ro.dalvik.vm.native.bridge",
    "ro.build.fingerprint",
    "ro.system.build.fingerprint",
    "ro.vendor.build.fingerprint",
    "ro.odm.build.fingerprint",
    "ro.product.build.fingerprint",
    // Build coherence v2 (docs/notes/partition-rule-firmware-study.md). ro.bootimage.* and
    // ro.odm.build.* ids are deliberately not read: apps cannot read them.
    "ro.system_ext.build.fingerprint",
    "ro.vendor_dlkm.build.fingerprint",
    "ro.odm_dlkm.build.fingerprint",
    "ro.system_dlkm.build.fingerprint",
    "ro.product.vendor.device",
    "ro.product.odm.device",
    "ro.system.build.id",
    "ro.system_ext.build.id",
    "ro.product.build.id",
    "ro.vendor.build.version.release",
    "ro.vendor.build.id",
    "ro.board.api_level",
    "ro.board.first_api_level",
    "ro.vendor.api_level",
    "ro.build.version.release_or_codename",
};

// Read-only properties may be longer than PROP_VALUE_MAX; for those __system_property_get()
// returns this placeholder instead of the value, so re-read them through the callback API.
constexpr const char kLongPropertyPlaceholder[] = "Must use __system_property_read_callback()";

std::string read_long_property(const char* name) {
    const prop_info* info = __system_property_find(name);
    if (info == nullptr) return {};
    std::string value;
    __system_property_read_callback(
        info,
        [](void* cookie, const char*, const char* v, uint32_t) { *static_cast<std::string*>(cookie) = v; },
        &value);
    return value;
}

std::string read_property(const char* name) {
    char value[PROP_VALUE_MAX] = {};
    int length = __system_property_get(name, value);
    if (length <= 0) return {};
    std::string result(value, static_cast<size_t>(length));
    if (result.rfind(kLongPropertyPlaceholder, 0) == 0) return read_long_property(name);
    return result;
}

}  // namespace

void collect_props(RawSignals& out) {
    for (const char* name : kProps) {
        std::string key = std::string("prop.") + name;
        std::string value = read_property(name);
        out.push_back(value.empty() ? absent(std::move(key)) : present(std::move(key), std::move(value)));
    }
}

}  // namespace droidtells
