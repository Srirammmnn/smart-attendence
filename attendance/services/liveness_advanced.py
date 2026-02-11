"""
Real-time Liveness/Anti-Spoofing Module
Production-ready implementation with multiple detection strategies
"""

import cv2
import numpy as np
import sys
import time
import json
from collections import deque
from typing import Dict, Tuple, Optional, List
from dataclasses import dataclass, asdict
from enum import Enum


class LivenessCheckType(Enum):
    """Types of liveness checks performed"""
    BLINK = "blink"
    HEAD_POSE = "head_pose"
    TEXTURE = "texture"
    TEMPORAL = "temporal"


@dataclass
class LivenessResult:
    """Structured liveness detection result"""
    is_live: bool
    confidence: float
    reason: str
    details: Dict = None
    
    def to_json(self) -> str:
        """Convert to JSON string"""
        return json.dumps(asdict(self), indent=2)
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return asdict(self)


class TemporalWindow:
    """Sliding window for temporal validation"""
    
    def __init__(self, window_size: float = 3.0, min_samples: int = 5):
        """
        Args:
            window_size: Window size in seconds
            min_samples: Minimum samples required for validation
        """
        self.window_size = window_size
        self.min_samples = min_samples
        self.data = deque(maxlen=100)  # Store (timestamp, value) tuples
    
    def add(self, value: float):
        """Add a new value with current timestamp"""
        self.data.append((time.time(), value))
    
    def get_window_data(self) -> List[float]:
        """Get data within the time window"""
        current_time = time.time()
        window_data = [
            value for timestamp, value in self.data
            if current_time - timestamp <= self.window_size
        ]
        return window_data
    
    def is_valid(self) -> bool:
        """Check if we have enough samples in the window"""
        return len(self.get_window_data()) >= self.min_samples
    
    def get_statistics(self) -> Dict:
        """Get statistical measures of window data"""
        data = self.get_window_data()
        if not data:
            return {"mean": 0, "std": 0, "min": 0, "max": 0, "count": 0}
        
        return {
            "mean": np.mean(data),
            "std": np.std(data),
            "min": np.min(data),
            "max": np.max(data),
            "count": len(data)
        }


class BlinkDetector:
    """Eye Aspect Ratio (EAR) based blink detection"""
    
    # MediaPipe 468-point face mesh indices for eyes
    LEFT_EYE_INDICES = [33, 160, 158, 133, 153, 144]
    RIGHT_EYE_INDICES = [362, 385, 387, 263, 373, 380]
    
    # dlib 68-point landmark indices (alternative)
    DLIB_LEFT_EYE = [36, 37, 38, 39, 40, 41]
    DLIB_RIGHT_EYE = [42, 43, 44, 45, 46, 47]
    
    def __init__(self, ear_threshold: float = 0.21, consecutive_frames: int = 2):
        """
        Args:
            ear_threshold: EAR below this value indicates closed eye
            consecutive_frames: Frames needed to confirm a blink
        """
        self.ear_threshold = ear_threshold
        self.consecutive_frames = consecutive_frames
        self.blink_counter = 0
        self.total_blinks = 0
        self.ear_history = TemporalWindow(window_size=3.0)
        self.last_ear = 0.0
    
    def calculate_ear(self, landmarks: np.ndarray, indices: List[int]) -> float:
        """
        Calculate Eye Aspect Ratio
        EAR = (||p2-p6|| + ||p3-p5||) / (2 * ||p1-p4||)
        """
        try:
            # Vertical distances
            A = np.linalg.norm(landmarks[indices[1]] - landmarks[indices[5]])
            B = np.linalg.norm(landmarks[indices[2]] - landmarks[indices[4]])
            
            # Horizontal distance
            C = np.linalg.norm(landmarks[indices[0]] - landmarks[indices[3]])
            
            if C == 0:
                return 0.0
            
            ear = (A + B) / (2.0 * C)
            return ear
        except Exception as e:
            print(f"EAR calculation error: {e}", file=sys.stderr)
            return 0.0
    
    def detect_blink(self, landmarks: np.ndarray, use_mediapipe: bool = True) -> Tuple[bool, float, Dict]:
        """
        Detect blink from facial landmarks
        
        Returns:
            (blink_detected, ear_value, stats)
        """
        try:
            # Select appropriate indices
            left_indices = self.LEFT_EYE_INDICES if use_mediapipe else self.DLIB_LEFT_EYE
            right_indices = self.RIGHT_EYE_INDICES if use_mediapipe else self.DLIB_RIGHT_EYE
            
            # Calculate EAR for both eyes
            left_ear = self.calculate_ear(landmarks, left_indices)
            right_ear = self.calculate_ear(landmarks, right_indices)
            avg_ear = (left_ear + right_ear) / 2.0
            
            # Store in history
            self.ear_history.add(avg_ear)
            self.last_ear = avg_ear
            
            # Detect blink
            blink_detected = False
            if avg_ear < self.ear_threshold:
                self.blink_counter += 1
            else:
                if self.blink_counter >= self.consecutive_frames:
                    self.total_blinks += 1
                    blink_detected = True
                self.blink_counter = 0
            
            stats = {
                "ear": round(avg_ear, 3),
                "left_ear": round(left_ear, 3),
                "right_ear": round(right_ear, 3),
                "total_blinks": self.total_blinks,
                "blink_detected": blink_detected
            }
            
            return blink_detected, avg_ear, stats
            
        except Exception as e:
            print(f"Blink detection error: {e}", file=sys.stderr)
            return False, 0.0, {"error": str(e)}
    
    def validate_blink_pattern(self) -> Tuple[bool, float, str]:
        """
        Validate blink pattern over temporal window
        
        Returns:
            (is_valid, confidence, reason)
        """
        if not self.ear_history.is_valid():
            return False, 0.0, "Insufficient temporal data"
        
        stats = self.ear_history.get_statistics()
        
        # Check for natural variation (real humans blink)
        if stats["std"] < 0.02:
            return False, 0.3, "No eye movement variation (possible photo)"
        
        # Check for reasonable EAR range
        if stats["mean"] < 0.1 or stats["mean"] > 0.4:
            return False, 0.4, "Abnormal eye aspect ratio"
        
        # Check blink count (humans blink 15-20 times per minute)
        # In 3 seconds, expect 0-2 blinks
        if self.total_blinks > 10:
            return False, 0.2, "Excessive blinking (possible attack)"
        
        # Calculate confidence based on naturalness
        confidence = min(1.0, stats["std"] * 10 + 0.5)
        
        return True, confidence, "Natural blink pattern detected"


class HeadPoseEstimator:
    """Euler angle based head pose estimation"""
    
    def __init__(self):
        """Initialize head pose estimator"""
        # 3D model points (generic face model)
        self.model_points = np.array([
            (0.0, 0.0, 0.0),             # Nose tip
            (0.0, -330.0, -65.0),        # Chin
            (-225.0, 170.0, -135.0),     # Left eye left corner
            (225.0, 170.0, -135.0),      # Right eye right corner
            (-150.0, -150.0, -125.0),    # Left mouth corner
            (150.0, -150.0, -125.0)      # Right mouth corner
        ], dtype=np.float64)
        
        self.yaw_history = TemporalWindow(window_size=3.0)
        self.pitch_history = TemporalWindow(window_size=3.0)
        self.roll_history = TemporalWindow(window_size=3.0)
        
        # Challenge parameters
        self.challenge_active = False
        self.challenge_type = None  # 'left', 'right', 'up', 'down'
        self.challenge_start_time = 0
        self.challenge_timeout = 5.0  # seconds
    
    def get_2d_landmarks(self, landmarks: np.ndarray, use_mediapipe: bool = True) -> np.ndarray:
        """
        Extract 2D landmarks for pose estimation
        
        MediaPipe indices: nose_tip=1, chin=152, left_eye=33, right_eye=263, mouth_left=61, mouth_right=291
        dlib indices: nose_tip=30, chin=8, left_eye=36, right_eye=45, mouth_left=48, mouth_right=54
        """
        if use_mediapipe:
            indices = [1, 152, 33, 263, 61, 291]
        else:
            indices = [30, 8, 36, 45, 48, 54]
        
        return landmarks[indices]
    
    def estimate_pose(self, landmarks: np.ndarray, frame_shape: Tuple[int, int], 
                     use_mediapipe: bool = True) -> Tuple[Optional[np.ndarray], Dict]:
        """
        Estimate head pose (yaw, pitch, roll) from landmarks
        
        Returns:
            (rotation_vector, stats_dict)
        """
        try:
            # Get 2D landmarks
            image_points = self.get_2d_landmarks(landmarks, use_mediapipe)
            
            # Camera internals
            focal_length = frame_shape[1]
            center = (frame_shape[1] / 2, frame_shape[0] / 2)
            camera_matrix = np.array([
                [focal_length, 0, center[0]],
                [0, focal_length, center[1]],
                [0, 0, 1]
            ], dtype=np.float64)
            
            # Assuming no lens distortion
            dist_coeffs = np.zeros((4, 1))
            
            # Solve PnP
            success, rotation_vector, translation_vector = cv2.solvePnP(
                self.model_points,
                image_points,
                camera_matrix,
                dist_coeffs,
                flags=cv2.SOLVEPNP_ITERATIVE
            )
            
            if not success:
                return None, {"error": "PnP solve failed"}
            
            # Convert rotation vector to Euler angles
            rotation_matrix, _ = cv2.Rodrigues(rotation_vector)
            
            # Extract Euler angles
            yaw, pitch, roll = self._rotation_matrix_to_euler(rotation_matrix)
            
            # Store in history
            self.yaw_history.add(yaw)
            self.pitch_history.add(pitch)
            self.roll_history.add(roll)
            
            stats = {
                "yaw": round(yaw, 2),
                "pitch": round(pitch, 2),
                "roll": round(roll, 2),
                "rotation_vector": rotation_vector.tolist(),
                "translation_vector": translation_vector.tolist()
            }
            
            return rotation_vector, stats
            
        except Exception as e:
            print(f"Pose estimation error: {e}", file=sys.stderr)
            return None, {"error": str(e)}
    
    def _rotation_matrix_to_euler(self, R: np.ndarray) -> Tuple[float, float, float]:
        """Convert rotation matrix to Euler angles (in degrees)"""
        sy = np.sqrt(R[0, 0] ** 2 + R[1, 0] ** 2)
        
        singular = sy < 1e-6
        
        if not singular:
            pitch = np.arctan2(R[2, 1], R[2, 2])
            yaw = np.arctan2(-R[2, 0], sy)
            roll = np.arctan2(R[1, 0], R[0, 0])
        else:
            pitch = np.arctan2(-R[1, 2], R[1, 1])
            yaw = np.arctan2(-R[2, 0], sy)
            roll = 0
        
        # Convert to degrees
        return (
            np.degrees(yaw),
            np.degrees(pitch),
            np.degrees(roll)
        )
    
    def initiate_challenge(self) -> str:
        """
        Initiate a random head pose challenge
        
        Returns:
            Challenge instruction string
        """
        challenges = ['left', 'right', 'up', 'down']
        self.challenge_type = np.random.choice(challenges)
        self.challenge_active = True
        self.challenge_start_time = time.time()
        
        instructions = {
            'left': "Turn your head LEFT",
            'right': "Turn your head RIGHT",
            'up': "Look UP",
            'down': "Look DOWN"
        }
        
        return instructions[self.challenge_type]
    
    def check_challenge(self, yaw: float, pitch: float) -> Tuple[bool, str]:
        """
        Check if user completed the challenge
        
        Returns:
            (success, message)
        """
        if not self.challenge_active:
            return False, "No active challenge"
        
        # Check timeout
        if time.time() - self.challenge_start_time > self.challenge_timeout:
            self.challenge_active = False
            return False, "Challenge timeout"
        
        # Define thresholds
        YAW_THRESHOLD = 15  # degrees
        PITCH_THRESHOLD = 10  # degrees
        
        success = False
        if self.challenge_type == 'left' and yaw < -YAW_THRESHOLD:
            success = True
        elif self.challenge_type == 'right' and yaw > YAW_THRESHOLD:
            success = True
        elif self.challenge_type == 'up' and pitch < -PITCH_THRESHOLD:
            success = True
        elif self.challenge_type == 'down' and pitch > PITCH_THRESHOLD:
            success = True
        
        if success:
            self.challenge_active = False
            return True, "Challenge completed"
        
        return False, f"Continue: {self.challenge_type}"
    
    def validate_pose_naturalness(self) -> Tuple[bool, float, str]:
        """
        Validate head pose naturalness over temporal window
        
        Returns:
            (is_valid, confidence, reason)
        """
        if not self.yaw_history.is_valid():
            return False, 0.0, "Insufficient pose data"
        
        yaw_stats = self.yaw_history.get_statistics()
        pitch_stats = self.pitch_history.get_statistics()
        
        # Check for natural head movement
        if yaw_stats["std"] < 1.0 and pitch_stats["std"] < 1.0:
            return False, 0.3, "No natural head movement (possible photo)"
        
        # Check for extreme poses (possible attack)
        if abs(yaw_stats["mean"]) > 45 or abs(pitch_stats["mean"]) > 30:
            return False, 0.4, "Extreme head pose detected"
        
        # Calculate confidence
        movement_score = min(1.0, (yaw_stats["std"] + pitch_stats["std"]) / 10)
        confidence = 0.5 + movement_score * 0.5
        
        return True, confidence, "Natural head movement detected"


class TextureAnalyzer:
    """Texture analysis for detecting printed photos and screen displays"""
    
    def __init__(self):
        """Initialize texture analyzer"""
        self.lbp_history = TemporalWindow(window_size=3.0)
        self.laplacian_history = TemporalWindow(window_size=3.0)
    
    def calculate_lbp_variance(self, gray_face: np.ndarray) -> float:
        """
        Calculate Local Binary Pattern variance
        Low variance indicates uniform texture (screen/photo)
        """
        try:
            # Resize for consistency
            face = cv2.resize(gray_face, (64, 64))
            
            # Calculate LBP
            lbp = np.zeros_like(face)
            for i in range(1, face.shape[0] - 1):
                for j in range(1, face.shape[1] - 1):
                    center = face[i, j]
                    code = 0
                    code |= (face[i-1, j-1] >= center) << 7
                    code |= (face[i-1, j] >= center) << 6
                    code |= (face[i-1, j+1] >= center) << 5
                    code |= (face[i, j+1] >= center) << 4
                    code |= (face[i+1, j+1] >= center) << 3
                    code |= (face[i+1, j] >= center) << 2
                    code |= (face[i+1, j-1] >= center) << 1
                    code |= (face[i, j-1] >= center) << 0
                    lbp[i, j] = code
            
            # Calculate variance
            variance = np.var(lbp)
            return variance
            
        except Exception as e:
            print(f"LBP calculation error: {e}", file=sys.stderr)
            return 0.0
    
    def calculate_laplacian_variance(self, gray_face: np.ndarray) -> float:
        """
        Calculate Laplacian variance (blur detection)
        Low variance indicates blurry image (photo of photo, screen)
        """
        try:
            # Resize for consistency
            face = cv2.resize(gray_face, (64, 64))
            
            # Calculate Laplacian
            laplacian = cv2.Laplacian(face, cv2.CV_64F)
            variance = laplacian.var()
            
            return variance
            
        except Exception as e:
            print(f"Laplacian calculation error: {e}", file=sys.stderr)
            return 0.0
    
    def detect_moire_patterns(self, gray_face: np.ndarray) -> Tuple[bool, float]:
        """
        Detect Moiré patterns (screen interference)
        
        Returns:
            (moire_detected, confidence)
        """
        try:
            # Resize for consistency
            face = cv2.resize(gray_face, (128, 128))
            
            # Apply FFT
            f_transform = np.fft.fft2(face)
            f_shift = np.fft.fftshift(f_transform)
            magnitude_spectrum = 20 * np.log(np.abs(f_shift) + 1)
            
            # Detect periodic patterns in frequency domain
            # Moiré patterns show up as distinct peaks
            mean_magnitude = np.mean(magnitude_spectrum)
            max_magnitude = np.max(magnitude_spectrum)
            
            # High ratio indicates strong periodic patterns
            ratio = max_magnitude / (mean_magnitude + 1e-6)
            
            # Threshold for Moiré detection
            moire_detected = ratio > 15.0
            confidence = min(1.0, ratio / 20.0)
            
            return moire_detected, confidence
            
        except Exception as e:
            print(f"Moiré detection error: {e}", file=sys.stderr)
            return False, 0.0
    
    def analyze_texture(self, gray_face: np.ndarray) -> Tuple[bool, float, Dict]:
        """
        Comprehensive texture analysis
        
        Returns:
            (is_real, confidence, details)
        """
        try:
            # Calculate metrics
            lbp_var = self.calculate_lbp_variance(gray_face)
            lap_var = self.calculate_laplacian_variance(gray_face)
            moire_detected, moire_conf = self.detect_moire_patterns(gray_face)
            
            # Store in history
            self.lbp_history.add(lbp_var)
            self.laplacian_history.add(lap_var)
            
            # Thresholds (empirically determined)
            LBP_THRESHOLD = 100.0  # Real faces have higher LBP variance
            LAP_THRESHOLD = 50.0   # Real faces have higher sharpness
            
            details = {
                "lbp_variance": round(lbp_var, 2),
                "laplacian_variance": round(lap_var, 2),
                "moire_detected": moire_detected,
                "moire_confidence": round(moire_conf, 3)
            }
            
            # Decision logic
            if moire_detected and moire_conf > 0.7:
                return False, 0.2, {**details, "reason": "Moiré pattern detected (screen)"}
            
            if lbp_var < LBP_THRESHOLD:
                return False, 0.3, {**details, "reason": "Low texture variance (photo)"}
            
            if lap_var < LAP_THRESHOLD:
                return False, 0.4, {**details, "reason": "Low sharpness (printed photo)"}
            
            # Calculate confidence based on texture quality
            lbp_score = min(1.0, lbp_var / 500.0)
            lap_score = min(1.0, lap_var / 200.0)
            confidence = (lbp_score + lap_score) / 2.0
            
            return True, confidence, {**details, "reason": "Real texture detected"}
            
        except Exception as e:
            print(f"Texture analysis error: {e}", file=sys.stderr)
            return True, 0.5, {"error": str(e)}


class AdvancedLivenessDetector:
    """
    Production-ready liveness detection system
    Combines multiple detection strategies for robust anti-spoofing
    """
    
    def __init__(self):
        """Initialize all detection modules"""
        try:
            import mediapipe as mp
            self.mp_face_mesh = mp.solutions.face_mesh
            self.face_mesh = self.mp_face_mesh.FaceMesh(
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
            self.enabled = True
        except Exception as e:
            print(f"MediaPipe initialization failed: {e}", file=sys.stderr)
            self.enabled = False
        
        # Initialize detection modules
        self.blink_detector = BlinkDetector()
        self.pose_estimator = HeadPoseEstimator()
        self.texture_analyzer = TextureAnalyzer()
        
        # Temporal validation
        self.detection_start_time = time.time()
        self.frame_count = 0
        
        # Overall confidence tracking
        self.confidence_history = TemporalWindow(window_size=3.0)
    
    def detect_liveness(self, frame: np.ndarray, require_challenge: bool = False) -> LivenessResult:
        """
        Comprehensive liveness detection
        
        Args:
            frame: Input BGR frame
            require_challenge: Whether to require head pose challenge
        
        Returns:
            LivenessResult object with detection results
        """
        if not self.enabled:
            return LivenessResult(
                is_live=True,
                confidence=0.5,
                reason="Liveness detection disabled (MediaPipe not available)",
                details={"enabled": False}
            )
        
        try:
            self.frame_count += 1
            elapsed_time = time.time() - self.detection_start_time
            
            # Convert to RGB for MediaPipe
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.face_mesh.process(rgb_frame)
            
            if not results.multi_face_landmarks:
                return LivenessResult(
                    is_live=False,
                    confidence=0.0,
                    reason="No face detected",
                    details={"face_detected": False}
                )
            
            # Extract landmarks
            landmark_list = results.multi_face_landmarks[0].landmark
            h, w = frame.shape[:2]
            landmarks = np.array([
                [int(p.x * w), int(p.y * h)] 
                for p in landmark_list
            ])
            
            # Extract face region for texture analysis
            x_coords = landmarks[:, 0]
            y_coords = landmarks[:, 1]
            x_min, x_max = max(0, np.min(x_coords)), min(w, np.max(x_coords))
            y_min, y_max = max(0, np.min(y_coords)), min(h, np.max(y_coords))
            
            face_region = frame[y_min:y_max, x_min:x_max]
            if face_region.size == 0:
                return LivenessResult(
                    is_live=False,
                    confidence=0.0,
                    reason="Invalid face region",
                    details={"face_region_valid": False}
                )
            
            gray_face = cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY)
            
            # 1. Blink Detection
            blink_detected, ear, blink_stats = self.blink_detector.detect_blink(landmarks, use_mediapipe=True)
            
            # 2. Head Pose Estimation
            rotation_vec, pose_stats = self.pose_estimator.estimate_pose(landmarks, (h, w), use_mediapipe=True)
            
            # 3. Texture Analysis
            texture_real, texture_conf, texture_details = self.texture_analyzer.analyze_texture(gray_face)
            
            # 4. Temporal Validation (after 3 seconds)
            temporal_valid = elapsed_time >= 3.0
            
            # Compile all checks
            checks = {
                "blink": blink_stats,
                "pose": pose_stats,
                "texture": texture_details,
                "temporal": {
                    "elapsed_time": round(elapsed_time, 2),
                    "frame_count": self.frame_count,
                    "valid": temporal_valid
                }
            }
            
            # Decision logic
            reasons = []
            confidence_scores = []
            
            # Check texture first (strongest indicator)
            if not texture_real:
                return LivenessResult(
                    is_live=False,
                    confidence=texture_conf,
                    reason=texture_details.get("reason", "Texture analysis failed"),
                    details=checks
                )
            confidence_scores.append(texture_conf)
            
            # Validate blink pattern if enough time has passed
            if temporal_valid:
                blink_valid, blink_conf, blink_reason = self.blink_detector.validate_blink_pattern()
                if not blink_valid:
                    reasons.append(blink_reason)
                    confidence_scores.append(blink_conf)
                else:
                    confidence_scores.append(blink_conf)
                
                # Validate pose naturalness
                pose_valid, pose_conf, pose_reason = self.pose_estimator.validate_pose_naturalness()
                if not pose_valid:
                    reasons.append(pose_reason)
                    confidence_scores.append(pose_conf)
                else:
                    confidence_scores.append(pose_conf)
            
            # Handle challenge if required
            if require_challenge and temporal_valid:
                if not self.pose_estimator.challenge_active:
                    instruction = self.pose_estimator.initiate_challenge()
                    return LivenessResult(
                        is_live=False,
                        confidence=0.5,
                        reason=f"Challenge required: {instruction}",
                        details={**checks, "challenge": instruction}
                    )
                else:
                    yaw = pose_stats.get("yaw", 0)
                    pitch = pose_stats.get("pitch", 0)
                    challenge_success, challenge_msg = self.pose_estimator.check_challenge(yaw, pitch)
                    
                    if not challenge_success:
                        return LivenessResult(
                            is_live=False,
                            confidence=0.5,
                            reason=challenge_msg,
                            details={**checks, "challenge_status": challenge_msg}
                        )
            
            # Calculate overall confidence
            if confidence_scores:
                overall_confidence = np.mean(confidence_scores)
            else:
                overall_confidence = 0.7  # Default if not enough data
            
            # Store confidence
            self.confidence_history.add(overall_confidence)
            
            # Final decision
            if reasons:
                # Some checks failed
                is_live = overall_confidence > 0.5
                reason = "; ".join(reasons) if reasons else "Multiple checks failed"
            else:
                # All checks passed
                is_live = True
                reason = "All liveness checks passed"
            
            return LivenessResult(
                is_live=is_live,
                confidence=round(overall_confidence, 3),
                reason=reason,
                details=checks
            )
            
        except Exception as e:
            print(f"Liveness detection error: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc()
            return LivenessResult(
                is_live=False,
                confidence=0.0,
                reason=f"Detection error: {str(e)}",
                details={"error": str(e)}
            )
    
    def reset(self):
        """Reset all temporal data"""
        self.detection_start_time = time.time()
        self.frame_count = 0
        self.blink_detector = BlinkDetector()
        self.pose_estimator = HeadPoseEstimator()
        self.texture_analyzer = TextureAnalyzer()
        self.confidence_history = TemporalWindow(window_size=3.0)
    
    def get_status(self) -> Dict:
        """Get current detector status"""
        return {
            "enabled": self.enabled,
            "elapsed_time": round(time.time() - self.detection_start_time, 2),
            "frame_count": self.frame_count,
            "total_blinks": self.blink_detector.total_blinks,
            "challenge_active": self.pose_estimator.challenge_active,
            "confidence_stats": self.confidence_history.get_statistics()
        }


# Singleton instance
advanced_liveness_detector = AdvancedLivenessDetector()
