
import time
import sys

from unitree_sdk2py.core.channel import (
    ChannelFactoryInitialize
)
from unitree_sdk2py.go2.robot_state.robot_state_client import (
    RobotStateClient
)

NETWORK_INTERFACE = "ens37"
RPC_TIMEOUT = 30.0

RUNNING = 0
STOPPED = 1

CAMERA_SERVICES = (
    "video_hub",
    "stereo_patch_pc1",
    "videohub_rtsp_server"
)


def query_services(client):
    code, services = client.ServiceList()

    print(f"\nServiceList return code: {code}")

    if code != 0 or services is None:
        return None

    states = {s.name: s for s in services}

    for name in CAMERA_SERVICES:
        service = states.get(name)

        if service is None:
            print(f"{name}: NOT FOUND")
            continue

        label = {
            RUNNING: "RUNNING",
            STOPPED: "STOPPED"
        }.get(service.status, "UNKNOWN")

        print(
            f"{name}: status={service.status} "
            f"({label}), protect={service.protect}"
        )

    return states


def switch_service(client, name, enable):
    action = "START" if enable else "STOP"

    print(f"\nRequest: {action} {name}")

    start = time.monotonic()
    result = client.ServiceSwitch(name, enable)
    elapsed = time.monotonic() - start

    print("RPC result:", result)
    print(f"Elapsed: {elapsed:.2f}s")

    expected = RUNNING if enable else STOPPED

    # Verify actual service state after the request.
    # Do not repeatedly send switch commands.
    for attempt in range(1, 4):
        time.sleep(5)

        print(f"\nState verification {attempt}/3")

        states = query_services(client)

        if states is None:
            continue

        service = states.get(name)

        if service and service.status == expected:
            print(f"Confirmed: {action} {name}")
            return True

    print(f"FAILED to confirm: {action} {name}")
    return False


def main():
    print("=" * 60)
    print("R1 Camera Service Restore")
    print("=" * 60)

    ChannelFactoryInitialize(0, NETWORK_INTERFACE)

    client = RobotStateClient()
    client.SetTimeout(RPC_TIMEOUT)
    client.Init()

    time.sleep(2)

    print("\n=== INITIAL SERVICE STATE ===")

    states = query_services(client)

    if states is None:
        sys.exit("ABORT: ServiceList failed.")

    for name in ("stereo_patch_pc1", "video_hub"):
        service = states.get(name)

        if service is None:
            sys.exit(f"ABORT: Missing service: {name}")

        if service.protect:
            sys.exit(f"ABORT: Protected service: {name}")

        if service.status not in (RUNNING, STOPPED):
            sys.exit(f"ABORT: Unknown status: {name}")

    print("\n=== STEP 1: STOP STEREO SERVICE ===")

    if states["stereo_patch_pc1"].status == RUNNING:
        if not switch_service(
            client, "stereo_patch_pc1", False
        ):
            sys.exit("ABORT: Stereo service not stopped.")
    else:
        print("Stereo service already stopped.")

    print("\n=== STEP 2: RESTORE VIDEO_HUB ===")

    states = query_services(client)

    if states is None:
        sys.exit("ABORT: ServiceList failed.")

    stereo = states.get("stereo_patch_pc1")
    hub = states.get("video_hub")

    if stereo is None or stereo.status != STOPPED:
        sys.exit("ABORT: Stereo service not confirmed stopped.")

    if hub is None or hub.protect:
        sys.exit("ABORT: video_hub unavailable.")

    if hub.status == STOPPED:
        if not switch_service(client, "video_hub", True):
            sys.exit("ABORT: video_hub not restored.")

    elif hub.status == RUNNING:
        print("video_hub already running.")

    else:
        sys.exit("ABORT: Unknown video_hub status.")

    print("\n=== FINAL SERVICE STATE ===")

    states = query_services(client)

    if (
        states
        and states.get("video_hub")
        and states.get("stereo_patch_pc1")
        and states["video_hub"].status == RUNNING
        and states["stereo_patch_pc1"].status == STOPPED
    ):
        print("\nVIDEO_HUB RESTORE SUCCESS")
    else:
        sys.exit("RESTORE NOT CONFIRMED")

    print("No motor commands were sent.")


if __name__ == "__main__":
    main()
