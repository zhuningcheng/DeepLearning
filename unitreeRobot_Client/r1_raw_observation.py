
import time
import json
import threading
from pathlib import Path

import cv2
import numpy as np

from unitree_sdk2py.core.channel import (
    ChannelFactoryInitialize,
    ChannelSubscriber
)

from unitree_sdk2py.idl.unitree_hg.msg.dds_ import (
    LowState_
)

from unitree_sdk2py.go2.video.video_client import (
    VideoClient
)


NETWORK_INTERFACE = "ens37"
DDS_DOMAIN = 0
STATE_TOPIC = "rt/lowstate"

SAMPLE_COUNT = 5
SAMPLE_INTERVAL = 1.0

MAX_STATE_AGE_MS = 200.0

OUTPUT_DIR = Path("observations") / str(time.time_ns())


class RawObservationReader:

    def __init__(self):

        self.lock = threading.Lock()
        self.state_ready = threading.Event()

        self.latest_state = None
        self.state_timestamp = None
        self.state_count = 0

        ChannelFactoryInitialize(
            DDS_DOMAIN,
            NETWORK_INTERFACE
        )

        # Read-only DDS subscriber
        self.subscriber = ChannelSubscriber(
            STATE_TOPIC,
            LowState_
        )

        self.subscriber.Init(
            self.state_callback,
            10
        )

        # Camera RPC client
        self.camera = VideoClient()
        self.camera.SetTimeout(3.0)
        self.camera.Init()

    def state_callback(self, msg):

        timestamp = time.monotonic_ns()

        with self.lock:

            self.latest_state = msg
            self.state_timestamp = timestamp
            self.state_count += 1

        self.state_ready.set()

    def capture(self, index):

        request_start = time.monotonic_ns()

        code, data = self.camera.GetImageSample()

        image_timestamp = time.monotonic_ns()

        if code != 0 or not data:
            print("Camera request failed:", code)
            return False

        with self.lock:

            state = self.latest_state
            state_timestamp = self.state_timestamp
            state_count = self.state_count

        if state is None:
            print("No robot state received.")
            return False

        sample_timestamp = time.monotonic_ns()

        state_age_ms = (
            sample_timestamp - state_timestamp
        ) / 1e6

        camera_latency_ms = (
            image_timestamp - request_start
        ) / 1e6

        if state_age_ms > MAX_STATE_AGE_MS:
            print("Robot state is stale:", state_age_ms)
            return False

        image = cv2.imdecode(
            np.frombuffer(
                bytes(data),
                dtype=np.uint8
            ),
            cv2.IMREAD_COLOR
        )

        if image is None:
            print("Image decoding failed.")
            return False

        motors = []

        for i, motor in enumerate(state.motor_state):

            motors.append({
                "index": i,
                "mode": int(motor.mode),
                "q": float(motor.q),
                "dq": float(motor.dq),
                "ddq": float(motor.ddq),
                "tau_est": float(motor.tau_est)
            })

        imu = state.imu_state

        filename = f"observation_{index:03d}"

        image_path = OUTPUT_DIR / f"{filename}.png"
        state_path = OUTPUT_DIR / f"{filename}.json"

        if not cv2.imwrite(str(image_path), image):
            print("Image saving failed.")
            return False

        observation = {

            "robot": "R1-A5-D",

            "image_file": image_path.name,

            "image_shape": list(image.shape),
            "image_dtype": str(image.dtype),
            "image_color_order": "BGR",

            "timestamps": {
                "unix_ns": time.time_ns(),
                "image_request_start_ns": request_start,
                "image_received_ns": image_timestamp,
                "state_received_ns": state_timestamp,
                "state_age_ms": state_age_ms,
                "camera_latency_ms": camera_latency_ms,

                "receive_time_offset_ms": (
                    image_timestamp - state_timestamp
                ) / 1e6
            },

            "robot_state": {
                "tick": int(state.tick),
                "mode_machine": int(state.mode_machine),
                "mode_pr": int(state.mode_pr),

                "motor_count": len(motors),
                "motors": motors,

                "imu": {
                    "quaternion": [
                        float(x) for x in imu.quaternion
                    ],
                    "gyroscope": [
                        float(x) for x in imu.gyroscope
                    ],
                    "accelerometer": [
                        float(x) for x in imu.accelerometer
                    ],
                    "rpy": [
                        float(x) for x in imu.rpy
                    ]
                }
            }
        }

        with open(
            state_path,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(
                observation,
                f,
                indent=2,
                ensure_ascii=False,
                allow_nan=False
            )

        print(f"\nObservation {index:03d} saved")
        print("Image shape:", image.shape)
        print("Motor count:", len(motors))
        print("State messages:", state_count)
        print("Robot tick:", state.tick)

        print(
            f"Camera latency: "
            f"{camera_latency_ms:.2f} ms"
        )

        print(
            f"State age: "
            f"{state_age_ms:.2f} ms"
        )

        return True


def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=False
    )

    print("=" * 60)
    print("R1 Raw Observation Reader")
    print("=" * 60)

    print("Network:", NETWORK_INTERFACE)
    print("DDS topic:", STATE_TOPIC)

    reader = RawObservationReader()

    print("Waiting for robot state...")

    if not reader.state_ready.wait(timeout=5):
        print("ERROR: DDS state timeout.")
        return

    print("Robot state received.")

    success = 0

    for index in range(SAMPLE_COUNT):

        if reader.capture(index):
            success += 1

        time.sleep(SAMPLE_INTERVAL)

    print("\n" + "=" * 60)
    print("OBSERVATION SUMMARY")
    print("=" * 60)

    print("Requested samples:", SAMPLE_COUNT)
    print("Successful samples:", success)

    print(
        "Output directory:",
        OUTPUT_DIR.resolve()
    )

    if success == SAMPLE_COUNT:
        print("RAW OBSERVATION TEST SUCCESS")
    else:
        print("RAW OBSERVATION TEST INCOMPLETE")

    print("No motor commands were sent.")


if __name__ == "__main__":
    main()
