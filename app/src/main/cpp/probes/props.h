#pragma once

#include "probes/signal.h"

namespace droidtells {

// Appends one prop.<name> signal per system property NativeCollector expects. A missing or empty
// property is absent.
void collect_props(RawSignals& out);

}  // namespace droidtells
