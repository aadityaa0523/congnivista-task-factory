// Feature tests for this task. Built as a separate binary so the existing suite
// still builds and runs when the feature is missing.
#include "jsontest.h"
#include <json/json.h>
#include <cmath>
#include <cstring>
#include <limits>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

static std::deque<JsonTest::TestCaseFactory> local_;
#define JSONTEST_FIXTURE_LOCAL(FixtureType, name)                              \
  JSONTEST_FIXTURE_V2(FixtureType, name, local_)

