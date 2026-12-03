
import time
from pathlib import Path

import cv2
import numpy as np

from unitree_sdk2py.core.channel import (
    ChannelFactoryInitialize
)
from unitree_sdk2py.go2.video.video_client import (
    VideoClient
)

NETWORK_INTERFACE = "ens37"
OUTPUT_DIR = Path("camera_test")


def main():
    print("=== R1 SDK Camera Test ===")
    print("Interface:", NETWORK_INTERFACE)

    OUTPUT_DIR.mkdir(exist_ok=True)

    ChannelFactoryInitialize(0, NETWORK_INTERFACE)

    client = VideoClient()
    client.SetTimeout(5.0)
    client.Init()

    time.sleep(2)

    for attempt in range(1, 4):
        print(f"\nAttempt {attempt}/3")

        start = time.monotonic()
        code, data = client.GetImageSample()
        elapsed = time.monotonic() - start

        print("Return code:", code)
        print(f"Elapsed: {elapsed:.2f}s")

        if code != 0 or not data:
            print("No image received.")
            continue

        raw = bytes(data)
        print("Image bytes:", len(raw))

        image = cv2.imdecode(
            np.frombuffer(raw, dtype=np.uint8),
            cv2.IMREAD_COLOR
        )

        if image is None:
            print("Image decoding failed.")
            (OUTPUT_DIR / "raw_image.bin").write_bytes(raw)
            continue

        print("Image shape:", image.shape)
        print("Image dtype:", image.dtype)

        output = OUTPUT_DIR / "r1_first_frame.jpg"

        if not cv2.imwrite(str(output), image):
            print("Image saving failed.")
            return

        print("Image saved:", output.resolve())
        print("CAMERA TEST SUCCESS")
        return

    print("\nCAMERA TEST FAILED")


if __name__ == "__main__":
    main()
