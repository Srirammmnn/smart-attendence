# 🧠 Deep Learning Face Recognition System Guide

This document explains the architecture and usage of the new **Production-Grade Deep Learning System** implemented for the Smart Attendance project.

---

## 🏗️ Architecture Overview

The system uses a multi-stage pipeline to ensure high accuracy and security.

### 1. Face Detection: **RetinaFace (via InsightFace)**
   - **Why?** State-of-the-art accuracy, detects small/side faces better than Haar Cascades or HOG.
   - **Implementation**: Uses `insightface` with `buffalo_sc` (optimized for CPU).

### 2. Feature Extraction: **ArcFace (via InsightFace)**
   - **Why?** Generates 512-dimensional vector embeddings that are robust to lighting and age changes.
   - **Matching**: Uses **Cosine Similarity** (Dot Product) for sub-millisecond matching against thousands of students.

### 3. Anti-Spoofing Layer
   - **Behavioral Liveness**: Tracks eye blinks and head movements (MediaPipe).
   - **Texture Analysis (CNN)**: Uses `MiniFASNet` architecture to detect digital screen patterns (moiré) and paper texture.
   - **Decision Logic**: `Score = 0.5*Match + 0.3*Liveness + 0.2*Texture`

---

## 🚀 Installation & Setup

### 1. Requirements
Install the required deep learning libraries:
```bash
pip install insightface onnxruntime numpy opencv-python torch torchvision mediapipe scikit-learn
```
*Note: If you have an NVIDIA GPU, install `onnxruntime-gpu` instead for 10x speed.*

### 2. Model Weights
The system uses **InsightFace** (downloads automatically) and **MiniFASNet**.

For InsightFace, the first run will download models to `~/.insightface/models/buffalo_sc`.
Ensure you have internet access on the first run.

For Anti-Spoofing (MiniFASNet), the system currently uses a robust fallback (Laplacian Variance) if weights are not found. To enable the deep learning anti-spoofing:
1. Download `2.7_80x80_MiniFASNetV2.pth` from the official repository.
2. Place it in `attendance/services/weights/`.
3. Uncomment the loading code in `attendance/services/anti_spoofing.py`.

---

## 💻 Implementation Details

### Core Files
| File | Purpose |
|------|---------|
| `attendance/services/deep_face_system.py` | Main pipeline orchestrator. Lazy loads models. |
| `attendance/services/anti_spoofing.py` | MiniFASNet model definition (PyTorch). |
| `attendance/services/camera.py` | Integrated video processor. Runs per-frame logic. |
| `students/views.py` | Updated registration to generate ArcFace embeddings. |

### Registration Process
1. Captures image from webcam.
2. Passes to `DeepFaceSystem.get_embedding(img)`.
3. Stores 512-D float array as binary blob in SQLite (`Student.face_embedding`).
4. Saves backup image for audit.

### Real-Time Recognition Loop (`process_frame`)
1. **Input**: Webcam Frame
2. **Detect**: RetinaFace finds all faces.
3. **Loop per face**:
   - Extract Embedding (ArcFace).
   - Calculate Cosine Similarity with all DB students in RAM.
   - Run Liveness Check (Blink/Head Pose).
   - Run Anti-Spoofing (Texture Analysis).
   - Compute `Final Score`.
4. **Decision**: If `Final Score > 0.6` AND `Match > 0.4` AND `Live > 0.5` -> **PRESENT**.

---

## ⚡ Performance Optimization for Classrooms

### 1. Frame Skipping (Applied)
The detection pipeline is heavy. We process every **3rd** frame.
- **Why?** Face recognition doesn't need 30 FPS. 10 FPS is sufficient for attendance.
- **Code**: `if self.frame_count % 3 == 0:` in `camera.py`.

### 2. Lazy Loading (Applied)
Models are large (~300MB). We load them only when the camera starts, not when Django starts.
- **Benefit**: Fast server startup.

### 3. CPU vs GPU
- **CPU (Current)**: Expect ~100-200ms latency per frame. Good for < 5 students in frame.
- **GPU**: Install `onnxruntime-gpu` and `cuda`. Latency drops to ~20ms. Essential for 30+ students.

### 4. Database Optimization
- Current: Linear scan (Cosine Similarity) in RAM.
- Scale: Works fine up to ~10,000 students.
- **For >10k students**: Use **FAISS** (Facebook AI Similarity Search) or **Milvus** vector database.

### 5. Resolution
- Detection runs on 640x640 input (InsightFace default).
- Higher resolution = smaller faces detected = slower speed.
- **Tip**: Keep camera resolution at 720p (1280x720) for balance.

---

## 🛠 Troubleshooting

**Q: "InsightFace not installed" error?**
A: Run `pip install insightface onnxruntime`. You need a C++ compiler (Visual Studio Build Tools) on Windows for some dependencies.

**Q: System is slow?**
A: Increase `self.frame_skip` in `camera.py` to 5 or 10.

**Q: Faces not recognizing?**
A: Ensure students are registered using the NEW registration page. Old LBPH models are NOT compatible with ArcFace embeddings. Re-register students.

**Q: False Spoof alerts?**
A: Ensure good lighting. Shadows can trigger texture analysis failure. Adjust weighting in `deep_face_system.py`:
```python
final_score = (0.6 * match_score) + ... # Increase match weight
```
