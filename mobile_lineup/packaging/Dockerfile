# Linux build image for the Line Up Flutter app (AAB / APK). Used because Windows Smart App Control blocks Flutter's
# unsigned gen_snapshot.exe on the dev PC (same reason as Saving's mobile/packaging). Flutter, the JDK and the
# Android SDK live in the named volume lineup-build-home (see build.ps1), so this image stays small.
FROM debian:bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
        git curl ca-certificates unzip xz-utils zip rsync file libglu1-mesa \
    && rm -rf /var/lib/apt/lists/* \
    && git config --system --add safe.directory '*'

COPY build.sh /usr/local/bin/build-app
RUN sed -i 's/\r$//' /usr/local/bin/build-app && chmod +x /usr/local/bin/build-app
WORKDIR /work
ENTRYPOINT ["build-app"]
