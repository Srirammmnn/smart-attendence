from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import cv2
import numpy as np
import base64
import json
import os
from django.conf import settings
from .models import Student
from attendance.services.face_recognition import face_system

@csrf_exempt
def register_student(request):
    # GET: Render the Page
    if request.method == 'GET':
        return render(request, 'students/register.html')

    # POST: Handle Registration API
    if request.method == 'POST':
        try:
            if not request.body:
                return JsonResponse({'status': 'error', 'message': 'Empty request body'}, status=400)
                
            data = json.loads(request.body)
            first_name = data.get('first_name')
            last_name = data.get('last_name')
            roll_number = data.get('roll_number')
            department = data.get('department')
            provided_password = data.get('password')
            imgstr = data.get('image')
            frame_index = data.get('frame_index', 0)
            total_frames = data.get('total_frames', 1)
            
            # Validation
            if not all([first_name, last_name, roll_number, department, imgstr]):
                return JsonResponse({'status': 'error', 'message': 'Missing required fields'})

            # Decode image
            if 'base64,' in imgstr:
                imgstr = imgstr.split('base64,')[1]
            
            try:
                nparr = np.frombuffer(base64.b64decode(imgstr), np.uint8)
                frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            except Exception as e:
                return JsonResponse({'status': 'error', 'message': 'Image decoding failed'})

            if frame is None:
                return JsonResponse({'status': 'error', 'message': 'Invalid image data'})

            # Detect Face & Get Embedding (Deep Learning)
            from attendance.services.deep_face_system import deep_face_system
            
            # This loads models on first use
            embedding = deep_face_system.get_embedding(frame)
            
            if embedding is None:
                 print(f"Frame {frame_index}: No face detected (InsightFace)")
                 return JsonResponse({'status': 'error', 'message': 'Face detection failed. Adjust lighting/position.'})

            # Get or Create Student (Only on first frame)
            if frame_index == 0:
                student, created = Student.objects.get_or_create(
                    roll_number=roll_number,
                    defaults={
                        'first_name': first_name,
                        'last_name': last_name,
                        'department': department
                    }
                )
                
                # Update attributes
                student.first_name = first_name
                student.last_name = last_name
                student.department = department
                
                # Save Embedding (Crucial Step)
                student.set_embedding(embedding)
                student.save()
                
                # Auto-create User Logic
                if not student.user:
                    from users.models import CustomUser
                    final_password = provided_password if provided_password and provided_password.strip() else roll_number
                    
                    user = CustomUser.objects.filter(username=roll_number).first()
                    if not user:
                        try:
                            user = CustomUser.objects.create_user(username=roll_number, password=final_password)
                            user.role = 'STUDENT'
                            user.save()
                        except Exception as e:
                            pass
                    
                    if user:
                        student.user = user
                        student.save()
            else:
                try:
                    student = Student.objects.get(roll_number=roll_number)
                    # Average the embeddings for better accuracy?
                    # For simplicity, we keep the first high-quality one, or average them.
                    # Here we updating it with the latest frame's embedding to ensure we have a good one.
                    # A production system would average 5-10 frames.
                    # Let's simple average: new = (old + new) / 2
                    old_emb = student.get_embedding()
                    if old_emb is not None:
                        new_emb = (old_emb + embedding) / 2.0
                        student.set_embedding(new_emb)
                        student.save()
                        
                except Student.DoesNotExist:
                    return JsonResponse({'status': 'error', 'message': 'Student record lost.'})

            # Save to Dataset (Optional but recommended for audit)
            dataset_dir = os.path.join(settings.MEDIA_ROOT, 'dataset', str(student.id))
            os.makedirs(dataset_dir, exist_ok=True)
            
            file_path = os.path.join(dataset_dir, f"{frame_index}.jpg")
            cv2.imwrite(file_path, frame) # Save full frame or crop? Full frame is better for deep learning detection re-verification
            
            # If this is the last frame, Finalize
            if frame_index == total_frames - 1:
                print(f"Registration complete for {roll_number}. Embedding saved.")
                
                # Set Main Photo
                from django.core.files.base import ContentFile
                with open(file_path, 'rb') as f:
                    student.photo.save(f"{roll_number}.jpg", ContentFile(f.read()), save=True)
                
                # Reload In-Memory Database for Real-time matching
                deep_face_system.reload_database()
                
                return JsonResponse({'status': 'complete', 'message': 'Registration Complete! Embedding Stored.'})
            
            return JsonResponse({'status': 'success', 'message': f'Frame {frame_index} processed'})
            
        except json.JSONDecodeError:
             return JsonResponse({'status': 'error', 'message': 'Invalid JSON body'}, status=400)
        except Exception as e:
            print(f"Reg Error: {e}")
            import traceback
            traceback.print_exc()
            return JsonResponse({'status': 'error', 'message': str(e)})

    return JsonResponse({'status': 'error', 'message': 'Invalid request method'}, status=405)

from django.contrib.auth.decorators import login_required
import shutil

@csrf_exempt
@login_required
def delete_student(request, student_id):
    if request.method == 'POST':
        # Permission Check (Optional but good)
        # assuming Request User has a role field as per models.py
        if getattr(request.user, 'role', 'STUDENT') == 'STUDENT':
             return JsonResponse({'status': 'error', 'message': 'Permission denied'}, status=403)

        try:
            student = Student.objects.get(id=student_id)
            
            # 1. Delete Dataset Directory
            dataset_dir = os.path.join(settings.MEDIA_ROOT, 'dataset', str(student.id))
            if os.path.exists(dataset_dir):
                shutil.rmtree(dataset_dir)
            
            # 2. Delete User (Cascades to Student) OR Delete Student
            if student.user:
                student.user.delete()
            else:
                student.delete()
            
            # 3. Retrain Model
            from attendance.services.matching import student_matcher
            student_matcher.train_model()
            
            return JsonResponse({'status': 'success'})
        except Student.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Student not found'}, status=404)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)
    return JsonResponse({'status': 'error', 'message': 'Invalid method'}, status=405)
