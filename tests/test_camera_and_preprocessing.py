import pytest
import cv2
import numpy as np
from fastapi.testclient import TestClient

from backend.config import MERCUSYS_USER, MERCUSYS_PASS, MERCUSYS_IP, MIN_LAPLACIAN_SHARPNESS
from backend.camera import camera_system, CameraManager
from backend.face_engine import face_engine
from backend.app import app

client = TestClient(app)

def test_mercusys_camera_defaults_and_url_building():
    cm = CameraManager()
    assert cm.mercusys_user == "admin"
    assert cm.mercusys_pass == "admin123"
    assert cm.mercusys_ip == "192.100.59"
    
    url = cm.build_mercusys_rtsp_url()
    assert "rtsp://admin:admin123@192.100.59:554/h264_stream" in url

def test_camera_sources_api_endpoints():
    # 1. Get Camera Sources
    res = client.get("/api/camera/sources")
    assert res.status_code == 200
    data = res.json()
    assert "active_source" in data
    assert "available_sources" in data
    assert any(src["id"] == "MERCUSYS" for src in data["available_sources"])

    # 2. Select Mercusys Camera Source via API
    res_select = client.post("/api/camera/select", json={
        "source": "MERCUSYS",
        "ip": "192.100.59",
        "user": "admin",
        "password": "admin123"
    })
    assert res_select.status_code == 200
    select_data = res_select.json()
    assert select_data["status"] == "SUCCESS"
    assert select_data["camera"]["active_source"] == "MERCUSYS"

    # Reset back to WEBCAM
    client.post("/api/camera/select", json={"source": "WEBCAM"})

def test_laplacian_sharpness_and_preprocessing():
    # Create sharp test synthetic face image (high contrast checkerboard pattern)
    sharp_img = np.zeros((100, 100, 3), dtype=np.uint8)
    sharp_img[:50, :50] = 255
    sharp_img[50:, 50:] = 255

    # Compute sharpness
    gray_sharp = cv2.cvtColor(sharp_img, cv2.COLOR_BGR2GRAY)
    sharp_score = face_engine.compute_laplacian_sharpness(gray_sharp)
    assert sharp_score > MIN_LAPLACIAN_SHARPNESS

    # Create blurry test image (heavily blurred)
    blurry_img = cv2.GaussianBlur(sharp_img, (31, 31), 0)
    gray_blurry = cv2.cvtColor(blurry_img, cv2.COLOR_BGR2GRAY)
    blurry_score = face_engine.compute_laplacian_sharpness(gray_blurry)
    assert blurry_score < sharp_score

    # Preprocess face chip check
    processed_bgr, score, is_sharp = face_engine.preprocess_face_chip(sharp_img)
    assert processed_bgr is not None
    assert processed_bgr.shape == (100, 100, 3)
    assert is_sharp is True
