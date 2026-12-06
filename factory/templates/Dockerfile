FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends g++ cmake make git python3 ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# jsoncpp at the exact base commit (tag 1.9.8). Fetching by SHA pins the content.
ARG BASE_COMMIT=8519b8381f3c741ad1421f88237b1deda0b11412
RUN git init -q /src && cd /src \
 && git fetch -q --depth 1 https://github.com/open-source-parsers/jsoncpp.git "$BASE_COMMIT" \
 && git checkout -q FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "$BASE_COMMIT" \
 && mkdir /app && git archive HEAD | tar -x -C /app && rm -rf /src

# Fresh history: one commit at base, so patches apply with `git apply` and no upstream future leaks in.
WORKDIR /app
RUN git init -q && git add -A \
 && git -c user.name=base -c user.email=base@localhost commit -qm "jsoncpp ${BASE_COMMIT}"

# Pre-build so grading only recompiles what a patch touches.
RUN cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DJSONCPP_WITH_POST_BUILD_UNITTEST=OFF \
      -DJSONCPP_WITH_PKGCONFIG_SUPPORT=OFF -DJSONCPP_WITH_CMAKE_PACKAGE=OFF \
      -DBUILD_SHARED_LIBS=OFF -DBUILD_STATIC_LIBS=ON -DBUILD_OBJECT_LIBS=OFF >/dev/null \
 && cmake --build build -j"$(nproc)" >/dev/null
