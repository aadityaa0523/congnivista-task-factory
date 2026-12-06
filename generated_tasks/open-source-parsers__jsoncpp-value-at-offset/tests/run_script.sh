#!/bin/bash
# Rebuild /app and run every registered test, one process per test, printing
#   RESULT <binary>::<Fixture/name> PASSED|FAILED
# Runs only the binaries that exist in the current tree, so the regression suite
# still runs when the feature test binary cannot be built (feature absent).
cd /app || exit 1
# Fresh build directory: nothing a solver leaves in /app/build (binaries, objects, cache) is trusted.
B=/tmp/grade-build
rm -rf "$B"
if ! cmake -S . -B "$B" -DCMAKE_BUILD_TYPE=Release -DJSONCPP_WITH_POST_BUILD_UNITTEST=OFF      -DJSONCPP_WITH_PKGCONFIG_SUPPORT=OFF -DJSONCPP_WITH_CMAKE_PACKAGE=OFF      -DBUILD_SHARED_LIBS=OFF -DBUILD_STATIC_LIBS=ON -DBUILD_OBJECT_LIBS=OFF > /tmp/configure.log 2>&1; then
  echo "BUILD_FAILED jsoncpp_test"; tail -40 /tmp/configure.log
  exit 0
fi

run_binary() {  # $1 = target name, $2 = id prefix
  local exe="$B/bin/$1"
  [ -x "$exe" ] || return 0
  "$exe" --list-tests > /tmp/tests_$1.txt 2>/dev/null || true
  while IFS= read -r t; do
    [ -z "$t" ] && continue
    if timeout 120 "$exe" --test "$t" --test-auto > /dev/null 2>&1; then
      echo "RESULT $2::$t PASSED"
    else
      echo "RESULT $2::$t FAILED"
    fi
  done < /tmp/tests_$1.txt
}

if ! cmake --build "$B" --target jsoncpp_test -j"$(nproc)" > /tmp/build_main.log 2>&1; then
  echo "BUILD_FAILED jsoncpp_test"; tail -40 /tmp/build_main.log
  exit 0
fi
run_binary jsoncpp_test jsoncpp_test

if grep -q jsoncpp_feature_test src/test_lib_json/CMakeLists.txt; then
    if cmake --build "$B" --target jsoncpp_feature_test -j"$(nproc)" > /tmp/build_feature.log 2>&1; then
    run_binary jsoncpp_feature_test feature
  else
    echo "BUILD_FAILED jsoncpp_feature_test"; tail -40 /tmp/build_feature.log
  fi
fi
