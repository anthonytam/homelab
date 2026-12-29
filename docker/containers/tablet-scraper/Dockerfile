FROM debian:trixie-slim AS proto
RUN apt-get update && apt-get install -y --no-install-recommends protobuf-compiler
WORKDIR /build
COPY remote.proto .
RUN protoc --python_out=. remote.proto

FROM debian:trixie-slim
LABEL org.opencontainers.image.source="https://github.com/anthonytam/homelab"
RUN apt-get update \
 && apt-get install -y --no-install-recommends adb python3 python3-protobuf python3-snappy \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd --gid 473 tablets \
 && useradd --uid 473 --gid 473 --create-home tablets \
 && install -d -o tablets -g tablets -m 0700 /home/tablets/.android
ENV HOME=/home/tablets
WORKDIR /app
COPY --from=proto /build/remote_pb2.py .
COPY collect.py .
USER 473:473
RUN --mount=type=bind,source=test_collect.py,target=/app/test_collect.py \
    python3 -B -m unittest -v test_collect
CMD ["python3", "-B", "-u", "collect.py"]
