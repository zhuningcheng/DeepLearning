
import time

from unitree_sdk2py.core.channel import (
    ChannelFactoryInitialize
)
from unitree_sdk2py.go2.robot_state.robot_state_client import (
    RobotStateClient
)
from unitree_sdk2py.go2.robot_state.robot_state_api import (
    ROBOT_STATE_API_ID_SERVICE_SWITCH
)

NETWORK_INTERFACE = "ens37"
RPC_TIMEOUT = 20.0
OBSERVE_TIMEOUT = 30.0
POLL_INTERVAL = 1.0


class DebugRobotStateClient(RobotStateClient):

    def _Call(self, api_id, *args, **kwargs):
        result = super()._Call(
            api_id, *args, **kwargs
        )

        if api_id == ROBOT_STATE_API_ID_SERVICE_SWITCH:
            print(f"[RAW RPC REQUEST] {args}")
            print(f"[RAW RPC RESPONSE] {result}")

        return result


def show_states(client):
    code, services = client.ServiceList()

    if code != 0 or services is None:
        print(f"ServiceList failed: {code}")
        return None

    states = {s.name: s for s in services}

    for name in (
        "video_hub",
        "stereo_patch_pc1",
        "videohub_rtsp_server"
    ):
        service = states.get(name)

        if service is not None:
            print(
                f"{name}: "
                f"status={service.status}, "
                f"protect={service.protect}"
            )

    return states


def main():
    print("=" * 60)
    print("R1 Video Hub Diagnostic V1.0")
    print("=" * 60)

    print(f"Interface: {NETWORK_INTERFACE}")
    print(f"RPC timeout: {RPC_TIMEOUT}s")
    print(f"Observe timeout: {OBSERVE_TIMEOUT}s")

    ChannelFactoryInitialize(
        0, NETWORK_INTERFACE
    )

    client = DebugRobotStateClient()
    client.SetTimeout(RPC_TIMEOUT)
    client.Init()

    time.sleep(2)

    print("\n[BEFORE SWITCH]")
    states = show_states(client)

    if states is None:
        return

    service = states.get("video_hub")

    if service is None:
        print("video_hub not found.")
        return

    if service.protect:
        print("video_hub is protected. Abort.")
        return

    if service.status in (1, -1):
        print("video_hub already stopped or disabled.")
        return

    if service.status != 0:
        print("Unexpected service status. Abort.")
        return

    answer = input(
        "\nStop video_hub once? [y/N]: "
    )

    if answer.strip().lower() != "y":
        print("Cancelled.")
        return

    print("\n[STOP VIDEO_HUB]")

    start = time.monotonic()

    code = client.ServiceSwitch(
        "video_hub", False
    )

    print(f"Return code: {code}")
    print(
        f"RPC elapsed: "
        f"{time.monotonic() - start:.2f}s"
    )

    print("\n[OBSERVE SERVICE STATES]")

    start = time.monotonic()

    while time.monotonic() - start <= OBSERVE_TIMEOUT:

        elapsed = time.monotonic() - start

        print(f"\n[T+{elapsed:.1f}s]")
        show_states(client)

        time.sleep(POLL_INTERVAL)

    print("\n[FINAL STATES]")
    show_states(client)

    print("\nDiagnostic finished.")
    print("Stereo service was not started.")
    print("No motor commands were sent.")


if __name__ == "__main__":
    main()

