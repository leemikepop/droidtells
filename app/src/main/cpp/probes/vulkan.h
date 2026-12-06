#pragma once

#include <string>
#include <vector>

namespace droidtells {

// Result of the Vulkan probe, flattened for GpuCollector.decodeVulkan:
// [status, message, (name, type, vendor_id, device_id, api_version) * n], integers in decimal.
// status is "present" (n >= 1), "absent" (no loader or no device) or "error" (message set).
std::vector<std::string> collect_vulkan();

}  // namespace droidtells
