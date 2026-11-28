# Linux build image for the Flet Android app (APK / AAB). Used because Windows Smart App Control blocks Flutter's
# unsigned gen_snapshot.exe on the dev PC. Flutter, the JDK and the Android SDK are installed by `flet build` on the
# first run into named volumes (see build.ps1), so this image stays small and later builds reuse them.
FROM python:3.12-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
        git curl ca-certificates unzip xz-utils zip rsync file libglu1-mesa \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "flet==1.1.2" "flet-cli==1.1.2" \
    && git config --system --add safe.directory '*'  # Flutter SDK in the /root volume is a git checkout

ENV FLET_CLI_NO_RICH_OUTPUT=1 PYTHONIOENCODING=utf-8 PYTHONUNBUFFERED=1
COPY build.sh /usr/local/bin/build-app
RUN sed -i 's/\r$//' /usr/local/bin/build-app && chmod +x /usr/local/bin/build-app
WORKDIR /work
ENTRYPOINT ["build-app"]
