"""
Real-Time Face Detection using OpenCV YuNet
-------------------------------------------
This module demonstrates real-time face detection using YuNet, a lightweight,
high-performance Convolutional Neural Network (CNN) designed for edge devices.
It reads live frames from the laptop webcam, detects faces, draws bounding boxes
and landmark points, and displays the total face count.

OpenCV API: cv2.FaceDetectorYN
Model Format: ONNX (Open Neural Network Exchange)
"""

import os
import sys
import time
import cv2


# Default model location relative to this script
DEFAULT_MODEL_PATH = os.path.join(
    os.path.dirname(__file__), "models", "face_detection_yunet_2023mar.onnx"
)


def load_yunet_detector(
    model_path: str = DEFAULT_MODEL_PATH,
    input_size: tuple = (640, 480),
    score_threshold: float = 0.7,
    nms_threshold: float = 0.3,
    top_k: int = 5000,
) -> cv2.FaceDetectorYN:
    """
    Initializes and returns the OpenCV YuNet face detector.

    Parameters:
        model_path: Absolute or relative path to face_detection_yunet_2023mar.onnx.
        input_size: Tuple (width, height) matching the input frame dimensions.
        score_threshold: Confidence threshold (0.0 to 1.0) to filter weak detections.
        nms_threshold: Non-Maximum Suppression threshold to suppress overlapping boxes.
        top_k: Maximum number of bounding boxes to keep before NMS filtering.

    Returns:
        cv2.FaceDetectorYN: Configured face detector instance.
    """
    # 1. Verify model file existence
    if not os.path.isfile(model_path):
        print(f"\n[ERROR] YuNet model file not found at: {model_path}", flush=True)
        print("[TROUBLESHOOTING]:", flush=True)
        print(" Please ensure 'face_detection_yunet_2023mar.onnx' is placed in 'backend/models/'.", flush=True)
        print(" Official download link:", flush=True)
        print(" https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx\n", flush=True)
        raise FileNotFoundError(f"Model file not found: {model_path}")

    # 2. Instantiate OpenCV FaceDetectorYN
    try:
        detector = cv2.FaceDetectorYN.create(
            model=model_path,
            config="",
            input_size=input_size,
            score_threshold=score_threshold,
            nms_threshold=nms_threshold,
            top_k=top_k,
            backend_id=cv2.dnn.DNN_BACKEND_OPENCV,
            target_id=cv2.dnn.DNN_TARGET_CPU,
        )
        print(f"[SUCCESS] YuNet model loaded successfully from: {model_path}", flush=True)
        return detector
    except Exception as e:
        print(f"\n[ERROR] Failed to initialize YuNet face detector: {e}", flush=True)
        raise RuntimeError(f"OpenCV YuNet initialization failed: {e}")


def draw_face_annotations(frame, faces):
    """
    Draws bounding boxes, facial landmarks, and confidence scores onto the frame.

    Each detected face row in YuNet has 15 values:
      - face[0:4]  : [x, y, w, h] (bounding box top-left coordinate, width, height)
      - face[4:14] : 5 facial landmarks (right eye, left eye, nose tip, right mouth corner, left mouth corner)
      - face[14]   : Detection confidence score (0.0 to 1.0)
    """
    if faces is None:
        return 0

    face_count = len(faces)

    for face in faces:
        # Extract bounding box coordinates (cast float to int)
        x, y, w, h = map(int, face[0:4])
        confidence = float(face[14])

        # Draw green bounding box around the detected face
        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)

        # Draw confidence label above the bounding box
        label = f"Face: {confidence * 100:.1f}%"
        label_size, baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        top_y = max(y, label_size[1] + 10)
        cv2.rectangle(
            frame,
            (x, top_y - label_size[1] - 5),
            (x + label_size[0], top_y + baseline - 5),
            (0, 255, 0),
            cv2.FILLED,
        )
        cv2.putText(
            frame,
            label,
            (x, top_y - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 0, 0),  # Black text on green background
            1,
            cv2.LINE_AA,
        )

        # Draw 5 facial landmarks (Eyes, Nose, Mouth Corners)
        # Landmarks give visual intuition of how the model analyzes face orientation:
        landmarks = [
            (int(face[4]), int(face[5])),   # Right Eye (Blue)
            (int(face[6]), int(face[7])),   # Left Eye (Blue)
            (int(face[8]), int(face[9])),   # Nose Tip (Red)
            (int(face[10]), int(face[11])), # Right Mouth Corner (Pink)
            (int(face[12]), int(face[13])), # Left Mouth Corner (Pink)
        ]
        landmark_colors = [
            (255, 0, 0),   # Right Eye: Blue
            (255, 0, 0),   # Left Eye: Blue
            (0, 0, 255),   # Nose Tip: Red
            (255, 0, 255), # Right Mouth: Pink
            (255, 0, 255), # Left Mouth: Pink
        ]
        for (lx, ly), color in zip(landmarks, landmark_colors):
            cv2.circle(frame, (lx, ly), 3, color, -1)

    return face_count


def run_face_detection_live(camera_index: int = 0, model_path: str = DEFAULT_MODEL_PATH):
    """
    Main loop: Opens laptop webcam, runs YuNet face detection frame-by-frame,
    and displays live results in a GUI window.
    """
    window_name = "Smart Attendance - YuNet Real-Time Face Detection"

    print("==================================================", flush=True)
    print("   YuNet Real-Time Face Detection Module          ", flush=True)
    print("==================================================", flush=True)

    # 1. Load the model
    try:
        detector = load_yunet_detector(model_path=model_path)
    except Exception as e:
        sys.exit(1)

    # 2. Access the laptop webcam
    print(f"[INFO] Opening webcam at index {camera_index}...", flush=True)
    cap = cv2.VideoCapture(camera_index)

    if not cap.isOpened():
        print(f"\n[ERROR] Unable to access camera at index {camera_index}.", flush=True)
        print("[TROUBLESHOOTING]:", flush=True)
        print(" 1. Check if another application (Teams, Zoom, Camera app) is using the webcam.", flush=True)
        print(" 2. Verify camera privacy permissions in Windows Settings.", flush=True)
        sys.exit(1)

    print("[SUCCESS] Webcam initialized successfully!", flush=True)
    print("[INFO] Press 'q' inside the video window to quit.\n", flush=True)

    prev_time = time.time()
    fps = 0.0

    try:
        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                print("[WARNING] Failed to capture video frame. Exiting loop.", flush=True)
                break

            # Calculate FPS (Frames Per Second)
            curr_time = time.time()
            time_diff = curr_time - prev_time
            if time_diff > 0:
                fps = 0.9 * fps + 0.1 * (1.0 / time_diff) if fps > 0 else (1.0 / time_diff)
            prev_time = curr_time

            # Update YuNet input size to match current video frame dimensions (Width, Height)
            frame_h, frame_w, _ = frame.shape
            detector.setInputSize((frame_w, frame_h))

            # Run detection: detector.detect returns (status, faces)
            # faces is a 2D array of shape (N, 15) or None if no faces found
            _, faces = detector.detect(frame)

            # Draw bounding boxes and landmarks
            face_count = draw_face_annotations(frame, faces)

            # Draw top overlay banner: Face count, FPS, and instructions
            # Semi-transparent dark header banner
            overlay = frame.copy()
            cv2.rectangle(overlay, (0, 0), (frame_w, 45), (30, 30, 30), -1)
            cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)

            # Display Face Count
            status_color = (0, 255, 0) if face_count > 0 else (0, 165, 255)
            cv2.putText(
                frame,
                f"Faces Detected: {face_count}",
                (15, 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                status_color,
                2,
                cv2.LINE_AA,
            )

            # Display FPS & Exit prompt
            cv2.putText(
                frame,
                f"FPS: {fps:.1f} | Press 'q' to exit",
                (frame_w - 280, 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )

            # Show annotated frame in the desktop window
            cv2.imshow(window_name, frame)

            # Listen for 'q' key to quit cleanly
            if cv2.waitKey(1) & 0xFF == ord("q"):
                print("[INFO] 'q' pressed. Closing face detection window...", flush=True)
                break

    except Exception as e:
        print(f"\n[ERROR] An unexpected error occurred: {e}", flush=True)

    finally:
        # Crucial: Always release hardware and destroy OpenCV windows safely
        print("[INFO] Releasing webcam hardware...", flush=True)
        cap.release()
        cv2.destroyAllWindows()
        print("[INFO] Camera released and windows closed cleanly.", flush=True)
        print("==================================================", flush=True)


if __name__ == "__main__":
    run_face_detection_live()
