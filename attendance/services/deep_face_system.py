import cv2
import numpy as np
import sys
import os
import pickle
from django.conf import settings

# Optional imports with graceful fallback
try:
    import onnxruntime
    ONNX_AVAILABLE = True
except Exception as e:
    print(f"⚠️  onnxruntime import failed: {e}", file=sys.stderr)
    ONNX_AVAILABLE = False

try:
    from sklearn.metrics.pairwise import cosine_similarity
    SKLEARN_AVAILABLE = True
except Exception as e:
    print(f"⚠️  sklearn import failed: {e}", file=sys.stderr)
    SKLEARN_AVAILABLE = False

try:
    from insightface.app import FaceAnalysis
    INSIGHTFACE_AVAILABLE = True
except Exception as e:
    print(f"⚠️  InsightFace import failed: {e}", file=sys.stderr)
    FaceAnalysis = None
    INSIGHTFACE_AVAILABLE = False

# Import advanced liveness detector
try:
    from .liveness_advanced import advanced_liveness_detector
    LIVENESS_ADVANCED_AVAILABLE = True
except Exception as e:
    print(f"⚠️  Advanced liveness detector import failed: {e}", file=sys.stderr)
    advanced_liveness_detector = None
    LIVENESS_ADVANCED_AVAILABLE = False

# Import anti-spoofing system
try:
    from .anti_spoofing import AntiSpoofingSystem
    ANTISPOOFING_AVAILABLE = True
except Exception as e:
    print(f"⚠️  Anti-spoofing system import failed: {e}", file=sys.stderr)
    AntiSpoofingSystem = None
    ANTISPOOFING_AVAILABLE = False

class DeepFaceSystem:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DeepFaceSystem, cls).__new__(cls)
            cls._instance.initialized = False
        return cls._instance

    def __init__(self):
        if self.initialized:
            return

        self.app = None # InsightFace App
        self.anti_spoof = None # MiniFASNet
        
        # Load known faces from DB into memory for fast matching
        self.known_embeddings = [] 
        self.known_ids = []
        
        self.initialized = True
        print("DeepFaceSystem created (lazy loaded).", file=sys.stderr)

    def load_models(self):
        if self.app is not None:
            return

        if not INSIGHTFACE_AVAILABLE or not ONNX_AVAILABLE:
            print("⚠️  Deep learning models unavailable. Using fallback mode.", file=sys.stderr)
            print("    System will use basic face recognition if configured.", file=sys.stderr)
            return

        try:
            print("Loading InsightFace Logic (RetinaFace + ArcFace)...", file=sys.stderr)
            # using 'buffalo_sc' - small, cpu-friendly model pack
            # providers=['CPUExecutionProvider'] forces CPU mode
            self.app = FaceAnalysis(name='buffalo_sc', providers=['CPUExecutionProvider'])
            self.app.prepare(ctx_id=0, det_size=(640, 640))
            
            print("Loading Anti-Spoofing Logic...", file=sys.stderr)
            if ANTISPOOFING_AVAILABLE:
                self.anti_spoof = AntiSpoofingSystem()
            
            self.reload_database()
            print("✅ DeepFaceSystem Models Loaded Successfully.", file=sys.stderr)
        except Exception as e:
            print(f"❌ Error loading models: {e}", file=sys.stderr)
            print("    Falling back to basic mode.", file=sys.stderr)
            self.app = None

    def reload_database(self):
        """Re-fetch all embeddings from DB into RAM"""
        from students.models import Student
        print("Reloading Face Database...", file=sys.stderr)
        
        students = Student.objects.exclude(face_embedding=None)
        self.known_embeddings = []
        self.known_ids = []
        
        for s in students:
            emb = s.get_embedding()
            if emb is not None:
                self.known_embeddings.append(emb)
                self.known_ids.append(s.id)
                
        # Normalize for Cosine Similarity
        if self.known_embeddings:
            self.known_embeddings = np.array(self.known_embeddings)
            # Ensure proper shape (N, 512) and normalize
            norm = np.linalg.norm(self.known_embeddings, axis=1, keepdims=True)
            self.known_embeddings = self.known_embeddings / (norm + 1e-10)
            
        print(f"Loaded {len(self.known_ids)} students into memory.", file=sys.stderr)

    def get_embedding(self, img_bgr):
        """Extract embedding from an image (for registration)"""
        self.load_models()
        
        if self.app is None:
            print("⚠️  Cannot extract embedding: Models not loaded", file=sys.stderr)
            return None
        
        try:
            faces = self.app.get(img_bgr)
            if len(faces) == 0:
                return None
            
            # Return the largest face's embedding
            # sort by area (w*h) descending
            faces = sorted(faces, key=lambda x: (x.bbox[2]-x.bbox[0]) * (x.bbox[3]-x.bbox[1]), reverse=True)
            return faces[0].embedding # 512-D vector
        except Exception as e:
            print(f"Error extracting embedding: {e}", file=sys.stderr)
            return None

    def identify_face(self, face_embedding, threshold=0.5):
        """
        Match embedding against database using Cosine Similarity
        Returns: (student_id, score) or (None, score)
        """
        if not self.known_embeddings:
            return None, 0.0

        # Normalize input
        norm = np.linalg.norm(face_embedding)
        source_emb = face_embedding / (norm + 1e-10)
        
        # Cosine Similarity: Dot product of normalized vectors
        # shape: (1, 512) x (N, 512).T = (1, N)
        scores = np.dot(self.known_embeddings, source_emb)
        
        best_idx = np.argmax(scores)
        best_score = scores[best_idx]
        
        if best_score > threshold:
            return self.known_ids[best_idx], best_score
        
        return None, best_score

    def process_frame(self, frame_bgr):
        """
        Full Pipeline: Detect -> Recognize -> Liveness -> Decision
        Returns list of results:
        """
        self.load_models()
        
        # Return empty if models not loaded
        if self.app is None:
            return self.process_frame_basic(frame_bgr)
        
        results = []
        
        try:
            # 1. Detection & Recognition (InsightFace)
            # This returns detection box, landmarks, and embedding in one pass!
            faces = self.app.get(frame_bgr)
            
            for face in faces:
                bbox = face.bbox.astype(int) # [x1, y1, x2, y2]
                embedding = face.embedding
                
                # --- Recognition ---
                student_id, match_score = self.identify_face(embedding)
                name = "Unknown"
                
                if student_id:
                    from students.models import Student
                    try:
                        name = Student.objects.get(id=student_id).first_name
                    except:
                        pass

                # --- Liveness (Behavioral) ---
                x1, y1, x2, y2 = bbox
                # Clamp coordinates
                h, w = frame_bgr.shape[:2]
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w, x2), min(h, y2)
                
                face_roi = frame_bgr[y1:y2, x1:x2]
                
                # Perform Behavioral Check (Blink, Pose)
                behavioral_score = 0.5  # Default if liveness not available
                liveness_reason = "Liveness check unavailable"
                
                if LIVENESS_ADVANCED_AVAILABLE and advanced_liveness_detector:
                    try:
                        liveness_result = advanced_liveness_detector.detect_liveness(frame_bgr)
                        behavioral_score = liveness_result.confidence if liveness_result.is_live else 0.0
                        liveness_reason = liveness_result.reason
                    except Exception as e:
                        pass

                # --- Anti-Spoofing (Texture/CNN) ---
                texture_score = 0.6  # Default if anti-spoof not available
                if self.anti_spoof and face_roi.size > 0:
                    try:
                        texture_score = self.anti_spoof.predict(face_roi)
                    except Exception as e:
                        pass

                # --- Weighted Decision Logic ---
                # User Formula: 0.5*Match + 0.3*Liveness + 0.2*Texture
                
                final_score = (0.5 * match_score) + (0.3 * behavioral_score) + (0.2 * texture_score)
                
                is_valid_user = (
                    match_score > 0.4 and 
                    behavioral_score > 0.5 and 
                    final_score > 0.6
                )

                results.append({
                    'box': bbox,
                    'student_id': student_id if is_valid_user else None,
                    'name': name if is_valid_user else "Unknown",
                    'is_live': is_valid_user, # Overall valid
                    'final_score': round(final_score, 2),
                    'scores': {
                        'match': round(match_score, 2),
                        'liveness': round(behavioral_score, 2), # Behavioral
                        'texture': round(texture_score, 2)     # CNN
                    },
                    'reason': liveness_reason
                })
        except Exception as e:
            print(f"Error in process_frame: {e}", file=sys.stderr)
            return self.process_frame_basic(frame_bgr)
            
        return results

    def process_frame_basic(self, frame_bgr):
        """Fallback to Haar Cascades + LBPH"""
        results = []
        try:
            from .face_recognition import face_system
            if not face_system: return []
            
            # Detect
            boxes, _ = face_system.detect_faces_raw(frame_bgr)
            
            # Attempt Legacy Recognition
            try:
                from .matching import student_matcher
            except ImportError:
                student_matcher = None

            for (x1, y1, x2, y2) in boxes:
                student_id = None
                conf = 100
                name = "Unknown"
                
                # Match using LBPH if available
                if student_matcher and face_system.has_lbph and face_system.is_trained:
                     try:
                         face_img = frame_bgr[y1:y2, x1:x2]
                         res_id, res_conf = student_matcher.match_face(face_img)
                         if res_id:
                             student_id = res_id
                             conf = res_conf
                     except Exception as e:
                         # print(f"Basic matching error: {e}", file=sys.stderr)
                         pass
                
                if student_id:
                     from students.models import Student
                     try:
                         name = Student.objects.get(id=student_id).first_name
                     except:
                         pass

                # Calculate a normalized score for UI
                # LBPH: < 50 is good. > 100 is bad.
                # Score = 1.0 - (conf / 100)
                norm_score = max(0.0, min(1.0, (100 - conf) / 100.0)) if student_id else 0.0
                
                results.append({
                    'box': [x1, y1, x2, y2],
                    'student_id': student_id,
                    'name': name,
                    'is_live': True, # Assume live in basic mode
                    'final_score': round(norm_score, 2),
                    'scores': {'match': round(norm_score, 2), 'liveness': 1.0, 'texture': 0.0},
                    'reason': 'Basic Mode (Legacy)'
                })
        except Exception as e:
            print(f"Basic mode error: {e}", file=sys.stderr)
            
        return results

# Implementation Singleton
deep_face_system = DeepFaceSystem()
