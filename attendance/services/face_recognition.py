import cv2
import numpy as np
import os
from django.conf import settings

class FaceRecognitionSystem:
    def __init__(self):
        print("Loading OpenCV Face Recognition models...")
        # Load Haar Cascade for detection
        try:
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        except AttributeError:
             import os
             cascade_path = os.path.join(os.path.dirname(cv2.__file__), 'data', 'haarcascade_frontalface_default.xml')
             if not os.path.exists(cascade_path):
                 # Last resort: look in local directory or assume it's in the current path
                 cascade_path = 'haarcascade_frontalface_default.xml'
        self.detector = cv2.CascadeClassifier(cascade_path)
        
        # LBPH Recognizer (Requires opencv-contrib-python)
        try:
            if hasattr(cv2, 'face'):
                self.recognizer = cv2.face.LBPHFaceRecognizer_create()
                self.has_lbph = True
            else:
                print("Warning: cv2.face not available. Install opencv-contrib-python for LBPH.", file=sys.stderr)
                self.recognizer = None
                self.has_lbph = False
        except Exception:
             self.recognizer = None
             self.has_lbph = False
             
        self.is_trained = False

    def detect_faces_raw(self, frame):
        """
        Returns bounding boxes (x, y, w, h)
        """
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
        
        # Convert (x,y,w,h) to (x,y,x+w,y+h) to match previous API expected by camera.py
        boxes = []
        for (x, y, w, h) in faces:
            boxes.append((x, y, x+w, y+h))
            
        return boxes, [] # No probs in Haar

    def detect_align(self, frame):
        """
        Returns cropped face gray image for recognition
        """
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
        
        if len(faces) > 0:
            (x, y, w, h) = faces[0]
            return gray[y:y+h, x:x+w]
        return None

    def train(self, faces, labels):
        if not self.has_lbph or self.recognizer is None:
            return
            
        if len(faces) > 0:
            self.recognizer.train(faces, np.array(labels))
            self.is_trained = True
            print(f"Model trained on {len(faces)} faces.", file=sys.stderr)

    def predict(self, face_img):
        if not self.has_lbph or not self.is_trained or self.recognizer is None:
            return None, float('inf')
            
        # Ensure face_img is gray
        if len(face_img.shape) == 3:
            face_img = cv2.cvtColor(face_img, cv2.COLOR_BGR2GRAY)
            
        label, confidence = self.recognizer.predict(face_img)
        # LBPH confidence: 0 is perfect match. < 50 is good. > 80 is probably unknown.
        return label, confidence

# Singleton
face_system = FaceRecognitionSystem()
