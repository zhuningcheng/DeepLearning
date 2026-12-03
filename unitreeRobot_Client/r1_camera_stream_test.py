
import time
import hashlib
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
TEST_DURATION = 20
OUTPUT_DIR = Path("camera_stream_test")
SHOW_WINDOW = True


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    print("=== R1 Camera Stream Test ===")

    ChannelFactoryInitialize(0, NETWORK_INTERFACE)

    client = VideoClient()
    client.SetTimeout(3.0)
    client.Init()

    time.sleep(2)

    attempts = 0
    success = 0
    failed = 0
    duplicates = 0

    latencies = []
    last_hash = None
    last_image = None

    start = time.monotonic()

    try:
        while time.monotonic() - start < TEST_DURATION:
            attempts += 1

            request_start = time.monotonic()

            code, data = client.GetImageSample()

            latency = (
                time.monotonic() - request_start
            ) * 1000

            if code != 0 or not data:
                failed += 1
                print(f"Request failed: {code}")

                if failed >= 3 and success == 0:
                    break

                continue

            raw = bytes(data)

            image = cv2.imdecode(
                np.frombuffer(raw, dtype=np.uint8),
                cv2.IMREAD_COLOR
            )

            if image is None:
                failed += 1
                continue

            success += 1
            latencies.append(latency)

            frame_hash = hashlib.sha256(
                image.tobytes()
            ).hexdigest()

            if frame_hash == last_hash:
                duplicates += 1

            last_hash = frame_hash
            last_image = image

            if success == 1:
                print("Image shape:", image.shape)
                print("Image dtype:", image.dtype)

                cv2.imwrite(
                    str(OUTPUT_DIR / "first_frame.jpg"),
                    image
                )

            elapsed = time.monotonic() - start
            fps = success / elapsed

            print(
                f"Frame={success:04d} "
                f"Latency={latency:.1f}ms "
                f"FPS={fps:.2f}"
            )

            if SHOW_WINDOW:
                display = image.copy()

                cv2.putText(
                    display,
                    f"FPS: {fps:.2f}",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 0),
                    2
                )

                cv2.imshow("R1 Live Camera", display)

                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

    except KeyboardInterrupt:
        print("\nStopped by user.")

    finally:
        if SHOW_WINDOW:
            cv2.destroyAllWindows()

        duration = time.monotonic() - start

        if last_image is not None:
            cv2.imwrite(
                str(OUTPUT_DIR / "last_frame.jpg"),
                last_image
            )

        print("\n" + "=" * 50)
        print("CAMERA STREAM TEST SUMMARY")
        print("=" * 50)

        print(f"Duration: {duration:.2f}s")
        print(f"Total requests: {attempts}")
        print(f"Successful frames: {success}")
        print(f"Failed requests: {failed}")
        print(f"Consecutive duplicate frames: {duplicates}")
        print(f"Average FPS: {success / duration:.2f}")

        if attempts:
            print(
                f"Success rate: "
                f"{success / attempts * 100:.2f}%"
            )

        if latencies:
            print(
                f"Average latency: "
                f"{np.mean(latencies):.2f}ms"
            )
            print(
                f"P95 latency: "
                f"{np.percentile(latencies, 95):.2f}ms"
            )

        print("Output directory:", OUTPUT_DIR.resolve())
        print("No motor commands were sent.")


if __name__ == "__main__":
    main()
