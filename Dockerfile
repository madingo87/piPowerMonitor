# syntax=docker/dockerfile:1
FROM debian:trixie-slim

# Bootstrap APT verification for the Raspberry Pi OS package archive.
ADD --checksum=sha256:2e727149d7acb8cc7f604e66d0049161039c8aa1eaf1175e54f9e69d963d60e4 \
    https://archive.raspberrypi.com/debian/pool/main/r/raspberrypi-archive-keyring/raspberrypi-archive-keyring_2025.1+rpt1_all.deb \
    /tmp/raspberrypi-archive-keyring.deb
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ca-certificates python3 tzdata \
    && dpkg-deb -x /tmp/raspberrypi-archive-keyring.deb /tmp/raspberrypi-keyring \
    && install -m 0644 /tmp/raspberrypi-keyring/usr/share/keyrings/raspberrypi-archive-keyring.pgp /usr/share/keyrings/raspberrypi-archive-keyring.gpg \
    && printf '%s\n' 'deb [signed-by=/usr/share/keyrings/raspberrypi-archive-keyring.gpg] https://archive.raspberrypi.com/debian/ trixie main' > /etc/apt/sources.list.d/raspberrypi.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends raspi-utils-core \
    && rm -rf /var/lib/apt/lists/* /tmp/raspberrypi-keyring /tmp/raspberrypi-archive-keyring.deb

ENV POWER_MONITOR_DATA_DIR=/data
RUN useradd --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin monitor \
    && install -d -o monitor -g monitor "$POWER_MONITOR_DATA_DIR"

WORKDIR /app
COPY pi5_power.py pi5_voltage_serve.py pi5_voltage_monitor.py dashboard.html ./

USER monitor
EXPOSE 9090
ENTRYPOINT ["python3", "-u"]
CMD ["pi5_voltage_serve.py"]
