"""
Simple example demonstrating programmatic usage of the Advanced Liveness Detector
"""

import cv2
import sys
import os

# Add parent directory to path for Django imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Django setup
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_attendance.settings')
import django
django.setup()

from attendance.services.liveness_advanced import advanced_liveness_detector


def example_1_basic_detection():
    """Example 1: Basic liveness detection from webcam"""
    print("\n" + "="*70)
    print("Example 1: Basic Liveness Detection")
    print("="*70)
    
    cap = cv2.VideoCapture(0)
    
    print("Capturing frame from webcam...")
    ret, frame = cap.read()
    
    if not ret:
        print("Error: Could not read from webcam")
        cap.release()
        return
    
    print("Running liveness detection...")
    result = advanced_liveness_detector.detect_liveness(frame)
    
    print(f"\nResult:")
    print(f"  Is Live: {result.is_live}")
    print(f"  Confidence: {result.confidence:.1%}")
    print(f"  Reason: {result.reason}")
    
    if result.details:
        print(f"\nDetails:")
        if 'blink' in result.details:
            print(f"  Blinks: {result.details['blink'].get('total_blinks', 0)}")
            print(f"  EAR: {result.details['blink'].get('ear', 0):.3f}")
        
        if 'pose' in result.details:
            print(f"  Yaw: {result.details['pose'].get('yaw', 0):.1f}°")
            print(f"  Pitch: {result.details['pose'].get('pitch', 0):.1f}°")
    
    cap.release()
    print("\n✓ Example 1 complete")


def example_2_json_output():
    """Example 2: Get JSON output"""
    print("\n" + "="*70)
    print("Example 2: JSON Output")
    print("="*70)
    
    cap = cv2.VideoCapture(0)
    ret, frame = cap.read()
    
    if not ret:
        print("Error: Could not read from webcam")
        cap.release()
        return
    
    result = advanced_liveness_detector.detect_liveness(frame)
    
    print("\nJSON Output:")
    print(result.to_json())
    
    cap.release()
    print("\n✓ Example 2 complete")


def example_3_multiple_frames():
    """Example 3: Process multiple frames for temporal validation"""
    print("\n" + "="*70)
    print("Example 3: Multiple Frames (Temporal Validation)")
    print("="*70)
    
    cap = cv2.VideoCapture(0)
    
    print("\nProcessing 90 frames (3 seconds at 30 FPS)...")
    print("This allows temporal validation to kick in.\n")
    
    # Reset detector for clean start
    advanced_liveness_detector.reset()
    
    for i in range(90):
        ret, frame = cap.read()
        if not ret:
            break
        
        result = advanced_liveness_detector.detect_liveness(frame)
        
        # Print every 30 frames
        if (i + 1) % 30 == 0:
            print(f"Frame {i+1}:")
            print(f"  Is Live: {result.is_live}")
            print(f"  Confidence: {result.confidence:.1%}")
            print(f"  Elapsed: {result.details['temporal']['elapsed_time']:.1f}s")
            print()
    
    # Final result
    print("Final Result:")
    print(f"  Is Live: {result.is_live}")
    print(f"  Confidence: {result.confidence:.1%}")
    print(f"  Reason: {result.reason}")
    
    cap.release()
    print("\n✓ Example 3 complete")


def example_4_challenge_mode():
    """Example 4: Challenge mode"""
    print("\n" + "="*70)
    print("Example 4: Challenge Mode")
    print("="*70)
    
    cap = cv2.VideoCapture(0)
    
    # Initiate challenge
    instruction = advanced_liveness_detector.pose_estimator.initiate_challenge()
    print(f"\nChallenge initiated: {instruction}")
    print("Processing frames to check challenge completion...\n")
    
    max_frames = 150  # 5 seconds at 30 FPS
    for i in range(max_frames):
        ret, frame = cap.read()
        if not ret:
            break
        
        result = advanced_liveness_detector.detect_liveness(frame, require_challenge=True)
        
        # Print every 30 frames
        if (i + 1) % 30 == 0:
            print(f"Frame {i+1}: {result.reason}")
        
        # Check if challenge completed
        if "completed" in result.reason.lower():
            print(f"\n✓ Challenge completed at frame {i+1}!")
            print(f"  Confidence: {result.confidence:.1%}")
            break
    else:
        print("\n✗ Challenge not completed within timeout")
    
    cap.release()
    print("\n✓ Example 4 complete")


def example_5_detector_status():
    """Example 5: Get detector status"""
    print("\n" + "="*70)
    print("Example 5: Detector Status")
    print("="*70)
    
    cap = cv2.VideoCapture(0)
    
    # Process some frames
    print("\nProcessing 30 frames...")
    for i in range(30):
        ret, frame = cap.read()
        if not ret:
            break
        result = advanced_liveness_detector.detect_liveness(frame)
    
    # Get status
    status = advanced_liveness_detector.get_status()
    
    print("\nDetector Status:")
    print(f"  Enabled: {status['enabled']}")
    print(f"  Elapsed Time: {status['elapsed_time']:.1f}s")
    print(f"  Frame Count: {status['frame_count']}")
    print(f"  Total Blinks: {status['total_blinks']}")
    print(f"  Challenge Active: {status['challenge_active']}")
    
    if 'confidence_stats' in status:
        stats = status['confidence_stats']
        print(f"\nConfidence Statistics:")
        print(f"  Mean: {stats['mean']:.3f}")
        print(f"  Std: {stats['std']:.3f}")
        print(f"  Min: {stats['min']:.3f}")
        print(f"  Max: {stats['max']:.3f}")
        print(f"  Count: {stats['count']}")
    
    cap.release()
    print("\n✓ Example 5 complete")


def example_6_reset_detector():
    """Example 6: Reset detector"""
    print("\n" + "="*70)
    print("Example 6: Reset Detector")
    print("="*70)
    
    cap = cv2.VideoCapture(0)
    
    # Process some frames
    print("\nProcessing frames...")
    for i in range(30):
        ret, frame = cap.read()
        if not ret:
            break
        result = advanced_liveness_detector.detect_liveness(frame)
    
    print("Before reset:")
    status = advanced_liveness_detector.get_status()
    print(f"  Frame Count: {status['frame_count']}")
    print(f"  Total Blinks: {status['total_blinks']}")
    
    # Reset
    print("\nResetting detector...")
    advanced_liveness_detector.reset()
    
    print("After reset:")
    status = advanced_liveness_detector.get_status()
    print(f"  Frame Count: {status['frame_count']}")
    print(f"  Total Blinks: {status['total_blinks']}")
    
    cap.release()
    print("\n✓ Example 6 complete")


def example_7_image_file():
    """Example 7: Process image from file"""
    print("\n" + "="*70)
    print("Example 7: Process Image File")
    print("="*70)
    
    # Try to find an image file
    test_images = [
        'test_face.jpg',
        'face.jpg',
        'test.jpg'
    ]
    
    image_path = None
    for img in test_images:
        if os.path.exists(img):
            image_path = img
            break
    
    if not image_path:
        print("\nNo test image found. Capturing from webcam instead...")
        cap = cv2.VideoCapture(0)
        ret, frame = cap.read()
        cap.release()
        
        if not ret:
            print("Error: Could not capture frame")
            return
        
        # Save frame
        image_path = 'temp_test.jpg'
        cv2.imwrite(image_path, frame)
        print(f"Saved test image to {image_path}")
    
    print(f"\nLoading image from: {image_path}")
    frame = cv2.imread(image_path)
    
    if frame is None:
        print("Error: Could not load image")
        return
    
    print("Running liveness detection...")
    result = advanced_liveness_detector.detect_liveness(frame)
    
    print(f"\nResult:")
    print(f"  Is Live: {result.is_live}")
    print(f"  Confidence: {result.confidence:.1%}")
    print(f"  Reason: {result.reason}")
    
    print("\n✓ Example 7 complete")


def main():
    """Run all examples"""
    print("\n" + "="*70)
    print("Advanced Liveness Detection - Usage Examples")
    print("="*70)
    print("\nThis script demonstrates various ways to use the liveness detector.")
    print("Make sure your webcam is connected and accessible.")
    
    examples = [
        ("Basic Detection", example_1_basic_detection),
        ("JSON Output", example_2_json_output),
        ("Multiple Frames", example_3_multiple_frames),
        ("Challenge Mode", example_4_challenge_mode),
        ("Detector Status", example_5_detector_status),
        ("Reset Detector", example_6_reset_detector),
        ("Image File", example_7_image_file),
    ]
    
    print("\nAvailable examples:")
    for i, (name, _) in enumerate(examples, 1):
        print(f"  {i}. {name}")
    print(f"  {len(examples) + 1}. Run all examples")
    print("  0. Exit")
    
    try:
        choice = input("\nSelect example (0-{}): ".format(len(examples) + 1))
        choice = int(choice)
        
        if choice == 0:
            print("\nExiting...")
            return
        elif choice == len(examples) + 1:
            print("\nRunning all examples...")
            for name, func in examples:
                try:
                    func()
                except Exception as e:
                    print(f"\n✗ Error in {name}: {e}")
                    import traceback
                    traceback.print_exc()
        elif 1 <= choice <= len(examples):
            name, func = examples[choice - 1]
            try:
                func()
            except Exception as e:
                print(f"\n✗ Error: {e}")
                import traceback
                traceback.print_exc()
        else:
            print("\nInvalid choice")
    
    except ValueError:
        print("\nInvalid input")
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
    
    print("\n" + "="*70)
    print("Examples complete!")
    print("="*70)


if __name__ == "__main__":
    main()
