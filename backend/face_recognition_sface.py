"""
SFace Face Recognition Testing Module
-------------------------------------
This module demonstrates face recognition using OpenCV's SFace model paired with
YuNet face detection. It aligns detected faces, extracts 128-dimensional feature
embeddings, and compares live faces against an in-memory reference embedding
using Cosine Similarity.

Key Concepts:
- Face Alignment (alignCrop): Standardizes facial pose into a 112x112 crop using 5 landmarks.
- Feature Extraction (feature): Converts the aligned face into a 128-float embedding vector.
- Vector Comparison (match): Computes Cosine Similarity between two feature vectors.
- Privacy-by-Design: Reference embeddings are kept in RAM only and never stored on disk.
"""

import os
import sys
import time
import cv2
import numpy as np

# Handle imports whether run as a package or direct script
try:
    from backend.face_detection_yunet import load_yunet_detector
except ImportError:
    from face_detection_yunet import load_yunet_detector


# Default model paths relative to this script
DEFAULT_YUNET_PATH = os.path.join(
    os.path.dirname(__file__), "models", "face_detection_yunet_2023mar.onnx"
)
DEFAULT_SFACE_PATH = os.path.join(
    os.path.dirname(__file__), "models", "face_recognition_sface_2021dec.onnx"
)

# Configurable Cosine Similarity Threshold:
# OpenCV Model Zoo baseline for SFace is ~0.363.
# Higher threshold (e.g. 0.45) = stricter matching, fewer false matches (FAR), but more missed matches (FRR).
# Lower threshold (e.g. 0.30) = lenient matching, fewer missed matches, but more false matches.
# NOTE: This threshold is NOT a guarantee of identity and requires empirical calibration with volunteers.
COSINE_SIMILARITY_THRESHOLD = 0.363


def load_sface_recognizer(model_path: str = DEFAULT_SFACE_PATH) -> cv2.FaceRecognizerSF:
    """
    Initializes and returns the OpenCV SFace face recognition model.

    Parameters:
        model_path: Path to face_recognition_sface_2021dec.onnx.

    Returns:
        cv2.FaceRecognizerSF: Configured face recognizer instance.
    """
    if not os.path.isfile(model_path):
        print(f"\n[ERROR] SFace model file not found at: {model_path}", flush=True)
        print("[TROUBLESHOOTING]:", flush=True)
        print(" Please ensure 'face_recognition_sface_2021dec.onnx' exists in 'backend/models/'.", flush=True)
        raise FileNotFoundError(f"SFace model file not found: {model_path}")

    try:
        recognizer = cv2.FaceRecognizerSF.create(
            model=model_path,
            config="",
            backend_id=cv2.dnn.DNN_BACKEND_OPENCV,
            target_id=cv2.dnn.DNN_TARGET_CPU,
        )
        print(f"[SUCCESS] SFace model loaded successfully from: {model_path}", flush=True)
        return recognizer
    except Exception as e:
        print(f"\n[ERROR] Failed to initialize SFace face recognizer: {e}", flush=True)
        raise RuntimeError(f"OpenCV SFace initialization failed: {e}")


def extract_face_feature(recognizer: cv2.FaceRecognizerSF, frame: np.ndarray, face: np.ndarray) -> np.ndarray:
    """
    Aligns and crops a detected face, then generates a 128-dimensional embedding vector.

    Parameters:
        recognizer: SFace model instance.
        frame: Original BGR frame from webcam.
        face: YuNet face detection vector (15 elements).

    Returns:
        np.ndarray: 1x128 feature embedding vector.
    """
    # 1. Align face using the 5 facial landmarks (eyes, nose, mouth corners)
    # Output is a normalized 112x112 RGB facial crop
    aligned_face = recognizer.alignCrop(frame, face)

    # 2. Extract 128-dimensional feature embedding
    feature = recognizer.feature(aligned_face)
    return feature


def run_sface_recognition_test(
    camera_index: int = 0,
    yunet_path: str = DEFAULT_YUNET_PATH,
    sface_path: str = DEFAULT_SFACE_PATH,
    similarity_threshold: float = COSINE_SIMILARITY_THRESHOLD,
):
    """
    Interactive test application:
    - Continuously detects faces with YuNet.
    - Allows user to press 'r' to capture a reference face of a single consenting volunteer.
    - Compares live detected faces against the in-memory reference using Cosine Similarity.
    - Allows user to press 'c' to clear/reset the reference.
    - Exits cleanly on 'q'.
    """
    window_name = "Smart Attendance - SFace Recognition Testing"

    print("==================================================", flush=True)
    print("   SFace Face Recognition Testing Module          ", flush=True)
    print("==================================================", flush=True)
    print(f"[CONFIG] Operational Cosine Threshold: {similarity_threshold:.3f}", flush=True)

    # 1. Load detection and recognition models
    try:
        detector = load_yunet_detector(model_path=yunet_path)
        recognizer = load_sface_recognizer(model_path=sface_path)
    except Exception as e:
        sys.exit(1)

    # 2. Open laptop webcam
    print(f"[INFO] Opening webcam at index {camera_index}...", flush=True)
    cap = cv2.VideoCapture(camera_index)

    if not cap.isOpened():
        print(f"\n[ERROR] Unable to access camera at index {camera_index}.", flush=True)
        print("[TROUBLESHOOTING]: Check if camera is in use or blocked by privacy settings.", flush=True)
        sys.exit(1)

    print("[SUCCESS] Webcam initialized successfully!", flush=True)
    print("\n[CONTROLS]:")
    print("  'r' : Capture 1 reference face (Ensure only 1 consenting volunteer is in view)")
    print("  'c' : Clear / Reset reference face")
    print("  'q' : Quit application and release camera\n", flush=True)

    # In-memory storage for reference embedding (NEVER saved to disk)
    reference_feature = None
    notification_msg = "Press 'r' when 1 consenting volunteer is ready"
    notification_color = (0, 200, 255)  # Orange/Yellow
    notification_time = time.time()

    prev_time = time.time()
    fps = 0.0

    try:
        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                print("[WARNING] Failed to grab frame. Exiting.", flush=True)
                break

            # Calculate FPS
            curr_time = time.time()
            time_diff = curr_time - prev_time
            if time_diff > 0:
                fps = 0.9 * fps + 0.1 * (1.0 / time_diff) if fps > 0 else (1.0 / time_diff)
            prev_time = curr_time

            # Update YuNet input size to current frame dimensions
            frame_h, frame_w, _ = frame.shape
            detector.setInputSize((frame_w, frame_h))

            # Detect faces
            _, faces = detector.detect(frame)
            face_count = len(faces) if faces is not None else 0

            # Process each detected face
            if faces is not None:
                for face in faces:
                    x, y, w, h = map(int, face[0:4])
                    det_confidence = float(face[14])

                    if reference_feature is None:
                        # No reference captured yet: draw neutral cyan bounding box
                        box_color = (255, 200, 0)
                        label = f"Face: {det_confidence*100:.0f}% (No Ref)"
                    else:
                        # Extract live feature and compute Cosine Similarity against reference
                        try:
                            live_feature = extract_face_feature(recognizer, frame, face)
                            # Cosine Similarity: higher is more similar (range: -1.0 to 1.0)
                            similarity = recognizer.match(
                                reference_feature, live_feature, cv2.FaceRecognizerSF_FR_COSINE
                            )

                            if similarity >= similarity_threshold:
                                box_color = (0, 255, 0)  # Green
                                label = f"Provisional Match: {similarity:.2f}"
                            else:
                                box_color = (0, 0, 255)  # Red
                                label = f"Different: {similarity:.2f}"
                        except Exception as err:
                            box_color = (0, 165, 255)
                            label = "Align Error"

                    # Draw bounding box
                    cv2.rectangle(frame, (x, y), (x + w, y + h), box_color, 2)

                    # Draw label banner
                    lbl_size, baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
                    top_y = max(y, lbl_size[1] + 10)
                    cv2.rectangle(
                        frame,
                        (x, top_y - lbl_size[1] - 4),
                        (x + lbl_size[0], top_y + baseline - 4),
                        box_color,
                        cv2.FILLED,
                    )
                    cv2.putText(
                        frame,
                        label,
                        (x, top_y - 4),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (0, 0, 0),
                        1,
                        cv2.LINE_AA,
                    )

            # Draw top UI status banner
            overlay = frame.copy()
            cv2.rectangle(overlay, (0, 0), (frame_w, 65), (25, 25, 25), -1)
            cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)

            # Line 1: Reference status
            ref_status_text = (
                "Reference: [ACTIVE - IN RAM]" if reference_feature is not None else "Reference: [NONE]"
            )
            ref_status_color = (0, 255, 0) if reference_feature is not None else (0, 200, 255)
            cv2.putText(
                frame,
                ref_status_text,
                (15, 24),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                ref_status_color,
                2,
                cv2.LINE_AA,
            )

            # Line 1 (Right): Threshold & FPS
            cv2.putText(
                frame,
                f"Thresh: {similarity_threshold:.3f} | FPS: {fps:.1f}",
                (frame_w - 260, 24),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (200, 200, 200),
                1,
                cv2.LINE_AA,
            )

            # Line 2: Notification / Instruction
            cv2.putText(
                frame,
                notification_msg,
                (15, 52),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                notification_color,
                1,
                cv2.LINE_AA,
            )

            # Controls hint (Bottom bar)
            controls_text = "Controls: 'r' = Capture Ref | 'c' = Clear Ref | 'q' = Quit"
            cv2.putText(
                frame,
                controls_text,
                (15, frame_h - 15),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )

            # Render frame
            cv2.imshow(window_name, frame)

            # Key detection
            key = cv2.waitKey(1) & 0xFF

            if key == ord("q"):
                print("[INFO] 'q' pressed. Closing SFace testing window...", flush=True)
                break

            elif key == ord("r"):
                # Consent & Single Face Validation Check
                if face_count == 0:
                    notification_msg = "CANNOT CAPTURE: No face detected in frame!"
                    notification_color = (0, 0, 255)  # Red
                    print("[WARN] Capture attempt failed: No face detected.", flush=True)
                elif face_count > 1:
                    notification_msg = "BLOCKED: Multiple faces! Ensure only 1 consenting volunteer is visible."
                    notification_color = (0, 0, 255)  # Red
                    print("[WARN] Capture blocked: Multiple faces in view.", flush=True)
                else:
                    # Exactly 1 face detected: Extract and store in RAM
                    try:
                        reference_feature = extract_face_feature(recognizer, frame, faces[0])
                        notification_msg = "SUCCESS: Reference captured! Comparing live faces..."
                        notification_color = (0, 255, 0)  # Green
                        print(
                            f"[SUCCESS] Reference feature vector extracted (Shape: {reference_feature.shape}). Kept in RAM only.",
                            flush=True,
                        )
                    except Exception as err:
                        notification_msg = f"ERROR during capture: {err}"
                        notification_color = (0, 0, 255)

            elif key == ord("c"):
                # Reset reference
                reference_feature = None
                notification_msg = "Reference cleared. Press 'r' when next volunteer is ready."
                notification_color = (0, 200, 255)
                print("[INFO] Reference feature vector cleared from RAM.", flush=True)

    except Exception as e:
        print(f"\n[ERROR] An unexpected error occurred: {e}", flush=True)

    finally:
        # Crucial clean-up
        print("[INFO] Releasing webcam hardware...", flush=True)
        cap.release()
        cv2.destroyAllWindows()
        print("[INFO] Camera released and windows closed cleanly.", flush=True)
        print("==================================================", flush=True)


if __name__ == "__main__":
    run_sface_recognition_test()
