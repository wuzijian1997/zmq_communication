import argparse
import errno
import socket
import sys

import zmq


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
            message = socket_.recv_string()
            print(f"Received: {message}")
            socket_.send_string(f"ACK from {socket.gethostname()}: {message}")
    finally:
        socket_.close()
        context.term()


def run_client(host: str, port: int, message: str) -> None:
    context = zmq.Context()
    socket_ = context.socket(zmq.REQ)
    socket_.setsockopt(zmq.RCVTIMEO, 5000)
    socket_.setsockopt(zmq.SNDTIMEO, 5000)
    socket_.connect(f"tcp://{host}:{port}")

    try:
        print(f"Sending to tcp://{host}:{port}: {message}")
        socket_.send_string(message)
        try:
            reply = socket_.recv_string()
        except zmq.Again:
            raise SystemExit(
                "No reply within 5 seconds. Check the server IP, port, and firewall."
            ) from None
        print(f"Reply: {reply}")
    finally:
        socket_.close()
        context.term()


def main() -> None:
    parser = argparse.ArgumentParser(description="Simple ZeroMQ two-computer demo.")
    parser.add_argument("role", choices=["server", "client"])
    parser.add_argument("--host", help="Server IP address or hostname, required for client.")
    parser.add_argument("--port", type=int, default=5555)
    parser.add_argument("--message", default="Hello from ZeroMQ")
    args = parser.parse_args()

    if args.role == "server":
        run_server(args.port)
    else:
        if not args.host:
            parser.error("--host is required when role is client")
        run_client(args.host, args.port, args.message)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nStopped.")
