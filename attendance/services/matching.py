from students.models import Student
from .face_recognition import face_system
import cv2
import numpy as np
import os
from django.conf import settings
import sys

class StudentMatcher:
    def __init__(self):
        self.trainer_path = os.path.join(settings.BASE_DIR, 'trainer.yml')
        self.load_model()

    def load_model(self):
        if not hasattr(face_system, 'recognizer') or face_system.recognizer is None:
            print("LBPH Recognizer not available. Skipping model load.", file=sys.stderr)
            return

        if os.path.exists(self.trainer_path):
            try:
                face_system.recognizer.read(self.trainer_path)
                face_system.is_trained = True
                print(f"Model loaded from {self.trainer_path}", file=sys.stderr)
            except Exception as e:
                print(f"Error loading model: {e}", file=sys.stderr)
                # self.train_model() # Don't auto-train if load fails, might just be empty
        else:
            print("No trainer.yml found. Training from scratch...", file=sys.stderr)
            self.train_model()

    def train_model(self):
        """Train LBPH recognizer with dataset images"""
        if not hasattr(face_system, 'recognizer') or face_system.recognizer is None:
            print("LBPH Recognizer not available. Skipping training.", file=sys.stderr)
            return

        faces = []
        labels = []
        
        dataset_root = os.path.join(settings.MEDIA_ROOT, 'dataset')
        if not os.path.exists(dataset_root):
            print("No dataset directory found.", file=sys.stderr)
            return

        print("Starting Training...", file=sys.stderr)
        
        # Iterate through student folders
        for student_id_str in os.listdir(dataset_root):
            student_dir = os.path.join(dataset_root, student_id_str)
            if not os.path.isdir(student_dir): continue
            
            try:
                student_id = int(student_id_str)
            except:
                continue

            for filename in os.listdir(student_dir):
                if filename.endswith('.jpg') or filename.endswith('.png'):
                    path = os.path.join(student_dir, filename)
                    try:
                        # Images are already cropped/gray from registration view
                        img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
                        if img is None: continue
                        
                        faces.append(img)
                        labels.append(student_id)
                    except Exception as e:
                        print(f"Error reading {path}: {e}", file=sys.stderr)
        
        if faces:
            try:
                face_system.train(faces, labels)
                # Save Model
                face_system.recognizer.write(self.trainer_path)
                print(f"Model saved to {self.trainer_path}", file=sys.stderr)
            except Exception as e:
                print(f"Error saving trainer: {e}", file=sys.stderr)
        else:
            print("No training data found!", file=sys.stderr)

    def match_face(self, face_img):
        """
        Predict using LBPH
        """
        if not face_system.is_trained:
            return None, float('inf')
            
        label, confidence = face_system.predict(face_img)
        
        # LBPH Threshold (Distance)
        # 0 is perfect match. 
        # With multi-shot, we can be slightly stricter for better accuracy, 
        # or keep loose for better recall.
        if confidence < 85: 
            return label, confidence
        
        return None, confidence

student_matcher = StudentMatcher()
