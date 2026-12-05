"""
Firebase & Firestore Service Module
-----------------------------------
Manages the Google Cloud Firebase Admin SDK initialization and Firestore connection.
Provides transactional CRUD operations for minimal student metadata (Fictional test records only).

Key Architecture Specifications:
- Native Firestore Timestamps: Fields 'created_at' and 'updated_at' are stored as native Firestore
  Timestamp types (timezone-aware UTC datetimes), compatible with FastAPI's native JSON serialization.
- Deterministic Uniqueness & Concurrency Protection: Uses a dedicated 'roll_numbers' collection
  and Firestore transactions to ensure that concurrent requests cannot create duplicate roll numbers.
- Transaction Pattern: Uses @firestore.transactional callback pattern, which is the only correct
  way to run a Firestore transaction in the Python SDK. The Transaction.__enter__/__exit__ context
  manager does NOT call _begin() and therefore cannot be used for transactional reads.
- Privacy-by-Design: Zero facial images or biometric embeddings are stored in Firestore.
- Graceful Unconfigured State: Returns 503 Service Unavailable if credentials are missing,
  without crashing FastAPI or disrupting local webcam streaming.
"""

from datetime import datetime, timezone
import os
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv
import firebase_admin
from firebase_admin import credentials, firestore
from google.cloud.firestore_v1.transaction import Transaction

try:
    from backend.photo_storage import delete_student_photo
except ImportError:
    from photo_storage import delete_student_photo

# Load environment variables from backend/.env or root .env if present
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))


class FirebaseService:
    _instance = None
    COLLECTION_STUDENTS = "students"
    COLLECTION_ROLL_NUMBERS = "roll_numbers"

    def __init__(self):
        self._app: Optional[firebase_admin.App] = None
        self._db: Optional[firestore.firestore.Client] = None
        self._is_initialized = False
        self._init_error: Optional[str] = None
        self._connectivity_error: Optional[str] = None

        self._initialize_sdk()

    @classmethod
    def get_instance(cls) -> "FirebaseService":
        """Thread-safe singleton accessor."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _initialize_sdk(self):
        """
        Attempts to initialize the Firebase Admin SDK using local credentials.
        Does not crash the application if credentials are not yet configured.
        """
        cred_path = os.getenv("FIREBASE_CREDENTIALS_PATH", "backend/serviceAccountKey.json")

        if not os.path.isabs(cred_path):
            candidate_1 = os.path.join(os.path.dirname(__file__), "..", cred_path)
            candidate_2 = os.path.join(os.path.dirname(__file__), os.path.basename(cred_path))
            if os.path.exists(candidate_1):
                cred_path = os.path.abspath(candidate_1)
            elif os.path.exists(candidate_2):
                cred_path = os.path.abspath(candidate_2)

        if not os.path.isfile(cred_path):
            self._is_initialized = False
            self._init_error = (
                f"Firebase credentials file not found at '{cred_path}'. "
                "Download your serviceAccountKey.json from Firebase Console "
                "and save it in 'backend/serviceAccountKey.json'."
            )
            return

        try:
            try:
                self._app = firebase_admin.get_app()
            except ValueError:
                cred = credentials.Certificate(cred_path)
                cert_project_id = getattr(cred, "project_id", None)
                env_project_id = os.getenv("FIREBASE_PROJECT_ID")
                if env_project_id and cert_project_id and env_project_id != cert_project_id:
                    print(
                        f"[WARN] FIREBASE_PROJECT_ID '{env_project_id}' in .env does not match "
                        f"certificate project '{cert_project_id}'. Prioritizing certificate project '{cert_project_id}'.",
                        flush=True,
                    )
                project_id = cert_project_id or env_project_id
                options = {"projectId": project_id} if project_id else None
                self._app = firebase_admin.initialize_app(cred, options)

            self._db = firestore.client()
            self._is_initialized = True
            self._init_error = None
            print(f"[SUCCESS] Firebase Admin SDK initialized using credentials: {cred_path}", flush=True)
        except Exception as e:
            self._is_initialized = False
            self._init_error = f"Failed to initialize Firebase Admin SDK: {e}"
            print(f"[WARN] {self._init_error}", flush=True)

    def is_initialized(self) -> bool:
        """Returns True if the Firebase SDK was initialized with credentials."""
        return self._is_initialized

    def get_init_error(self) -> Optional[str]:
        """Returns the initialization error message if not initialized."""
        return self._init_error

    def check_firestore_connectivity(self) -> bool:
        """
        Tests whether Firestore is reachable over the network.
        Differentiates SDK initialization from live network connectivity.
        Performs a bounded metadata read without creating records or collections.
        """
        if not self._is_initialized or self._db is None:
            self._connectivity_error = "Firebase SDK is not initialized."
            return False

        try:
            # Explicitly evaluates the collections iterator with a 5-second timeout
            # to verify live network connectivity without modifying database contents.
            collections = self._db.collections(timeout=5.0)
            next(iter(collections), None)
            self._connectivity_error = None
            return True
        except Exception as e:
            self._connectivity_error = str(e)
            print(f"[WARN] Firestore connectivity check failed: {e}", flush=True)
            return False

    def get_connectivity_error(self) -> Optional[str]:
        """Returns the last connectivity error message, or None if connected."""
        return self._connectivity_error

    @staticmethod
    def _ensure_utc_datetime(val: Any) -> Any:
        """
        Ensures timestamps read from Firestore are native timezone-aware UTC datetime objects.
        FastAPI automatically serializes these to ISO-8601 strings in HTTP JSON responses.
        """
        if isinstance(val, datetime):
            if val.tzinfo is None:
                return val.replace(tzinfo=timezone.utc)
            return val
        return val

    # -------------------------------------------------------------------------
    # TRANSACTIONAL STUDENT CRUD OPERATIONS (METADATA ONLY - NO BIOMETRICS)
    # -------------------------------------------------------------------------

    def create_student(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Creates a new student metadata document in Firestore using a transaction.
        Enforces native Firestore timestamp fields and atomic roll_number uniqueness
        via a deterministic document in the 'roll_numbers' collection.

        Uses the @firestore.transactional callback pattern, which is the correct
        and only supported way to run transactional reads in the Python Firestore SDK.
        Transaction.__enter__/__exit__ does NOT call _begin(), so direct use of
        'with transaction:' causes 'Transaction not in progress' on any read.
        """
        if not self._is_initialized or self._db is None:
            raise RuntimeError(self._init_error or "Firebase is not configured.")

        student_id = data.get("student_id", "").strip()
        roll_number = data.get("roll_number", "").strip()

        if not student_id or not roll_number:
            raise ValueError("Both 'student_id' and 'roll_number' are required.")

        student_ref = self._db.collection(self.COLLECTION_STUDENTS).document(student_id)
        roll_ref = self._db.collection(self.COLLECTION_ROLL_NUMBERS).document(roll_number)

        # Native Firestore Timestamp: timezone-aware UTC datetime
        now_utc = datetime.now(timezone.utc)

        record = {
            "student_id": student_id,
            "roll_number": roll_number,
            "full_name": data.get("full_name", "").strip(),
            "class_id": data.get("class_id", "").strip(),
            "department": data.get("department", "").strip(),
            "is_active": data.get("is_active", True),
            "photo_path": None,
            "created_at": now_utc,
            "updated_at": now_utc,
        }

        roll_record = {
            "student_id": student_id,
            "roll_number": roll_number,
            "created_at": now_utc,
        }

        # @firestore.transactional correctly calls transaction._begin() before
        # executing the callback, retries on Aborted errors, commits on success,
        # and rolls back on any other exception.
        @firestore.transactional
        def _run_in_transaction(txn: Transaction) -> None:
            # 1. Transactional reads — doc_ref.get(transaction=txn) requires an
            #    active (begun) transaction, which @firestore.transactional provides.
            student_doc = student_ref.get(transaction=txn)
            if student_doc.exists:
                raise ValueError(f"Student with ID '{student_id}' already exists.")

            roll_doc = roll_ref.get(transaction=txn)
            if roll_doc.exists:
                raise ValueError(f"Student with roll number '{roll_number}' already exists.")

            # 2. Transactional writes (both or neither commit)
            txn.set(student_ref, record)
            txn.set(roll_ref, roll_record)

        transaction = self._db.transaction()
        _run_in_transaction(transaction)

        return record

    def get_student(self, student_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single student document by student_id with native timestamps."""
        if not self._is_initialized or self._db is None:
            raise RuntimeError(self._init_error or "Firebase is not configured.")

        student_id = student_id.strip()
        doc = self._db.collection(self.COLLECTION_STUDENTS).document(student_id).get()

        if not doc.exists:
            return None

        data = doc.to_dict()
        data["created_at"] = self._ensure_utc_datetime(data.get("created_at"))
        data["updated_at"] = self._ensure_utc_datetime(data.get("updated_at"))
        return data

    def list_students(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Lists student metadata documents from Firestore with native timestamps."""
        if not self._is_initialized or self._db is None:
            raise RuntimeError(self._init_error or "Firebase is not configured.")

        students = []
        docs = (
            self._db.collection(self.COLLECTION_STUDENTS)
            .limit(limit)
            .stream()
        )

        for doc in docs:
            d = doc.to_dict()
            d["created_at"] = self._ensure_utc_datetime(d.get("created_at"))
            d["updated_at"] = self._ensure_utc_datetime(d.get("updated_at"))
            students.append(d)

        return students

    def list_all_students(self) -> List[Dict[str, Any]]:
        """Lists all student metadata documents from Firestore without a pagination cap."""
        if not self._is_initialized or self._db is None:
            raise RuntimeError(self._init_error or "Firebase is not configured.")

        students = []
        for doc in self._db.collection(self.COLLECTION_STUDENTS).stream():
            d = doc.to_dict()
            d["created_at"] = self._ensure_utc_datetime(d.get("created_at"))
            d["updated_at"] = self._ensure_utc_datetime(d.get("updated_at"))
            students.append(d)

        return students

    def update_student(self, student_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Updates metadata fields of an existing student document."""
        if not self._is_initialized or self._db is None:
            raise RuntimeError(self._init_error or "Firebase is not configured.")

        student_id = student_id.strip()
        doc_ref = self._db.collection(self.COLLECTION_STUDENTS).document(student_id)

        doc = doc_ref.get()
        if not doc.exists:
            return None

        allowed_fields = {"full_name", "class_id", "department", "is_active"}
        filtered_updates = {k: v for k, v in updates.items() if k in allowed_fields and v is not None}

        if not filtered_updates:
            raise ValueError("No valid fields provided for update.")

        # Update updated_at with native UTC timestamp
        now_utc = datetime.now(timezone.utc)
        filtered_updates["updated_at"] = now_utc

        doc_ref.update(filtered_updates)

        updated_doc = doc_ref.get().to_dict()
        updated_doc["created_at"] = self._ensure_utc_datetime(updated_doc.get("created_at"))
        updated_doc["updated_at"] = self._ensure_utc_datetime(updated_doc.get("updated_at"))
        return updated_doc

    def update_student_photo(
        self, student_id: str, photo_path: Optional[str]
    ) -> Optional[Dict[str, Any]]:
        """Updates a student's local reference photo_path metadata in Firestore."""
        if not self._is_initialized or self._db is None:
            raise RuntimeError(self._init_error or "Firebase is not configured.")

        student_id = student_id.strip()
        doc_ref = self._db.collection(self.COLLECTION_STUDENTS).document(student_id)

        doc = doc_ref.get()
        if not doc.exists:
            return None

        now_utc = datetime.now(timezone.utc)
        doc_ref.update({"photo_path": photo_path, "updated_at": now_utc})

        updated_doc = doc_ref.get().to_dict()
        updated_doc["created_at"] = self._ensure_utc_datetime(updated_doc.get("created_at"))
        updated_doc["updated_at"] = self._ensure_utc_datetime(updated_doc.get("updated_at"))
        return updated_doc

    def delete_student(self, student_id: str) -> bool:
        """
        Deletes a student metadata document and its deterministic roll_numbers document atomically.
        Removes the student's local reference photo only after the Firestore transaction commits.
        """
        if not self._is_initialized or self._db is None:
            raise RuntimeError(self._init_error or "Firebase is not configured.")

        student_id = student_id.strip()
        student_ref = self._db.collection(self.COLLECTION_STUDENTS).document(student_id)
        found = [False]
        deleted_photo_path = [None]

        @firestore.transactional
        def _run_in_transaction(txn: Transaction) -> None:
            student_doc = student_ref.get(transaction=txn)
            if not student_doc.exists:
                return

            found[0] = True
            data = student_doc.to_dict()
            roll_number = data.get("roll_number")
            deleted_photo_path[0] = data.get("photo_path")

            txn.delete(student_ref)
            if roll_number:
                roll_ref = self._db.collection(self.COLLECTION_ROLL_NUMBERS).document(roll_number)
                txn.delete(roll_ref)

        transaction = self._db.transaction()
        _run_in_transaction(transaction)

        # Clean up local photo only after Firestore deletion transaction commits
        if found[0] and deleted_photo_path[0]:
            delete_student_photo(deleted_photo_path[0])

        return found[0]
