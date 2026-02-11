import cv2
import sys
import numpy as np
from django.conf import settings
from django.utils import timezone
import time
from .deep_face_system import deep_face_system
from attendance.models import ClassSession, AttendanceLog
from students.models import Student

class VideoCamera:
    def __init__(self):
        self.video = None # Lazy load
        
        self.current_session = None
        self.frame_count = 0
        self.last_check_time = 0
        self.last_results = []
        self.update_session()

    def __del__(self):
        if self.video and self.video.isOpened():
            self.video.release()

    def update_session(self):
        try:
            if time.time() - self.last_check_time < 3:
                return # Check max every 3 secs
            self.last_check_time = time.time()

            now = timezone.now()
            # Find active session
            session = ClassSession.objects.filter(is_active=True, start_time__lte=now, end_time__gte=now).first()
            self.current_session = session
            if session:
                # print(f"Active Session: {session.course_name}", file=sys.stderr)
                pass
        except Exception as e:
            print(f"Session Update Error: {e}", file=sys.stderr)

    def get_placeholder_frame(self):
        # Create a black image with text
        img = np.zeros((480, 640, 3), np.uint8)
        font = cv2.FONT_HERSHEY_SIMPLEX
        
        text1 = "No Active Session"
        text2 = "Start a session to enable camera"
        
        # Centered text
        cv2.putText(img, text1, (180, 220), font, 1, (0, 0, 255), 2)
        cv2.putText(img, text2, (100, 260), font, 0.7, (255, 255, 255), 1)
        
        ret, jpeg = cv2.imencode('.jpg', img)
        return jpeg.tobytes()

    def get_frame(self):
        # 1. Check Session State
        self.update_session()
        
        # 2. If NO SESSION -> Ensure Camera is OFF and Return Placeholder
        if not self.current_session:
            if self.video and self.video.isOpened():
                self.video.release()
            return self.get_placeholder_frame()
            
        # 3. If SESSION EXISTS -> Ensure Camera is ON
        if self.video is None or not self.video.isOpened():
            self.video = cv2.VideoCapture(0)
            if not self.video.isOpened():
                 return self.get_placeholder_frame()

        success, frame = self.video.read()
        if not success:
            self.video.release()
            return self.get_placeholder_frame()

        self.frame_count += 1

        # 4. Deep Learning Pipeline (Process every 3rd frame for CPU optimization)
        if self.frame_count % 3 == 0:
            self.last_results = deep_face_system.process_frame(frame)
        
        # 5. Annotate using last known results (Smoothing)
        annotated_frame = frame.copy()
        
        for result in self.last_results:
            bbox = result['box']
            if bbox is None: continue
            
            x1, y1, x2, y2 = bbox
            name = result['name']
            is_live = result['is_live']
            final_score = result['final_score']
            student_id = result['student_id']
            scores = result['scores']
            
            # Color Logic
            if is_live and student_id:
                 color = (0, 255, 0) # Green
                 status_text = f"{name} ({int(final_score*100)}%)"

                 # LOG ATTENDANCE
                 if self.current_session:
                     try:
                         student = Student.objects.get(id=student_id)
                         log, created = AttendanceLog.objects.get_or_create(
                             session=self.current_session,
                             student=student,
                             defaults={
                                 'status': 'PRESENT', 
                                 'confidence_score': final_score
                             }
                         )
                         if not created:
                             # Update heartbeat
                             log.last_seen = timezone.now()
                             # Update score if better
                             if final_score > log.confidence_score:
                                 log.confidence_score = final_score
                             log.save()
                     except Exception as e:
                         print(f"Log Error: {e}", file=sys.stderr)

            else:
                 color = (0, 0, 255) # Red
                 reason = result.get('reason', 'Unknown')
                 if not is_live:
                     status_text = f"SPOOF: {reason}"
                 else:
                     status_text = "Unknown Face"

            # Draw Box
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
            
            # Draw Text Background
            cv2.rectangle(annotated_frame, (x1, y1-25), (x2, y1), color, -1)
            cv2.putText(annotated_frame, status_text, (x1+5, y1-5), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            
            # Debug Scores
            debug_info = f"M:{scores['match']} L:{scores['liveness']} T:{scores['texture']}"
            cv2.putText(annotated_frame, debug_info, (x1, y2+15), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)

        ret, jpeg = cv2.imencode('.jpg', annotated_frame)
        return jpeg.tobytes()
