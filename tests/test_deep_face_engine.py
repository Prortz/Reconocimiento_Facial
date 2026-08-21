import pytest
import numpy as np
import cv2
import base64
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, User, AccessLog
from backend.face_engine import face_engine
from backend.config import FACE_SIMILARITY_THRESHOLD

def setup_test_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()

def create_dummy_face_image():
    """Generates a synthetic face-like BGR image with eyes and mouth for testing."""
    img = np.full((300, 300, 3), 200, dtype=np.uint8)
    # Draw face oval
    cv2.ellipse(img, (150, 150), (80, 100), 0, 0, 360, (180, 180, 220), -1)
    # Right eye
    cv2.circle(img, (120, 120), 12, (50, 50, 50), -1)
    # Left eye
    cv2.circle(img, (180, 120), 12, (50, 50, 50), -1)
    # Nose
    cv2.line(img, (150, 135), (150, 165), (80, 80, 80), 3)
    # Mouth
    cv2.ellipse(img, (150, 195), (30, 15), 0, 0, 180, (50, 50, 150), 3)
    return img

def image_to_base64(img):
    _, buffer = cv2.imencode('.jpg', img)
    return "data:image/jpeg;base64," + base64.b64encode(buffer).decode('utf-8')

def test_face_alignment():
    img = create_dummy_face_image()
    # Tilted eyes
    right_eye = (120.0, 110.0)
    left_eye = (180.0, 130.0)
    aligned = face_engine.align_face(img, right_eye, left_eye)
    assert aligned is not None
    assert aligned.shape == img.shape

def test_liveness_check():
    img = create_dummy_face_image()
    is_live, score, reason = face_engine.check_liveness(img)
    assert isinstance(is_live, bool)
    assert 0.0 <= score <= 1.0
    assert len(reason) > 0

def test_embedding_extraction_and_similarity():
    img = create_dummy_face_image()
    emb1 = face_engine.extract_face_embedding(img)
    emb2 = face_engine.extract_face_embedding(img)
    assert len(emb1) > 0
    assert len(emb2) > 0
    sim = face_engine.calculate_similarity(emb1, emb2)
    assert round(sim, 2) >= 0.95

def test_detect_and_recognize_workflow():
    db = setup_test_db()
    img = create_dummy_face_image()
    img_b64 = image_to_base64(img)

    # Register test user
    emb = face_engine.extract_face_embedding(img)
    user = User(name="Ana Maria", role="Admin")
    user.set_encoding(emb)
    db.add(user)
    db.commit()

    # Run detection payload
    result = face_engine.detect_and_recognize(img_b64, db)
    assert "faces" in result
    assert "door_unlocked" in result
    assert "lock_status" in result
