from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime, timedelta
from passlib.context import CryptContext
import jwt
import sqlite3
from sqlite3 import Error
import mysql.connector
from mysql.connector import Error
import face_recognition
import numpy as np
import cv2
import base64
from geopy.distance import geodesic
import io
from PIL import Image
import os
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

# Configuration
SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 1440  # 24 hours
BASE_LOCATION_RADIUS = 1000000# meters
ALLOWED_TIME_BUFFER = 15  # minutes
WARNING_THRESHOLD = 3
BASE_STORAGE_PATH = "storage"

USER_STORAGE = f"{BASE_STORAGE_PATH}/users"
ATTENDANCE_STORAGE = f"{BASE_STORAGE_PATH}/attendance"

os.makedirs(USER_STORAGE, exist_ok=True)
os.makedirs(ATTENDANCE_STORAGE, exist_ok=True)



app = FastAPI(title="Face Recognition Attendance System")
security = HTTPBearer()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],      # Allow all origins
    allow_credentials=True,
    allow_methods=["*"],      # Allow all HTTP methods
    allow_headers=["*"],      # Allow all headers
)

app.mount("/storage", StaticFiles(directory="storage"), name="storage")

@app.get("/")
async def root():
    return RedirectResponse(url="/docs")

# Database configuration
MYSQL_HOST = "localhost"
MYSQL_USER = "root"
MYSQL_PASSWORD = "Abhijeet@7654"
MYSQL_DATABASE = "attendance_system"

# Pydantic Models
class UserRegistration(BaseModel):
    name: str
    employee_id: str
    email: EmailStr
    mobile_number: str
    password: str

class UserLogin(BaseModel):
    employee_id: str
    password: str
    shift: Optional[str] = "general"  # A, B, C, or general

class UpdateUser(BaseModel):
    name: Optional[str]
    email: Optional[EmailStr]
    mobile_number: Optional[str]
    role: Optional[str]  # admin / employee
    registration_status: Optional[str]  # approved / rejected
    password: Optional[str]

class UserStatusUpdate(BaseModel):
    user_id: int
    is_active: bool


class AdminApproval(BaseModel):
    user_id: int
    base_location_lat: float
    base_location_lon: float
    base_location_name: str

class AttendanceVerification(BaseModel):
    latitude: float
    longitude: float

class ManualAttendanceApproval(BaseModel):
    attendance_id: int
    admin_status: str  # approved, rejected
    remarks: Optional[str] = None

# Database Connection
def get_db_connection():
    try:
        conn = mysql.connector.connect(
            host=MYSQL_HOST,
            user=MYSQL_USER,
            password=MYSQL_PASSWORD,
            database=MYSQL_DATABASE
        )
        return conn
    except Error as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

# Utility Functions
def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def decode_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    payload = decode_token(token)
    return payload

def calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance in meters between two coordinates"""
    return geodesic((lat1, lon1), (lat2, lon2)).meters

def get_shift_timings(shift: str):
    """Return shift start and end times"""
    shifts = {
        "A": {"start": "06:00:00", "end": "14:00:00"},
        "B": {"start": "14:00:00", "end": "22:00:00"},
        "C": {"start": "22:00:00", "end": "06:00:00"},
        "general": {"start": "09:00:00", "end": "17:00:00"}
    }
    return shifts.get(shift, shifts["general"])

def save_image_to_disk(image_bytes: bytes, path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(image_bytes)

def save_document_to_disk(file_bytes: bytes, path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(file_bytes)

def save_attendance_image(image_bytes: bytes, user_id: int, attendance_type: str) -> str:
    """
    attendance_type: check_in or check_out
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    image_path = f"{ATTENDANCE_STORAGE}/{user_id}/{attendance_type}_{timestamp}.jpg"
    save_image_to_disk(image_bytes, image_path)
    return image_path


def extract_and_save_face_frames(video_bytes: bytes, user_id: int) -> list:
    face_paths = []
    face_encodings = []
    temp_video = f"temp_{user_id}.mp4"
    with open(temp_video, "wb") as f:
        f.write(video_bytes)

    cap = cv2.VideoCapture(temp_video)
    count = 0

    user_face_dir = f"{USER_STORAGE}/{user_id}/face"
    os.makedirs(user_face_dir, exist_ok=True)

    while cap.isOpened() and count < 30:
        ret, frame = cap.read()
        if not ret:
            break

        if count % 10 == 0:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            encodings = face_recognition.face_encodings(rgb)

            if encodings:
                img_path = f"{user_face_dir}/face_{count}.jpg"
                cv2.imwrite(img_path, frame)
                face_paths.append(img_path)
                face_encodings.append(encodings[0].tobytes())

        count += 1

    cap.release()
    os.remove(temp_video)

    return face_paths, face_encodings


# def encode_face_from_video(video_bytes: bytes) -> List[bytes]:
#     """Extract face encodings from video frames"""
#     encodings = []
    
#     # Save video temporarily
#     temp_video_path = f"temp_video_{datetime.now().timestamp()}.mp4"
#     with open(temp_video_path, "wb") as f:
#         f.write(video_bytes)
    
#     # Read video and extract frames
#     vidcap = cv2.VideoCapture(temp_video_path)
#     success, image = vidcap.read()
#     frame_count = 0
    
#     while success and frame_count < 30:  # Extract from 30 frames
#         if frame_count % 10 == 0:  # Every 10th frame
#             rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
#             face_encodings = face_recognition.face_encodings(rgb_image)
            
#             if face_encodings:
#                 encodings.append(face_encodings[0].tobytes())
        
#         success, image = vidcap.read()
#         frame_count += 1
    
#     vidcap.release()
#     os.remove(temp_video_path)
    
#     return encodings

def verify_face(live_image_bytes: bytes, stored_encodings: List[bytes]) -> bool:
    """Verify face from live image against stored encodings"""
    try:
        # Load image
        image = Image.open(io.BytesIO(live_image_bytes))
        image_np = np.array(image)
        
        # Get face encoding from live image
        live_encodings = face_recognition.face_encodings(image_np)
        
        if not live_encodings:
            return False
        
        live_encoding = live_encodings[0]
        
        # Compare with stored encodings
        for stored_encoding_bytes in stored_encodings:
            stored_encoding = np.frombuffer(stored_encoding_bytes, dtype=np.float64)
            match = face_recognition.compare_faces([stored_encoding], live_encoding, tolerance=0.5)

            if match[0]:
                return True
        
        return False
    except Exception as e:
        print(f"Face verification error: {str(e)}")
        return False

# API Endpoints

@app.post("/api/register")
async def register_user(
    name: str = Form(...),
    employee_id: str = Form(...),
    email: str = Form(...),
    mobile_number: str = Form(...),
    password: str = Form(...),
    face_video: UploadFile = File(...),
    document: UploadFile = File(...)
):
    """Step 1: User registration with basic details, face video, and document"""
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Check if employee_id or email already exists
        cursor.execute("SELECT id FROM users WHERE employee_id = %s OR email = %s",
                        (employee_id, email))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Employee ID or Email already registered")

        # Hash password
        hashed_pwd = hash_password(password)

        # Read video and document
        video_bytes = await face_video.read()
        doc_bytes = await document.read()

        # Extract face encodings from video
        # face_encodings = encode_face_from_video(video_bytes)
        

        # Insert user
        cursor.execute("""
            INSERT INTO users (name, employee_id, email, mobile_number, password,
                                registration_status, created_at)
            VALUES (%s, %s, %s, %s, %s, 'pending', NOW())
        """, (name, employee_id, email, mobile_number, hashed_pwd,))
        
        user_id = cursor.lastrowid
        face_image_paths, face_encodings = extract_and_save_face_frames(video_bytes, user_id)

        if not face_encodings:
            raise HTTPException(status_code=400, detail="No face detected in video")
        # Store face encodings
        for encoding in face_encodings:
            cursor.execute("""
                INSERT INTO face_encodings (user_id, encoding)
                VALUES (%s, %s)
            """, (user_id, encoding))

        # Store document
        doc_path = f"{USER_STORAGE}/{user_id}/documents/{document.filename}"
        save_document_to_disk(doc_bytes, doc_path)

        cursor.execute("""
            INSERT INTO documents (user_id, document_name, document_path)
            VALUES (%s, %s, %s)
        """, (user_id, document.filename, doc_path))
        
        cursor.execute("""
            UPDATE users
            SET face_image_path = %s,
                document_path = %s
            WHERE id = %s
        """, (face_image_paths[0], doc_path, user_id))

        conn.commit()


        
        return {
            "message": "Registration successful. Waiting for admin approval.",
            "user_id": user_id
        }
    
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@app.get("/api/admin/pending-registrations")
async def get_pending_registrations(current_user: dict = Depends(get_current_user)):
    """Admin: Get all pending user registrations"""
    
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT id, name, employee_id, email, mobile_number, created_at
            FROM users
            WHERE registration_status = 'pending'
            ORDER BY created_at DESC
        """)
        
        users = cursor.fetchall()
        return {"pending_users": users}
    
    finally:
        cursor.close()
        conn.close()

@app.post("/api/admin/approve-user")
async def approve_user(
    approval: AdminApproval,
    current_user: dict = Depends(get_current_user)
):
    """Step 2: Admin approves user and assigns base location"""
    
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Update user status and assign base location
        cursor.execute("""
            UPDATE users
            SET registration_status = 'approved',
                base_location_lat = %s,
                base_location_lon = %s,
                base_location_name = %s,
                approved_at = NOW(),
                approved_by = %s
            WHERE id = %s
        """, (approval.base_location_lat, approval.base_location_lon,
              approval.base_location_name, current_user['user_id'], approval.user_id))
        
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="User not found")
        
        conn.commit()
        return {"message": "User approved successfully"}
    
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@app.get("/api/admin/users")
async def get_all_users(
    role: Optional[str] = None,
    is_active: Optional[bool] = None,
    current_user: dict = Depends(get_current_user)
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        query = """
            SELECT id, employee_id, name, email, mobile_number,
                   role, registration_status, is_active,
                   created_at
            FROM users
            WHERE 1=1
        """
        params = []

        if role:
            query += " AND role = %s"
            params.append(role)

        if is_active is not None:
            query += " AND is_active = %s"
            params.append(is_active)

        query += " ORDER BY created_at DESC"

        cursor.execute(query, params)
        return {"users": cursor.fetchall()}

    finally:
        cursor.close()
        conn.close()

@app.get("/api/admin/employees")
async def get_all_employees(current_user: dict = Depends(get_current_user)):
    """Admin: Get all employees (users with role='employee')"""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT id, employee_id, name, email, mobile_number,
                   base_location_lat, base_location_lon, base_location_name,
                   registration_status, is_active, created_at
            FROM users
            WHERE role = 'employee'
            ORDER BY created_at DESC
        """)

        employees = cursor.fetchall()
        return {"employees": employees}

    finally:
        cursor.close()
        conn.close()

@app.get("/api/admin/profile")
async def get_admin_profile(current_user: dict = Depends(get_current_user)):
    """Admin: Get admin profile information"""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT id, employee_id, name, email, mobile_number, created_at
            FROM users
            WHERE id = %s AND role = 'admin'
        """, (current_user['user_id'],))

        admin = cursor.fetchone()
        if not admin:
            raise HTTPException(status_code=404, detail="Admin not found")

        return {"admin": admin}

    finally:
        cursor.close()
        conn.close()

@app.put("/api/admin/profile")
async def update_admin_profile(
    profile_data: dict,
    current_user: dict = Depends(get_current_user)
):
    """Admin: Update admin profile"""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Build update query dynamically
        fields = []
        values = []

        allowed_fields = ['name', 'email', 'mobile_number']
        for field in allowed_fields:
            if field in profile_data and profile_data[field] is not None:
                fields.append(f"{field} = %s")
                values.append(profile_data[field])

        if not fields:
            raise HTTPException(status_code=400, detail="No valid fields to update")

        values.append(current_user['user_id'])
        query = f"UPDATE users SET {', '.join(fields)} WHERE id = %s AND role = 'admin'"

        cursor.execute(query, values)

        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Admin not found")

        conn.commit()
        return {"message": "Profile updated successfully"}

    finally:
        cursor.close()
        conn.close()

@app.post("/api/admin/change-password")
async def change_admin_password(
    password_data: dict,
    current_user: dict = Depends(get_current_user)
):
    """Admin: Change admin password"""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    if not all(k in password_data for k in ['current_password', 'new_password', 'confirm_password']):
        raise HTTPException(status_code=400, detail="Missing required fields")

    if password_data['new_password'] != password_data['confirm_password']:
        raise HTTPException(status_code=400, detail="New passwords do not match")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # Verify current password
        cursor.execute("""
            SELECT password FROM users WHERE id = %s AND role = 'admin'
        """, (current_user['user_id'],))

        admin = cursor.fetchone()
        if not admin:
            raise HTTPException(status_code=404, detail="Admin not found")

        if not verify_password(password_data['current_password'], admin['password']):
            raise HTTPException(status_code=400, detail="Current password is incorrect")

        # Update password
        hashed_new_password = hash_password(password_data['new_password'])
        cursor.execute("""
            UPDATE users SET password = %s WHERE id = %s AND role = 'admin'
        """, (hashed_new_password, current_user['user_id']))

        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Admin not found")

        conn.commit()
        return {"message": "Password changed successfully"}

    finally:
        cursor.close()
        conn.close()

@app.post("/api/admin/reset-password")
async def reset_employee_password(
    reset_data: dict,
    current_user: dict = Depends(get_current_user)
):
    """Admin: Reset employee password"""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    if not all(k in reset_data for k in ['user_id', 'new_password']):
        raise HTTPException(status_code=400, detail="Missing required fields")

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Check if user exists
        cursor.execute("""
            SELECT id FROM users WHERE id = %s
        """, (reset_data['user_id'],))

        user = cursor.fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Update password
        hashed_new_password = hash_password(reset_data['new_password'])
        cursor.execute("""
            UPDATE users SET password = %s WHERE id = %s
        """, (hashed_new_password, reset_data['user_id']))

        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="User not found")

        conn.commit()
        return {"message": "Password reset successfully"}

    finally:
        cursor.close()
        conn.close()

@app.put("/api/admin/user/update")
async def update_user(
    user_id: int,
    data: UpdateUser,
    current_user: dict = Depends(get_current_user)
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        fields = []
        values = []

        for field, value in data.dict(exclude_unset=True).items():
            fields.append(f"{field} = %s")
            values.append(value)

        if not fields:
            raise HTTPException(status_code=400, detail="No data to update")

        values.append(user_id)

        cursor.execute(
            f"UPDATE users SET {', '.join(fields)} WHERE id = %s",
            values
        )

        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="User not found")

        conn.commit()
        return {"message": "User updated successfully"}

    finally:
        cursor.close()
        conn.close()

@app.put("/api/admin/user/status")
async def update_user_status(
    data: UserStatusUpdate,
    current_user: dict = Depends(get_current_user)
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            UPDATE users
            SET is_active = %s
            WHERE id = %s
        """, (data.is_active, data.user_id))

        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="User not found")

        conn.commit()

        return {
            "message": "User status updated",
            "is_active": data.is_active
        }

    finally:
        cursor.close()
        conn.close()


@app.post("/api/login")
async def login_user(login_data: UserLogin):
    """Step 3: User login with employee_id, password, and shift"""

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # Get user details
        cursor.execute("""
            SELECT id, employee_id, password, name, registration_status, role
            FROM users
            WHERE employee_id = %s AND is_active = TRUE
        """, (login_data.employee_id,))

        user = cursor.fetchone()

        if not user:
            raise HTTPException(status_code=401, detail="Invalid credentials")

        if user['registration_status'] != 'approved':
            raise HTTPException(status_code=403, detail="Account not approved yet")

        if not verify_password(login_data.password, user['password']):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        # Create access token
        token_data = {
            "user_id": user['id'],
            "employee_id": user['employee_id'],
            "role": "employee",
            "shift": login_data.shift
        }
        access_token = create_access_token(token_data)

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user_name": user['name'],
            "shift": login_data.shift
        }

    finally:
        cursor.close()
        conn.close()

@app.post("/api/auth/admin/login")
async def admin_login(username: str = Form(...), password: str = Form(...)):
    """Admin login with username and password"""

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # Get admin user details by employee_id (used as username)
        cursor.execute("""
            SELECT id, employee_id, password, name, role
            FROM users
            WHERE employee_id = %s AND role = 'admin'
        """, (username,))

        user = cursor.fetchone()

        if not user:
            raise HTTPException(status_code=401, detail="Invalid credentials")

        if not verify_password(password, user['password']):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        # Create access token
        token_data = {
            "user_id": user['id'],
            "employee_id": user['employee_id'],
            "role": "admin"
        }
        access_token = create_access_token(token_data)

        return {
            "token": access_token,
            "user": {
                "username": user['employee_id'],
                "name": user['name']
            }
        }

    finally:
        cursor.close()
        conn.close()

# @app.post("/api/attendance/mark")
# async def mark_attendance(
#     live_image: UploadFile = File(...),
#     latitude: float = Form(...),
#     longitude: float = Form(...),
#     current_user: dict = Depends(get_current_user)
# ):
#     """Step 4: Mark attendance with face and location verification"""
    
#     conn = get_db_connection()
#     cursor = conn.cursor(dictionary=True)
    
#     try:
#         user_id = current_user['user_id']
#         shift = current_user['shift']

#         cursor.execute("""
#             SELECT is_active
#             FROM users
#             WHERE id = %s
#         """, (user_id,))

#         status_check = cursor.fetchone()

#         if not status_check or not status_check['is_active']:
#             raise HTTPException(
#                 status_code=403,
#                 detail="User account is inactive. Contact admin."
#             )

#         # Get user's base location and face encodings
#         cursor.execute("""
#             SELECT base_location_lat, base_location_lon, base_location_name
#             FROM users
#             WHERE id = %s
#         """, (user_id,))
        
#         user_data = cursor.fetchone()
        
#         if not user_data or not user_data['base_location_lat']:
#             raise HTTPException(status_code=400, detail="Base location not assigned")
        
#         # Verify location
#         distance = calculate_distance(
#             latitude, longitude,
#             user_data['base_location_lat'], user_data['base_location_lon']
#         )
        
#         if distance > BASE_LOCATION_RADIUS:
#             raise HTTPException(
#                 status_code=400, 
#                 detail=f"Location verification failed. You are {int(distance)}m away from base location."
#             )
        
#         # Get stored face encodings
#         cursor.execute("""
#             SELECT encoding FROM face_encodings WHERE user_id = %s
#         """, (user_id,))
        
#         stored_encodings = [row['encoding'] for row in cursor.fetchall()]
        
#         # Verify face
#         image_bytes = await live_image.read()
#         face_verified = verify_face(image_bytes, stored_encodings)
        
#         if not face_verified:
#             raise HTTPException(status_code=400, detail="Face verification failed")
        
#         # Check if user has active check-in
#         cursor.execute("""
#             SELECT id, check_in_time, shift
#             FROM attendance
#             WHERE user_id = %s AND check_out_time IS NULL
#             ORDER BY check_in_time DESC
#             LIMIT 1
#         """, (user_id,))
        
#         active_attendance = cursor.fetchone()
        
#         current_time = datetime.now()
#         shift_timings = get_shift_timings(shift)
        
#         if active_attendance:
#             # User is checking out
#             attendance_id = active_attendance['id']
#             check_in_time = active_attendance['check_in_time']
            
#             # Calculate working hours
#             work_duration = current_time - check_in_time
#             work_hours = work_duration.total_seconds() / 3600
            
#             # Check shift duration (8 hours)
#             shift_duration_valid = work_hours >= (8 - ALLOWED_TIME_BUFFER/60)
            
#             # Determine system status
#             system_status = "approved" if shift_duration_valid else "pending"
            
#             # Check for warnings
#             warning_count = 0
#             warning_message = None
            
#             if work_hours < 8:
#                 # Check previous violations
#                 cursor.execute("""
#                     SELECT COUNT(*) as count
#                     FROM attendance
#                     WHERE user_id = %s
#                     AND TIMESTAMPDIFF(HOUR, check_in_time, check_out_time) < 8
#                     AND check_out_time IS NOT NULL
#                 """, (user_id,))
                
#                 warning_count = cursor.fetchone()['count']
                
#                 if warning_count >= WARNING_THRESHOLD:
#                     warning_message = "SERIOUS WARNING: Multiple incomplete shifts detected!"
#                     system_status = "flagged"
#                 elif warning_count > 0:
#                     warning_message = f"Warning: Incomplete shift. Count: {warning_count + 1}"
            
#             # Update attendance
#             cursor.execute("""
#                 UPDATE attendance
#                 SET check_out_time = %s,
#                     check_out_lat = %s,
#                     check_out_lon = %s,
#                     work_hours = %s,
#                     system_status = %s,
#                     warning_message = %s
#                 WHERE id = %s
#             """, (current_time, latitude, longitude, work_hours, 
#                     system_status, warning_message, attendance_id))
            
#             conn.commit()
            
#             return {
#                 "message": "Check-out successful",
#                 "attendance_id": attendance_id,
#                 "work_hours": round(work_hours, 2),
#                 "system_status": system_status,
#                 "warning": warning_message
#             }
        
#         else:
#             # User is checking in
#             # Verify check-in timing
#             expected_start = datetime.strptime(shift_timings['start'], "%H:%M:%S").time()
#             current_time_only = current_time.time()
            
#             # Calculate time difference in minutes
#             expected_datetime = datetime.combine(current_time.date(), expected_start)
#             current_datetime = datetime.combine(current_time.date(), current_time_only)
#             time_diff = (current_datetime - expected_datetime).total_seconds() / 60
            
#             late_entry = time_diff > ALLOWED_TIME_BUFFER
#             system_status = "pending" if late_entry else "approved"
            
#             # Insert new attendance record
#             cursor.execute("""
#                 INSERT INTO attendance
#                 (user_id, check_in_time, check_in_lat, check_in_lon, shift,
#                     system_status, admin_status)
#                 VALUES (%s, %s, %s, %s, %s, %s, 'pending')
#             """, (user_id, current_time, latitude, longitude, shift, system_status))
            
#             attendance_id = cursor.lastrowid
#             conn.commit()
            
#             return {
#                 "message": "Check-in successful",
#                 "attendance_id": attendance_id,
#                 "shift": shift,
#                 "system_status": system_status,
#                 "late_entry": late_entry
#             }

#     except HTTPException as e:
#         conn.rollback()
#         raise e
#     except Exception as e:
#         conn.rollback()
#         raise HTTPException(status_code=500, detail=str(e))
#     finally:
#         cursor.close()
#         conn.close()
@app.post("/api/attendance/mark")
async def mark_attendance(
    live_image: UploadFile = File(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """
    Mark attendance with:
    - Face verification
    - Location verification
    - Image saved to disk (path stored in DB)
    """

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        user_id = current_user["user_id"]
        shift = current_user["shift"]

        # -------------------- USER STATUS CHECK --------------------
        cursor.execute("""
            SELECT is_active, base_location_lat, base_location_lon
            FROM users
            WHERE id = %s
        """, (user_id,))
        user = cursor.fetchone()

        if not user or not user["is_active"]:
            raise HTTPException(
                status_code=403,
                detail="User account inactive or not found"
            )

        if not user["base_location_lat"]:
            raise HTTPException(
                status_code=400,
                detail="Base location not assigned"
            )

        # -------------------- LOCATION VERIFICATION --------------------
        distance = calculate_distance(
            latitude, longitude,
            user["base_location_lat"],
            user["base_location_lon"]
        )

        if distance > BASE_LOCATION_RADIUS:
            raise HTTPException(
                status_code=400,
                detail=f"Location verification failed. Distance: {int(distance)}m"
            )

        # -------------------- LOAD FACE ENCODINGS --------------------
        cursor.execute("""
            SELECT encoding FROM face_encodings WHERE user_id = %s
        """, (user_id,))
        stored_encodings = [row["encoding"] for row in cursor.fetchall()]

        if not stored_encodings:
            raise HTTPException(
                status_code=400,
                detail="No face data registered"
            )

        # -------------------- FACE VERIFICATION --------------------
        image_bytes = await live_image.read()

        if not verify_face(image_bytes, stored_encodings):
            raise HTTPException(
                status_code=400,
                detail="Face verification failed"
            )

        # -------------------- CHECK ACTIVE ATTENDANCE --------------------
        cursor.execute("""
            SELECT id, check_in_time
            FROM attendance
            WHERE user_id = %s AND check_out_time IS NULL
            ORDER BY check_in_time DESC
            LIMIT 1
        """, (user_id,))
        active_attendance = cursor.fetchone()

        current_time = datetime.now()
        shift_timings = get_shift_timings(shift)

        # ============================================================
        # ======================= CHECK-OUT ==========================
        # ============================================================
        if active_attendance:
            attendance_id = active_attendance["id"]
            check_in_time = active_attendance["check_in_time"]

            # Calculate work hours
            work_hours = round(
                (current_time - check_in_time).total_seconds() / 3600, 2
            )

            shift_valid = work_hours >= (8 - ALLOWED_TIME_BUFFER / 60)
            system_status = "approved" if shift_valid else "pending"
            warning_message = None

            if work_hours < 8:
                cursor.execute("""
                    SELECT COUNT(*) AS count
                    FROM attendance
                    WHERE user_id = %s
                      AND check_out_time IS NOT NULL
                      AND work_hours < 8
                """, (user_id,))
                count = cursor.fetchone()["count"]

                if count >= WARNING_THRESHOLD:
                    system_status = "flagged"
                    warning_message = "SERIOUS WARNING: Multiple incomplete shifts"
                elif count > 0:
                    warning_message = f"Warning: Incomplete shift ({count + 1})"

            # Save check-out image
            check_out_image_path = save_attendance_image(
                image_bytes=image_bytes,
                user_id=user_id,
                attendance_type="check_out"
            )

            cursor.execute("""
                UPDATE attendance
                SET check_out_time = %s,
                    check_out_lat = %s,
                    check_out_lon = %s,
                    check_out_image_path = %s,
                    work_hours = %s,
                    system_status = %s,
                    warning_message = %s
                WHERE id = %s
            """, (
                current_time,
                latitude,
                longitude,
                check_out_image_path,
                work_hours,
                system_status,
                warning_message,
                attendance_id
            ))

            conn.commit()

            return {
                "message": "Check-out successful",
                "attendance_id": attendance_id,
                "work_hours": work_hours,
                "system_status": system_status,
                "warning": warning_message
            }

        # ============================================================
        # ======================= CHECK-IN ===========================
        # ============================================================
        else:
            expected_start = datetime.strptime(
                shift_timings["start"], "%H:%M:%S"
            ).time()

            expected_dt = datetime.combine(current_time.date(), expected_start)
            diff_minutes = (current_time - expected_dt).total_seconds() / 60

            late_entry = diff_minutes > ALLOWED_TIME_BUFFER
            system_status = "pending" if late_entry else "approved"

            # Save check-in image
            check_in_image_path = save_attendance_image(
                image_bytes=image_bytes,
                user_id=user_id,
                attendance_type="check_in"
            )

            cursor.execute("""
                INSERT INTO attendance
                (user_id, check_in_time, check_in_lat, check_in_lon,
                 check_in_image_path, shift, system_status, admin_status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending')
            """, (
                user_id,
                current_time,
                latitude,
                longitude,
                check_in_image_path,
                shift,
                system_status
            ))

            attendance_id = cursor.lastrowid
            conn.commit()

            return {
                "message": "Check-in successful",
                "attendance_id": attendance_id,
                "shift": shift,
                "system_status": system_status,
                "late_entry": late_entry
            }

    except HTTPException as e:
        conn.rollback()
        raise e

    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        cursor.close()
        conn.close()



@app.get("/api/admin/pending-attendance")
async def get_pending_attendance(current_user: dict = Depends(get_current_user)):
    """Admin: Get attendance records pending manual approval"""
    
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT a.id, a.user_id, u.name, u.employee_id, a.check_in_time, 
                   a.check_out_time, a.shift, a.work_hours, a.system_status, 
                   a.warning_message
            FROM attendance a
            JOIN users u ON a.user_id = u.id
            WHERE a.system_status = 'pending'
            ORDER BY a.check_in_time DESC
        """)
        
        records = cursor.fetchall()
        return {"pending_attendance": records}
    
    finally:
        cursor.close()
        conn.close()

@app.post("/api/admin/approve-attendance")
async def approve_attendance(
    approval: ManualAttendanceApproval,
    current_user: dict = Depends(get_current_user)
):
    """Admin: Manually approve or reject attendance"""
    
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            UPDATE attendance
            SET admin_status = %s,
                system_status = %s,
                admin_remarks = %s,
                reviewed_by = %s,
                reviewed_at = NOW()
            WHERE id = %s
        """, (approval.admin_status, approval.admin_status, approval.remarks, 
              current_user['user_id'], approval.attendance_id))
        
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Attendance record not found")
        
        conn.commit()
        return {"message": f"Attendance {approval.admin_status}"}
    
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@app.get("/api/admin/attendance-report")
async def get_attendance_report(
    employee_id: Optional[str] = None,
    shift: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """Admin: Get attendance report with filters and export to CSV"""
    
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        query = """
            SELECT a.id, u.employee_id, u.name, a.check_in_time, a.check_out_time,
                   a.shift, a.work_hours, a.system_status, a.admin_status,
                   a.warning_message, a.admin_remarks
            FROM attendance a
            JOIN users u ON a.user_id = u.id
            WHERE 1=1
        """
        params = []
        
        if employee_id:
            query += " AND u.employee_id = %s"
            params.append(employee_id)
        
        if shift:
            query += " AND a.shift = %s"
            params.append(shift)
        
        if start_date:
            query += " AND DATE(a.check_in_time) >= %s"
            params.append(start_date)
        
        if end_date:
            query += " AND DATE(a.check_in_time) <= %s"
            params.append(end_date)
        
        query += " ORDER BY a.check_in_time DESC"
        
        cursor.execute(query, params)
        records = cursor.fetchall()
        
        return {
            "total_records": len(records),
            "attendance_data": records
        }
    
    finally:
        cursor.close()
        conn.close()

@app.get("/api/user/my-attendance")
async def get_my_attendance(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """User: Get own attendance records"""
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        query = """
            SELECT id, check_in_time, check_out_time, shift, work_hours,
                   system_status, admin_status, warning_message
            FROM attendance
            WHERE user_id = %s
        """
        params = [current_user['user_id']]
        
        if start_date:
            query += " AND DATE(check_in_time) >= %s"
            params.append(start_date)
        
        if end_date:
            query += " AND DATE(check_in_time) <= %s"
            params.append(end_date)
        
        query += " ORDER BY check_in_time DESC"
        
        cursor.execute(query, params)
        records = cursor.fetchall()
        
        return {"attendance_records": records}
    
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
