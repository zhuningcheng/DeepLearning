
import sys
import time
import json
import threading
import math

from unitree_sdk2py.core.channel import (
    ChannelFactoryInitialize,
    ChannelSubscriber
)

from unitree_sdk2py.idl.unitree_hg.msg.dds_ import (
    LowState_
)


class R1StateReader:
    """R1机器人只读状态采集模块。"""

    def __init__(self, interface="ens37"):

        self.low_state = None
        self.message_count = 0
        self.last_receive_time = None
        self.lock = threading.Lock()

        print("Initializing DDS...")
        print("Network interface:", interface)

        # 初始化DDS通信
        ChannelFactoryInitialize(0, interface)

        # 订阅机器人底层状态
        self.subscriber = ChannelSubscriber(
            "rt/lowstate",
            LowState_
        )

        self.subscriber.Init(
            self.state_callback,
            10
        )

        print("Subscribed to rt/lowstate")

    def state_callback(self, msg):
        """接收机器人实时状态。"""

        with self.lock:
            self.low_state = msg
            self.message_count += 1
            self.last_receive_time = time.monotonic()

    def get_state(self):
        """获取最近一次收到的状态。"""

        with self.lock:
            msg = self.low_state
            count = self.message_count
            received = self.last_receive_time

        if msg is None:
            return None

        motors = []

        for i, motor in enumerate(msg.motor_state):

            motors.append({
                "index": i,
                "q": float(motor.q),
                "q_deg": math.degrees(motor.q),
                "dq": float(motor.dq),
                "tau_est": float(motor.tau_est)
            })

        return {
            "message_count": count,
            "state_age_ms": (
                time.monotonic() - received
            ) * 1000,
            "mode_machine": int(msg.mode_machine),
            "motor_count": len(motors),
            "motor_state": motors,
            "imu_rpy": [
                float(x) for x in msg.imu_state.rpy
            ]
        }


def main():

    interface = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "ens37"
    )

    reader = R1StateReader(interface)

    print("Waiting for robot state...")

    start = time.monotonic()

    # 等待第一条机器人状态消息
    while reader.get_state() is None:

        if time.monotonic() - start > 10:
            print("ERROR: No robot state received.")
            print("Check DDS and network settings.")
            sys.exit(1)

        time.sleep(0.1)

    print("Robot state received!")

    previous_count = 0

    # 连续读取5次状态
    for i in range(5):

        time.sleep(1)

        state = reader.get_state()

        current_count = state["message_count"]

        print("\n" + "=" * 60)
        print("Sample:", i + 1)
        print("Message count:", current_count)
        print("State age (ms):",
              round(state["state_age_ms"], 2))

        if current_count == previous_count:
            print("WARNING: No new DDS messages")

        previous_count = current_count

        print("Motor count:", state["motor_count"])
        print("Mode machine:", state["mode_machine"])

        print(
            f"{'Index':>5} "
            f"{'q(rad)':>12} "
            f"{'q(deg)':>12} "
            f"{'dq(rad/s)':>12} "
            f"{'tau_est':>12}"
        )

        for motor in state["motor_state"]:

            print(
                f"{motor['index']:5d} "
                f"{motor['q']:12.5f} "
                f"{motor['q_deg']:12.3f} "
                f"{motor['dq']:12.5f} "
                f"{motor['tau_est']:12.5f}"
            )

    # 保存最后一次采集的状态
    with open(
        "r1_state_snapshot.json",
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            state,
            f,
            indent=2
        )

    print("\nState saved to r1_state_snapshot.json")
    print("No motor commands sent.")


if __name__ == "__main__":
    main()
