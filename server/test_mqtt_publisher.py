#!/usr/bin/env python3
"""
MQTT Test Data Publisher

Simulates the firmware (firmware/Core/Src/send_task.c): wakes up every --period-minutes
(default 10), publishes one buffered datapoint per minute within that period - the
oldest first, the newest with age_ms close to 0 - then goes back to sleep, same as a
real device connecting periodically and flushing its buffer. val/bat drift slowly
(simulating gas consumption and battery discharge) with a bit of per-sample noise on
top, instead of being independently random each time.

Usage:
    python test_mqtt_publisher.py --device-id sensor_001
    python test_mqtt_publisher.py --device-id sensor_001 --period-minutes 5 --duration-minutes 60
"""

import argparse
import json
import random
import sys
import time

try:
    import paho.mqtt.client as mqtt
except ImportError:
    print("Error: paho-mqtt not installed. Install with: pip install paho-mqtt")
    sys.exit(1)

# Simulated drift per minute, plus per-sample noise on top. Arbitrary test-scale units
# for val (not tied to any device's real calibration) - the point is the direction
# (steadily down, like consumption) and the noise, not the absolute scale.
VAL_DRAIN_PER_MINUTE = 0.5
VAL_NOISE = 0.15
BATTERY_DRAIN_PER_MINUTE = 0.0005  # volts/minute - slow, like a real Li-ion cell
BATTERY_NOISE = 0.005
TEMP_BASELINE = 20.0
TEMP_NOISE = 0.3


class SensorState:
    """Tracks a slowly-draining val and battery voltage between samples."""

    def __init__(self, start_val, start_battery):
        self.val = start_val
        self.battery = start_battery

    def sample(self):
        """Advance by one simulated minute and return one val/bat/temp reading."""
        self.val -= VAL_DRAIN_PER_MINUTE
        self.val += random.uniform(-VAL_NOISE, VAL_NOISE)

        self.battery -= BATTERY_DRAIN_PER_MINUTE
        self.battery += random.uniform(-BATTERY_NOISE, BATTERY_NOISE)
        self.battery = max(3.0, self.battery)

        temp = TEMP_BASELINE + random.uniform(-TEMP_NOISE, TEMP_NOISE)

        return {
            "val": round(self.val, 2),
            "bat": round(self.battery, 3),
            "temp": round(temp, 2),
        }


def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print("✓ Connected to MQTT broker")
    else:
        print(f"✗ Connection failed with code {rc}")


def on_publish(client, userdata, mid, reason_codes=None, properties=None):
    userdata["publish_count"] += 1


def publish_batch(client, topic, state, period_minutes, cnt, qos=1):
    """
    Publish one buffered datapoint per minute within the period - oldest first - each
    stamped with age_ms for how long ago it was actually taken. A little jitter is added
    so samples don't land on suspiciously exact minute boundaries.
    """
    published = 0

    for minutes_ago in range(period_minutes - 1, -1, -1):
        data = state.sample()
        data["cnt"] = cnt
        data["age_ms"] = max(0, minutes_ago * 60_000 + random.randint(-2000, 2000))

        result = client.publish(topic, json.dumps(data), qos=qos)
        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            published += 1
            print(
                f"  val={data['val']:8.2f}  bat={data['bat']:.3f}V  "
                f"temp={data['temp']:5.2f}°C  age_ms={data['age_ms']:>7d}"
            )
        else:
            print(f"  ✗ Publish failed: {result.rc}")

    return published


def run(
    device_id,
    period_minutes,
    duration_minutes,
    broker,
    port,
    topic_prefix,
    username=None,
    password=None,
    tls=False,
):
    userdata = {"publish_count": 0}
    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"test_publisher_{device_id}",
        userdata=userdata,
    )

    if username is not None:
        client.username_pw_set(username, password)

    if tls:
        client.tls_set()

    client.on_connect = on_connect
    client.on_publish = on_publish

    print(f"Connecting to MQTT broker at {broker}:{port}...")
    try:
        client.connect(broker, port, 60)
    except Exception as e:
        print(f"✗ Failed to connect: {e}")
        return

    client.loop_start()
    time.sleep(1)

    topic = f"{topic_prefix}/{device_id}/data"
    state = SensorState(start_val=0.0, start_battery=4.1)

    print(f"\nPublishing to topic: {topic}")
    print(f"Period: every {period_minutes} minute(s), {period_minutes} datapoint(s) per connection")
    print(f"Duration: {'infinite' if duration_minutes is None else f'{duration_minutes} minutes'}")
    print("\nPress Ctrl+C to stop\n")
    print("-" * 60)

    cnt = random.randint(0, 100)
    start_time = time.time()
    cycle = 0

    try:
        while True:
            if duration_minutes is not None and (time.time() - start_time) >= duration_minutes * 60:
                break

            cycle += 1
            cnt += 1
            print(f"[cycle {cycle}, cnt={cnt}] sending {period_minutes} buffered datapoint(s):")
            published = publish_batch(client, topic, state, period_minutes, cnt)
            print(f"  -> {published}/{period_minutes} published\n")

            time.sleep(period_minutes * 60)

    except KeyboardInterrupt:
        print("\n" + "-" * 60)
        print("Interrupted by user")

    finally:
        client.loop_stop()
        client.disconnect()
        elapsed_min = (time.time() - start_time) / 60

        print("\nStatistics:")
        print(f"  Connection cycles: {cycle}")
        print(f"  Datapoints published: {userdata['publish_count']}")
        print(f"  Elapsed: {elapsed_min:.1f} minutes")


def main():
    parser = argparse.ArgumentParser(
        description="MQTT Test Data Publisher - simulate a device sending buffered sensor data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Default: a buffered datapoint every minute, sent every 10 minutes
  %(prog)s --device-id device_001

  # Check in every 5 minutes, for one hour total
  %(prog)s --device-id sensor_123 --period-minutes 5 --duration-minutes 60

  # Against a custom broker
  %(prog)s --device-id sensor_001 --broker 192.168.1.100 --port 1883

  # Against a TLS broker with authentication (e.g. the self-hosted HiveMQ instance)
  %(prog)s --device-id sensor_001 --broker mqtt.nessie-circuits.de --port 8883 --tls --username myuser --password mypass
        """,
    )

    parser.add_argument(
        "--device-id",
        type=str,
        required=True,
        help="Device ID to use for publishing (e.g., sensor_001, device_123)",
    )

    parser.add_argument(
        "--period-minutes",
        type=int,
        default=10,
        help="How often the device 'connects' and sends its buffered datapoints, in "
        "minutes - also how many datapoints (one per minute) are sent each time "
        "(default: 10)",
    )

    parser.add_argument(
        "--duration-minutes",
        type=float,
        default=None,
        help="Total run time in minutes (default: infinite, run until Ctrl+C)",
    )

    parser.add_argument(
        "--broker",
        type=str,
        default="localhost",
        help="MQTT broker hostname (default: localhost)",
    )

    parser.add_argument(
        "--port", type=int, default=1883, help="MQTT broker port (default: 1883)"
    )

    parser.add_argument(
        "--username",
        type=str,
        default=None,
        help="MQTT username (default: none, connect anonymously)",
    )

    parser.add_argument(
        "--password",
        type=str,
        default=None,
        help="MQTT password (default: none)",
    )

    parser.add_argument(
        "--tls",
        action="store_true",
        help="Connect using TLS (required by brokers like HiveMQ, typically port 8883)",
    )

    parser.add_argument(
        "--topic-prefix",
        type=str,
        default="sensors",
        help="MQTT topic prefix (default: sensors)",
    )

    args = parser.parse_args()

    if args.period_minutes < 1:
        parser.error("--period-minutes must be at least 1")

    if args.duration_minutes is not None and args.duration_minutes <= 0:
        parser.error("--duration-minutes must be positive")

    if args.password is not None and args.username is None:
        parser.error("--password requires --username")

    run(
        device_id=args.device_id,
        period_minutes=args.period_minutes,
        duration_minutes=args.duration_minutes,
        broker=args.broker,
        port=args.port,
        topic_prefix=args.topic_prefix,
        username=args.username,
        password=args.password,
        tls=args.tls,
    )


if __name__ == "__main__":
    main()
