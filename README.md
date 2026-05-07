## Server to Client Communication

In UBC RCL, we use Moss (8*A100) as the server and the PC with dVRK (or other PCs) as the client. 

Quick test: 
1) Run `python run_zmq.py server --port 5556` on the server terminal.
2) Run `python run_zmq.py client --host <SERVER_IP> --port 5556 --text "Hello!"`. You can use `hostname -I` to check the server IP address, such as `10.32.33.22`.

Robotics observation example:

```bash
python run_zmq.py server --port 5556
```

On the robot/client PC:

```bash
python run_zmq.py client \
  --host 10.32.33.22 \
  --port 5556 \
  --pose 0.30,0.00,0.20,0.00,3.14,0.00 \
  --text "pick up the red block" \
  --image /path/to/camera_image.jpg
```

The client sends a multipart ZeroMQ message:

- Part 1: JSON metadata with `text`, `pose`, timestamp, and image metadata.
- Part 2: raw image bytes.

The server returns JSON containing `next_pose`. Replace `compute_next_action()` in `run_zmq.py` with your policy, model inference, planner, or controller.
