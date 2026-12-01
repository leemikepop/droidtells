#pragma once

#include "probes/signal.h"

namespace droidtells {

// Appends native.compiled_abi, native.uname.{sysname,release,machine}, native.hwcap,
// native.maps.translators (comma-joined) and native.device_api_level (decimal).
void collect_abi(RawSignals& out);

}  // namespace droidtells
