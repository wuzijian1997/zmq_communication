import argparse
import errno
import json
import socket
import sys
import time
from pathlib import Path
from typing import Any

import zmq


def parse_pose(value: str) -> list[float]:
    pose = [float(item) for item in value.split(",")]
    if len(pose) not in (6, 7):
        raise argparse.ArgumentTypeError(
            "Pose must contain 6 or 7 comma-separated numbers: x,y,z,rx,ry,rz[,gripper]"
        )
    return pose


def make_request(image_path: str | None, pose: list[float], text: str) -> tuple[dict[str, Any], bytes]:
    image_bytes = b""
    image_name = None

    if image_path:
        path = Path(image_path)
        image_bytes = path.read_bytes()
        image_name = path.name

    metadata = {
        "type": "robot_observation",
        "timestamp": time.time(),
        "client": socket.gethostname(),
        "text": text,
        "pose": pose,
        "image": {
            "name": image_name,
            "num_bytes": len(image_bytes),
        },
    }
    return metadata, image_bytes


def compute_next_action(metadata: dict[str, Any], image_bytes: bytes) -> dict[str, Any]:
    """Replace this function with your model, planner, or controller."""
    current_pose = list(metadata["pose"])
    next_pose = current_pose.copy()

    # Tiny placeholder policy: move the end-effector 1 cm upward in z.
    next_pose[2] += 0.01

    return {
        "type": "robot_action",
        "timestamp": time.time(),
        "server": socket.gethostname(),
        "status": "ok",
        "received": {
            "text": metadata["text"],
            "pose": current_pose,
            "image_name": metadata["image"]["name"],
            "image_num_bytes": len(image_bytes),
        },
        "next_pose": next_pose,
        "message": "Placeholder action: moved z by +0.01 m.",
    }


def save_received_image(metadata: dict[str, Any], image_bytes: bytes) -> str | None:
    if not image_bytes:
        return None

    image_name = metadata["image"]["name"] or "received_image"
    output_path = Path(f"{Path(image_name).stem}_server.jpg")
    output_path.write_bytes(image_bytes)
    return str(output_path)


def run_server(port: int) -> None:
    context = zmq.Context()
    socket_ = context.socket(zmq.REP)
    try:
        socket_.bind(f"tcp://*:{port}")
    except zmq.ZMQError as error:
        socket_.close()
        context.term()
        if error.errno == errno.EADDRINUSE:
            raise SystemExit(
                f"Port {port} is already in use.\n"
                f"Stop the existing server, or choose another port:\n"
                f"  python3 run_zmq.py server --port {port + 1}"
            ) from error
        raise

    print(f"Server listening on tcp://*:{port}")
    print("Press Ctrl+C to stop.")

    try:
        while True:
            # The second ZeroMQ frame is the raw image bytes sent by the client.
            metadata_bytes, image_bytes = socket_.recv_multipart()
            metadata = json.loads(metadata_bytes.decode("utf-8"))

            print(
                "Received observation: "
                f"text={metadata['text']!r}, "
                f"pose={metadata['pose']}, "
                f"image_bytes={len(image_bytes)}"
            )

            saved_image = save_received_image(metadata, image_bytes)
            if saved_image:
                print(f"Saved received image to {saved_image}")

            reply = compute_next_action(metadata, image_bytes)
            socket_.send_json(reply)
    finally:
        socket_.close()
        context.term()


def run_client(
    host: str,
    port: int,
    pose: list[float],
    text: str,
    image_path: str | None,
) -> None:
    context = zmq.Context()
    socket_ = context.socket(zmq.REQ)
    socket_.setsockopt(zmq.RCVTIMEO, 5000)
    socket_.setsockopt(zmq.SNDTIMEO, 5000)
    socket_.connect(f"tcp://{host}:{port}")

    try:
        metadata, image_bytes = make_request(image_path, pose, text)
        print(
            f"Sending observation to tcp://{host}:{port}: "
            f"text={text!r}, pose={pose}, image_bytes={len(image_bytes)}"
        )

        socket_.send_multipart([json.dumps(metadata).encode("utf-8"), image_bytes])
        try:
            reply = socket_.recv_json()
        except zmq.Again:
            raise SystemExit(
                "No reply within 5 seconds. Check the server IP, port, and firewall."
            ) from None
        print(json.dumps(reply, indent=2))
    finally:
        socket_.close()
        context.term()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ZeroMQ robotics client/server demo for images, pose, and text."
    )
    parser.add_argument("role", choices=["server", "client"])
    parser.add_argument("--host", help="Server IP address or hostname, required for client.")
    parser.add_argument("--port", type=int, default=5555)
    parser.add_argument(
        "--pose",
        type=parse_pose,
        default=[0.30, 0.00, 0.20, 0.00, 3.14, 0.00],
        help="Current end-effector pose: x,y,z,rx,ry,rz[,gripper]",
    )
    parser.add_argument("--text", default="pick up the object")
    parser.add_argument("--image", help="Path to an image file to send.")
    args = parser.parse_args()

    if args.role == "server":
        run_server(args.port)
    else:
        if not args.host:
            parser.error("--host is required when role is client")
        run_client(args.host, args.port, args.pose, args.text, args.image)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nStopped.")
