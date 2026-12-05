"""
Camera Manager Module
---------------------
Thread-safe singleton to manage webcam hardware access and live MJPEG streaming.
Ensures that only ONE physical camera session can be active at any time,
encodes captured frames once into JPEG in the capture worker, and shares them
efficiently across multiple concurrent stream viewers using threading.Condition.
Guarantees clean hardware release upon stop, disconnect, or application shutdown.
"""

import threading
import time
from typing import Generator, Optional
import cv2
import numpy as np


class CameraManager:
    _instance = None
    _class_lock = threading.Lock()

    def __init__(self):
        self._lock = threading.Lock()
        self._condition = threading.Condition()
        self._is_active = False
        self._cap: Optional[cv2.VideoCapture] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._latest_frame: Optional[np.ndarray] = None
        self._latest_jpeg: Optional[bytes] = None
        self._frame_id: int = 0

    @classmethod
    def get_instance(cls) -> "CameraManager":
        """Thread-safe singleton accessor."""
        with cls._class_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def start_session(self, camera_index: int = 0) -> dict:
        """
        Starts a background camera capture session.
        Guarantees that only one session can run simultaneously.
        """
        with self._lock:
            if self._is_active:
                raise RuntimeError("Camera session is already active. Stop current session first.")

            # Attempt to open hardware device
            cap = cv2.VideoCapture(camera_index)
            if not cap.isOpened():
                try:
                    cap.release()
                except Exception:
                    pass
                raise RuntimeError(
                    f"Unable to access camera at index {camera_index}. "
                    "Ensure no other app is using the webcam."
                )

            self._cap = cap
            self._is_active = True
            self._stop_event.clear()

            with self._condition:
                self._latest_frame = None
                self._latest_jpeg = None
                self._frame_id = 0

            # Start background frame reader thread
            self._thread = threading.Thread(
                target=self._capture_worker,
                daemon=True,
                name="WebcamWorkerThread",
            )
            self._thread.start()

            return {
                "status": "started",
                "camera_index": camera_index,
                "message": "Webcam session started successfully.",
            }

    def _capture_worker(self):
        """
        Background thread worker that reads frames continuously.
        Encodes each frame to JPEG once and notifies all waiting stream viewers.
        """
        consecutive_errors = 0
        max_consecutive_errors = 5

        try:
            while not self._stop_event.is_set():
                if self._cap is None or not self._cap.isOpened():
                    break

                ret, frame = self._cap.read()
                if ret and frame is not None:
                    consecutive_errors = 0

                    # Encode to JPEG once inside the capture worker (Quality 80 for optimal speed/size)
                    encode_success, jpeg_buffer = cv2.imencode(
                        ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80]
                    )

                    if encode_success:
                        jpeg_bytes = jpeg_buffer.tobytes()
                        with self._condition:
                            self._latest_frame = frame
                            self._latest_jpeg = jpeg_bytes
                            self._frame_id += 1
                            # Wake all stream viewer generators
                            self._condition.notify_all()
                    else:
                        time.sleep(0.01)
                else:
                    consecutive_errors += 1
                    if consecutive_errors >= max_consecutive_errors:
                        print(
                            f"[WARN] Camera capture failed {consecutive_errors} consecutive times. Stopping worker.",
                            flush=True,
                        )
                        break
                    time.sleep(0.02)
        finally:
            # Safe internal cleanup on thread exit without calling thread.join() on itself
            self._cleanup_on_worker_exit()

    def _cleanup_on_worker_exit(self):
        """
        Cleans up hardware resources if the worker thread terminates on its own (e.g. disconnect).
        Does NOT join self._thread to prevent self-deadlock.
        """
        with self._lock:
            if self._cap is not None:
                try:
                    self._cap.release()
                except Exception:
                    pass
                self._cap = None
            self._is_active = False

        with self._condition:
            self._latest_frame = None
            self._latest_jpeg = None
            # Wake any waiting viewers so they detect the session has ended
            self._condition.notify_all()

    def get_latest_frame(self) -> Optional[np.ndarray]:
        """Returns the most recent raw BGR captured frame (thread-safe)."""
        with self._condition:
            return self._latest_frame.copy() if self._latest_frame is not None else None

    def get_mjpeg_stream(self) -> Generator[bytes, None, None]:
        """
        Generator yielding multipart/x-mixed-replace MJPEG frame chunks.
        Subscribes to the shared pre-encoded JPEG buffer using condition variable synchronization.
        Avoids busy-waiting and gracefully handles client disconnections or session stops.
        """
        last_frame_id = -1
        try:
            while self.is_active() and not self._stop_event.is_set():
                jpeg_bytes = None
                with self._condition:
                    # Wait for a new frame or timeout to re-check active state
                    while (
                        self.is_active()
                        and not self._stop_event.is_set()
                        and self._frame_id == last_frame_id
                    ):
                        self._condition.wait(timeout=0.5)

                    if not self.is_active() or self._stop_event.is_set():
                        break

                    if self._latest_jpeg is not None and self._frame_id != last_frame_id:
                        jpeg_bytes = self._latest_jpeg
                        last_frame_id = self._frame_id

                if jpeg_bytes is not None:
                    # Construct standard multipart boundary frame
                    chunk = (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n"
                        b"Content-Length: " + str(len(jpeg_bytes)).encode("ascii") + b"\r\n\r\n"
                        + jpeg_bytes
                        + b"\r\n"
                    )
                    yield chunk
        except GeneratorExit:
            # Client or browser closed the connection
            pass
        finally:
            # Clean exit for this specific viewer generator
            pass

    def stop_session(self) -> dict:
        """
        Stops the camera capture thread, wakes all stream viewers, and safely releases hardware.
        """
        with self._lock:
            if not self._is_active:
                return {
                    "status": "already_stopped",
                    "message": "No active camera session to stop.",
                }
            self._stop_event.set()

        # Wake all waiting stream viewers so they immediately exit their wait loops
        with self._condition:
            self._condition.notify_all()

        # Safely join the capture worker thread (only if called from an external thread)
        if self._thread and self._thread != threading.current_thread() and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None

        with self._lock:
            if self._cap is not None:
                try:
                    self._cap.release()
                except Exception:
                    pass
                self._cap = None

            with self._condition:
                self._latest_frame = None
                self._latest_jpeg = None

            self._is_active = False

        return {
            "status": "stopped",
            "message": "Webcam hardware released and session stopped.",
        }

    def is_active(self) -> bool:
        """Returns whether a camera session is currently running."""
        with self._lock:
            return self._is_active
