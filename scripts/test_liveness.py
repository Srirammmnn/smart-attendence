"""
Test script for Advanced Liveness Detection Module
Demonstrates real-time liveness detection with webcam
"""

import cv2
import sys
import os
import time
import json

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Django setup
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_attendance.settings')
import django
django.setup()

from attendance.services.liveness_advanced import advanced_liveness_detector, LivenessResult


def draw_liveness_info(frame, result: LivenessResult, fps: float):
    """Draw liveness detection information on frame"""
    h, w = frame.shape[:2]
    
    # Create semi-transparent overlay
    overlay = frame.copy()
    
    # Determine color based on liveness
    if result.is_live:
        color = (0, 255, 0)  # Green
        status_text = "LIVE ✓"
    else:
        color = (0, 0, 255)  # Red
        status_text = "SPOOFING ✗"
    
    # Draw status bar
    cv2.rectangle(overlay, (0, 0), (w, 80), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)
    
    # Draw status
    cv2.putText(frame, status_text, (10, 35), 
                cv2.FONT_HERSHEY_BOLD, 1.2, color, 3)
    
    # Draw confidence
    conf_text = f"Confidence: {result.confidence:.1%}"
    cv2.putText(frame, conf_text, (10, 65), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    
    # Draw FPS
    fps_text = f"FPS: {fps:.1f}"
    cv2.putText(frame, fps_text, (w - 150, 35), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    
    # Draw reason
    reason_text = result.reason[:60]  # Truncate if too long
    cv2.putText(frame, reason_text, (10, h - 20), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    # Draw detailed info if available
    if result.details:
        y_offset = 100
        
        # Blink info
        if 'blink' in result.details:
            blink_info = result.details['blink']
            if 'ear' in blink_info:
                ear_text = f"EAR: {blink_info['ear']:.3f}"
                cv2.putText(frame, ear_text, (10, y_offset), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                y_offset += 25
            
            if 'total_blinks' in blink_info:
                blink_text = f"Blinks: {blink_info['total_blinks']}"
                cv2.putText(frame, blink_text, (10, y_offset), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                y_offset += 25
        
        # Pose info
        if 'pose' in result.details:
            pose_info = result.details['pose']
            if 'yaw' in pose_info and 'pitch' in pose_info:
                pose_text = f"Pose: Yaw={pose_info['yaw']:.1f}° Pitch={pose_info['pitch']:.1f}°"
                cv2.putText(frame, pose_text, (10, y_offset), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                y_offset += 25
        
        # Texture info
        if 'texture' in result.details:
            texture_info = result.details['texture']
            if 'laplacian_variance' in texture_info:
                lap_text = f"Sharpness: {texture_info['laplacian_variance']:.1f}"
                cv2.putText(frame, lap_text, (10, y_offset), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                y_offset += 25
            
            if 'moire_detected' in texture_info:
                moire_text = f"Moiré: {'Yes' if texture_info['moire_detected'] else 'No'}"
                moire_color = (0, 0, 255) if texture_info['moire_detected'] else (0, 255, 0)
                cv2.putText(frame, moire_text, (10, y_offset), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, moire_color, 1)
                y_offset += 25
        
        # Temporal info
        if 'temporal' in result.details:
            temporal_info = result.details['temporal']
            if 'elapsed_time' in temporal_info:
                time_text = f"Time: {temporal_info['elapsed_time']:.1f}s"
                cv2.putText(frame, time_text, (10, y_offset), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                y_offset += 25
    
    return frame


def main():
    """Main test function"""
    print("=" * 70)
    print("Advanced Liveness Detection Test")
    print("=" * 70)
    print("\nControls:")
    print("  'q' - Quit")
    print("  'r' - Reset detector")
    print("  'c' - Initiate head pose challenge")
    print("  's' - Save current result to JSON")
    print("  'SPACE' - Pause/Resume")
    print("\nStarting webcam...\n")
    
    # Initialize webcam
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: Could not open webcam")
        return
    
    # Set resolution
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    
    # FPS calculation
    fps = 0
    frame_count = 0
    start_time = time.time()
    
    paused = False
    last_result = None
    
    print("Webcam started. Press 'q' to quit.\n")
    
    while True:
        if not paused:
            ret, frame = cap.read()
            if not ret:
                print("Error: Failed to read frame")
                break
            
            # Flip frame for mirror effect
            frame = cv2.flip(frame, 1)
            
            # Perform liveness detection
            result = advanced_liveness_detector.detect_liveness(frame, require_challenge=False)
            last_result = result
            
            # Calculate FPS
            frame_count += 1
            if frame_count % 30 == 0:
                end_time = time.time()
                fps = 30 / (end_time - start_time)
                start_time = end_time
            
            # Draw information on frame
            display_frame = draw_liveness_info(frame, result, fps)
        else:
            # Show paused frame
            if last_result:
                display_frame = draw_liveness_info(frame, last_result, fps)
            else:
                display_frame = frame
            
            cv2.putText(display_frame, "PAUSED", (display_frame.shape[1]//2 - 100, 50), 
                       cv2.FONT_HERSHEY_BOLD, 1.5, (0, 255, 255), 3)
        
        # Display frame
        cv2.imshow('Advanced Liveness Detection', display_frame)
        
        # Handle keyboard input
        key = cv2.waitKey(1) & 0xFF
        
        if key == ord('q'):
            print("\nQuitting...")
            break
        elif key == ord('r'):
            print("\nResetting detector...")
            advanced_liveness_detector.reset()
            print("Detector reset complete.")
        elif key == ord('c'):
            print("\nInitiating head pose challenge...")
            instruction = advanced_liveness_detector.pose_estimator.initiate_challenge()
            print(f"Challenge: {instruction}")
        elif key == ord('s'):
            if last_result:
                timestamp = time.strftime("%Y%m%d_%H%M%S")
                filename = f"liveness_result_{timestamp}.json"
                with open(filename, 'w') as f:
                    json.dump(last_result.to_dict(), f, indent=2)
                print(f"\nResult saved to {filename}")
                
                # Also save the frame
                frame_filename = f"liveness_frame_{timestamp}.jpg"
                cv2.imwrite(frame_filename, frame)
                print(f"Frame saved to {frame_filename}")
        elif key == ord(' '):
            paused = not paused
            print(f"\n{'Paused' if paused else 'Resumed'}")
    
    # Cleanup
    cap.release()
    cv2.destroyAllWindows()
    
    # Print final status
    print("\n" + "=" * 70)
    print("Final Detector Status:")
    print("=" * 70)
    status = advanced_liveness_detector.get_status()
    print(json.dumps(status, indent=2))
    print("\nTest completed.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user.")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
