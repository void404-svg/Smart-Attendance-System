"""
Smart Face Attendance - Core Backend API (Module 4)
---------------------------------------------------
FastAPI application providing endpoints for:
- System health checks (reporting model loading and camera status without accessing hardware)
- Thread-safe camera session start / stop management
- In-memory volunteer enrollment and right-to-erasure deletion
- Static image face detection and recognition
"""

from contextlib import asynccontextmanager
import os
import sys
from typing import Any, Dict, List, Optional

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import cv2
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
import numpy as np
from pydantic import BaseModel, Field

from backend.camera_manager import CameraManager
from backend.firebase_service import FirebaseService
from backend.photo_storage import (
    ALLOWED_CONTENT_TYPES,
    MAX_IMAGE_SIZE_BYTES,
    detect_image_extension,
    save_student_photo_with_commit,
    validate_student_id,
)
from backend.vision_service import VisionService


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager:
    Initializes vision, camera, and Firebase services on startup,
    and guarantees clean camera hardware release on shutdown.
    """
    print("[FASTAPI] Server startup: Initializing Vision, Camera & Firebase services...", flush=True)
    # Ensure vision models and Firebase service are initialized
    vision_service = VisionService.get_instance()
    fb_service = FirebaseService.get_instance()
    if fb_service.is_initialized():
        vision_service.load_student_embeddings(fb_service)
    yield
    print("[FASTAPI] Server shutdown: Ensuring camera resources are released...", flush=True)
    CameraManager.get_instance().stop_session()


app = FastAPI(
    title="Smart Face Recognition Attendance API",
    description="Backend service providing computer vision APIs for classroom attendance.",
    version="1.0.0",
    lifespan=lifespan,
)

# Enable CORS for local testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def decode_and_validate_image_with_meta(file: UploadFile):
    """
    Validates uploaded file MIME type, size limit, actual image magic-byte signature,
    and decodes into OpenCV BGR format. Returns (image_bgr, raw_bytes, extension).
    """
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported image format '{file.content_type}'. Please upload JPEG, PNG, or WebP.",
        )

    contents = await file.read()
    if len(contents) > MAX_IMAGE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image size exceeds the 5MB limit ({len(contents) / (1024*1024):.2f}MB).",
        )

    actual_ext = detect_image_extension(contents)
    if actual_ext is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image signature. File contents must be a valid JPEG, PNG, or WebP image.",
        )

    # Decode bytes to OpenCV BGR image
    np_arr = np.frombuffer(contents, np.uint8)
    image_bgr = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    if image_bgr is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupted or invalid image file. OpenCV could not decode the image.",
        )

    return image_bgr, contents, actual_ext


async def decode_and_validate_image(file: UploadFile) -> np.ndarray:
    """
    Validates uploaded file MIME type, size limit, signature, and decodes into OpenCV BGR format.
    """
    image_bgr, _, _ = await decode_and_validate_image_with_meta(file)
    return image_bgr


# -----------------------------------------------------------------------------
# 1. ROOT & HEALTH ENDPOINTS
# -----------------------------------------------------------------------------


@app.get("/", tags=["General"])
def root_welcome():
    """Welcoming endpoint with interactive Swagger docs reference."""
    return {
        "project": "Smart Face Recognition Attendance System",
        "module": "Module 4 - FastAPI Backend",
        "status": "online",
        "interactive_docs_url": "/docs",
    }


@app.get("/api/health", tags=["General"])
def system_health():
    """
    Reports system status:
    - YuNet & SFace model loading status
    - In-memory volunteer count
    - Camera session status
    - Firebase SDK initialization status
    - Firestore live connectivity status
    NOTE: This endpoint strictly reports state and does NOT open or access the webcam hardware.
    """
    vision_status = VisionService.get_instance().get_models_status()
    camera_active = CameraManager.get_instance().is_active()

    fb_service = FirebaseService.get_instance()
    fb_initialized = fb_service.is_initialized()
    # Differentiate SDK initialization from live network connectivity
    firestore_connected = fb_service.check_firestore_connectivity() if fb_initialized else False

    is_healthy = (
        vision_status["yunet_loaded"]
        and vision_status["sface_loaded"]
        and fb_initialized
        and firestore_connected
    )

    return {
        "status": "healthy" if is_healthy else "degraded",
        "models": vision_status,
        "camera": {
            "camera_session_active": camera_active
        },
        "firebase": {
            "firebase_sdk_initialized": fb_initialized,
            "firestore_connected": firestore_connected,
            "configuration_error": fb_service.get_init_error() if not fb_initialized else None,
            "connectivity_error": fb_service.get_connectivity_error() if (fb_initialized and not firestore_connected) else None,
        },
    }


# -----------------------------------------------------------------------------
# 2. CAMERA MANAGEMENT ENDPOINTS
# -----------------------------------------------------------------------------


@app.post("/api/camera/start", tags=["Camera Management"])
def start_camera_session(camera_index: int = Query(0, description="Webcam index (0 for laptop default)")):
    """
    Starts a live webcam session.
    Guarantees only ONE camera session can run at a time.
    """
    cam_mgr = CameraManager.get_instance()
    try:
        result = cam_mgr.start_session(camera_index=camera_index)
        return result
    except RuntimeError as e:
        msg = str(e)
        if "already active" in msg:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=msg)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=msg)


@app.post("/api/camera/stop", tags=["Camera Management"])
def stop_camera_session():
    """
    Stops the active webcam session and releases hardware safely.
    """
    cam_mgr = CameraManager.get_instance()
    return cam_mgr.stop_session()


@app.get("/api/camera/status", tags=["Camera Management"])
def get_camera_status():
    """Checks whether the camera is currently in use."""
    return {"camera_session_active": CameraManager.get_instance().is_active()}


@app.get("/api/camera/stream", tags=["Camera Management"])
def get_camera_stream():
    """
    Live MJPEG webcam video stream.
    Requires an explicit active camera session started via POST /api/camera/start.
    Returns 409 Conflict if no camera session is active.
    Streams frames encoded as multipart/x-mixed-replace.
    """
    cam_mgr = CameraManager.get_instance()
    if not cam_mgr.is_active():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Camera session is not active. Call /api/camera/start first.",
        )

    return StreamingResponse(
        cam_mgr.get_mjpeg_stream(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


# -----------------------------------------------------------------------------
# 3. VOLUNTEER ENROLLMENT (IN-MEMORY / RAM ONLY)
# -----------------------------------------------------------------------------


@app.post("/api/volunteers/enroll", tags=["Volunteers (Temporary RAM)"])
async def enroll_volunteer(
    name: str = Form(..., description="Full name or identifier of the consenting volunteer"),
    file: UploadFile = File(..., description="Clear portrait photo containing exactly one face"),
):
    """
    Enrolls a consenting test volunteer into temporary in-memory RAM storage.
    - Validates image.
    - Ensures exactly ONE face is present.
    - Extracts 128-d feature embedding and stores in RAM (never on disk).
    """
    image_bgr = await decode_and_validate_image(file)
    vision_service = VisionService.get_instance()

    try:
        result = vision_service.enroll_volunteer(name=name, image_bgr=image_bgr)
        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@app.get("/api/volunteers", tags=["Volunteers (Temporary RAM)"])
def list_enrolled_volunteers():
    """Lists currently enrolled volunteers stored in memory."""
    return {
        "total_enrolled": len(VisionService.get_instance().list_volunteers()),
        "volunteers": VisionService.get_instance().list_volunteers(),
    }


@app.delete("/api/volunteers/{name}", tags=["Volunteers (Temporary RAM)"])
def delete_volunteer(name: str):
    """
    Permanently removes a volunteer's embedding from memory (testing Right to Erasure).
    """
    success = VisionService.get_instance().delete_volunteer(name)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Volunteer '{name}' not found in in-memory storage.",
        )
    return {"status": "deleted", "name": name, "message": "Biometric embedding purged from RAM."}


# -----------------------------------------------------------------------------
# 4. STATIC IMAGE RECOGNITION
# -----------------------------------------------------------------------------


@app.post("/api/recognize/image", tags=["Face Recognition"])
async def recognize_image(
    file: UploadFile = File(..., description="Image to detect and recognize faces from"),
    threshold: float = Query(0.363, description="Cosine similarity threshold for matching"),
):
    """
    Upload an image to detect all faces and compare them against in-memory enrolled volunteers.
    Returns bounding boxes, detection confidence, and match results.
    """
    image_bgr = await decode_and_validate_image(file)
    vision_service = VisionService.get_instance()

    try:
        results = vision_service.recognize_faces(image_bgr=image_bgr, threshold=threshold)
        return {
            "total_faces_detected": len(results),
            "faces": results,
        }
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


# -----------------------------------------------------------------------------
# 5. FIRESTORE STUDENT MANAGEMENT (METADATA ONLY - NO BIOMETRICS)
# -----------------------------------------------------------------------------


class StudentCreate(BaseModel):
    student_id: str = Field(..., min_length=1, max_length=50, description="Unique student ID")
    roll_number: str = Field(..., min_length=1, max_length=50, description="Unique roll number")
    full_name: str = Field(..., min_length=1, max_length=100, description="Full name")
    class_id: str = Field(..., min_length=1, max_length=50, description="Class/section identifier")
    department: str = Field(..., min_length=1, max_length=100, description="Academic department")
    is_active: bool = Field(default=True, description="Active enrollment status")


class StudentUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=100)
    class_id: Optional[str] = Field(default=None, max_length=50)
    department: Optional[str] = Field(default=None, max_length=100)
    is_active: Optional[bool] = Field(default=None)


@app.post("/api/students", tags=["Students (Firestore)"], status_code=status.HTTP_201_CREATED)
def create_student(student: StudentCreate):
    """
    Creates a new student metadata document in Cloud Firestore.
    Stores metadata only: student_id, roll_number, full_name, class_id, department, is_active.
    Zero facial images or biometric embeddings are stored.
    """
    fb_service = FirebaseService.get_instance()
    try:
        record = fb_service.create_student(student.model_dump())
        return record
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))


@app.get("/api/students", tags=["Students (Firestore)"])
def list_students(limit: int = Query(50, ge=1, le=100, description="Maximum records to retrieve")):
    """
    Lists student metadata documents from Cloud Firestore.
    """
    fb_service = FirebaseService.get_instance()
    try:
        students = fb_service.list_students(limit=limit)
        return {
            "total": len(students),
            "students": students,
        }
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))


@app.get("/api/students/{student_id}", tags=["Students (Firestore)"])
def get_student(student_id: str):
    """
    Retrieves a student metadata record by student_id.
    """
    fb_service = FirebaseService.get_instance()
    try:
        student = fb_service.get_student(student_id)
        if not student:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Student with ID '{student_id}' not found.",
            )
        return student
    except HTTPException:
        raise
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))


@app.put("/api/students/{student_id}", tags=["Students (Firestore)"])
def update_student(student_id: str, updates: StudentUpdate):
    """
    Updates student metadata fields (full_name, class_id, department, is_active).
    """
    fb_service = FirebaseService.get_instance()
    try:
        updated = fb_service.update_student(student_id, updates.model_dump(exclude_unset=True))
        if not updated:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Student with ID '{student_id}' not found.",
            )
        VisionService.get_instance().sync_student_after_update(updated)
        return updated
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))


@app.delete("/api/students/{student_id}", tags=["Students (Firestore)"])
def delete_student(student_id: str):
    """
    Deletes a student metadata document from Cloud Firestore.
    """
    fb_service = FirebaseService.get_instance()
    try:
        deleted = fb_service.delete_student(student_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Student with ID '{student_id}' not found.",
            )
        VisionService.get_instance().remove_student_embedding(student_id)
        return {
            "status": "deleted",
            "student_id": student_id,
            "message": "Student metadata document permanently removed from Firestore.",
        }
    except HTTPException:
        raise
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))


@app.post("/api/students/{student_id}/photo", tags=["Students (Firestore)"])
async def upload_student_photo(
    student_id: str,
    file: UploadFile = File(..., description="Single-face reference portrait (JPEG, PNG, or WebP)"),
):
    """
    Uploads or replaces a student's single local reference photo in `backend/student_photos/`.
    Validates student_id format, image signature, 5 MB limit, and YuNet single-face requirement.
    """
    try:
        clean_id = validate_student_id(student_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    fb_service = FirebaseService.get_instance()
    try:
        existing_student = fb_service.get_student(clean_id)
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    if not existing_student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student with ID '{clean_id}' not found.",
        )

    image_bgr, contents, ext = await decode_and_validate_image_with_meta(file)

    vision_service = VisionService.get_instance()
    try:
        face_count, faces = vision_service.detect_faces(image_bgr)
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

    if face_count == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No face detected in the uploaded image. Please upload a clear portrait.",
        )
    if face_count > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Multiple faces detected ({face_count}). Reference photo must contain exactly one face.",
        )

    old_photo_path = existing_student.get("photo_path")

    def _commit_photo_metadata(new_rel_path: str) -> None:
        updated = fb_service.update_student_photo(clean_id, new_rel_path)
        if updated is None:
            raise RuntimeError(f"Student '{clean_id}' disappeared before photo metadata could be saved.")

    try:
        saved_rel_path = save_student_photo_with_commit(
            student_id=clean_id,
            contents=contents,
            extension=ext,
            old_photo_path=old_photo_path,
            commit_fn=_commit_photo_metadata,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Failed to persist student photo metadata: {e}",
        )

    # Refresh active student embedding cache (or evict if extraction fails / inactive)
    vision_service.upsert_student_embedding_from_image(existing_student, image_bgr, faces[0])

    return {
        "status": "uploaded",
        "student_id": clean_id,
        "photo_path": saved_rel_path,
        "faces_detected": 1,
        "message": "Student reference photo saved successfully.",
    }


if __name__ == "__main__":
    import uvicorn

    # Run strictly bound to localhost (127.0.0.1) with 1 worker process
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True, workers=1)
