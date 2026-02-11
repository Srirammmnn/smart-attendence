from django.shortcuts import render, redirect
from django.http import StreamingHttpResponse, HttpResponse, JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from .services.camera import VideoCamera
from .models import ClassSession, AttendanceLog
from students.models import Student
from django.utils import timezone
from datetime import datetime
from .services.analytics import AnalyticsService

# Generator for video feed
def gen(camera):
    while True:
        frame = camera.get_frame()
        if frame:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n\r\n')

# Global camera instance to persist state (simple approach for single-process dev server)
# In production, this needs a better architecture (e.g. separate streaming process)
camera = None

def video_feed(request):
    global camera
    if camera is None:
        camera = VideoCamera()
    return StreamingHttpResponse(gen(camera),
                                 content_type='multipart/x-mixed-replace; boundary=frame')

@login_required
def dashboard(request):
    if request.user.role == 'STUDENT':
        return redirect('student_dashboard')

    # Get active session
    now = timezone.now()
    active_session = ClassSession.objects.filter(is_active=True, start_time__lte=now, end_time__gte=now).first()
    
    context = {
        'active_session': active_session,
        'total_students': Student.objects.count(),
        'present_count': AttendanceLog.objects.filter(session=active_session, status='PRESENT').count() if active_session else 0
    }
    return render(request, 'attendance/dashboard.html', context)

@login_required
def dashboard_stats(request):
    now = timezone.now()
    active_session = ClassSession.objects.filter(is_active=True, start_time__lte=now, end_time__gte=now).first()
    
    # 1. Attendance History & Defaulters
    total_sessions = ClassSession.objects.count()
    all_students = Student.objects.all()
    
    student_data = [] # For list view
    defaulters = []
    
    present_ids = []
    if active_session:
         present_ids = list(AttendanceLog.objects.filter(session=active_session, status='PRESENT').values_list('student_id', flat=True))

    for student in all_students:
        # Calculate Attendance %
        attended = AttendanceLog.objects.filter(student=student, status='PRESENT').count()
        percentage = (attended / total_sessions * 100) if total_sessions > 0 else 0
        
        # Determine Status in Current Session
        is_present = student.id in present_ids
        
        s_info = {
            'id': student.id,
            'name': f"{student.first_name} {student.last_name}",
            'roll': student.roll_number,
            'attendance_pct': round(percentage, 1),
            'is_defaulter': percentage < 75,
            'status': 'PRESENT' if is_present else 'ABSENT'
        }
        student_data.append(s_info)
        
        if s_info['is_defaulter']:
            defaulters.append(s_info)

    # Analytics Service Integration
    analytics = AnalyticsService()
    shortage_prediction = analytics.get_attendance_shortage_prediction()
    chart_data = analytics.get_dashboard_charts()

    data = {
        'active_session': {
            'id': active_session.id,
            'course_name': active_session.course_name,
            'start_time': timezone.localtime(active_session.start_time).strftime("%H:%M"),
            'end_time': timezone.localtime(active_session.end_time).strftime("%H:%M"),
        } if active_session else None,
        'total_students': all_students.count(),
        'present_count': len(present_ids),
        'absent_count': all_students.count() - len(present_ids),
        'student_list': student_data, # Full list for manual override
        'defaulters': defaulters,
        'shortage_prediction': shortage_prediction,
        'chart_data': chart_data
    }
    return JsonResponse(data)

@csrf_exempt
@login_required
def mark_attendance(request):
    if request.method == 'POST':
        import json
        data = json.loads(request.body)
        session_id = data.get('session_id')
        student_id = data.get('student_id')
        status = data.get('status') # 'PRESENT' or 'ABSENT'
        
        try:
            session = ClassSession.objects.get(id=session_id)
            student = Student.objects.get(id=student_id)
            
            log, created = AttendanceLog.objects.get_or_create(
                session=session,
                student=student
            )
            log.status = status
            if status == 'PRESENT':
                log.last_seen = timezone.now()
            log.save()
            
            return JsonResponse({'status': 'success'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)})
    return JsonResponse({'status': 'error', 'message': 'Invalid method'})

@login_required
def start_session(request):
    now = timezone.now()
    # Deactivate any existing active sessions to prevent duplicates
    ClassSession.objects.filter(is_active=True).update(is_active=False, end_time=now)
    
    # Create a new session for 4 hours
    ClassSession.objects.create(
        faculty=request.user,
        course_name="Session " + now.strftime("%H:%M"),
        start_time=now,
        end_time=now + timezone.timedelta(hours=4),
        is_active=True
    )
    # Refresh camera session
    global camera
    if camera:
        camera.update_session()
    return redirect('dashboard')

@login_required
def end_session(request):
    now = timezone.now()
    # Deactivate active sessions
    ClassSession.objects.filter(is_active=True).update(is_active=False, end_time=now)
    
    # Refresh camera session
    global camera
    if camera:
        camera.update_session()
    return redirect('dashboard')

@login_required
def report(request):
    date_str = request.GET.get('date')
    if date_str:
        date = timezone.datetime.strptime(date_str, '%Y-%m-%d').date()
    else:
        # Use local date instead of UTC date
        date = timezone.localtime(timezone.now()).date()
        
    # debug print
    print(f"Report requesting date: {date}")
    
    # Filter using range to avoid timezone ambiguity
    # Create start and end aware datetimes for the selected date in current timezone
    start_of_day = timezone.make_aware(datetime.combine(date, datetime.min.time()))
    end_of_day = timezone.make_aware(datetime.combine(date, datetime.max.time()))
    
    print(f"Filtering logs between {start_of_day} and {end_of_day}")
    
    logs = AttendanceLog.objects.filter(timestamp__range=(start_of_day, end_of_day)).select_related('student').order_by('-timestamp')
    print(f"Found {logs.count()} logs")
    
    return render(request, 'attendance/report.html', {
        'logs': logs,
        'date': date
    })

@login_required
def export_erp(request):
    """
    Export attendance data in multiple formats: CSV, PDF, or Excel
    """
    export_format = request.GET.get('format', 'csv').lower()
    analytics = AnalyticsService()
    
    if export_format == 'pdf':
        buffer = analytics.export_attendance_pdf()
        response = HttpResponse(buffer.read(), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="attendance_report_{timezone.now().date()}.pdf"'
        return response
    
    elif export_format == 'excel':
        buffer = analytics.export_attendance_excel()
        response = HttpResponse(
            buffer.read(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = f'attachment; filename="attendance_report_{timezone.now().date()}.xlsx"'
        return response
    
    else:  # Default to CSV
        header, rows = analytics.export_attendance_csv()
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="attendance_erp_{timezone.now().date()}.csv"'
        
        import csv
        writer = csv.writer(response)
        writer.writerow(header)
        for row in rows:
            writer.writerow(row)
            
        return response

@login_required
def student_detail(request, student_id):
    student = Student.objects.get(id=student_id)
    
    # Calculate Monthly Stats with Percentages
    from django.db.models.functions import TruncMonth
    from django.db.models import Count
    
    # Get all sessions grouped by month
    monthly_sessions = ClassSession.objects.annotate(month=TruncMonth('start_time'))\
        .values('month')\
        .annotate(total=Count('id'))\
        .order_by('month')
    
    # Get present logs grouped by month
    monthly_present = AttendanceLog.objects.filter(student=student, status='PRESENT')\
        .annotate(month=TruncMonth('timestamp'))\
        .values('month')\
        .annotate(count=Count('id'))\
        .order_by('month')
    
    # Create a dictionary for easy lookup
    present_dict = {entry['month']: entry['count'] for entry in monthly_present if entry['month']}
    sessions_dict = {entry['month']: entry['total'] for entry in monthly_sessions if entry['month']}
    
    labels = []
    data = []
    
    # Calculate percentage for each month
    for month in sessions_dict.keys():
        attended = present_dict.get(month, 0)
        total = sessions_dict.get(month, 0)
        percentage = (attended / total * 100) if total > 0 else 0
        
        labels.append(month.strftime("%B %Y"))
        data.append(round(percentage, 1))
    
    # Calculate overall statistics
    total_sessions = ClassSession.objects.count()
    attended_sessions = AttendanceLog.objects.filter(student=student, status='PRESENT').count()
    overall_percentage = (attended_sessions / total_sessions * 100) if total_sessions > 0 else 0
        
    context = {
        'student': student,
        'recent_logs': AttendanceLog.objects.filter(student=student).order_by('-timestamp')[:10],
        'chart_labels': labels,
        'chart_data': data,
        'total_sessions': total_sessions,
        'attended_sessions': attended_sessions,
        'overall_percentage': round(overall_percentage, 1)
    }
    return render(request, 'attendance/student_detail.html', context)

@login_required
def student_dashboard(request):
    if request.user.role != 'STUDENT':
        return redirect('dashboard')
    
    try:
        student = request.user.student
    except Exception:
        return HttpResponse("No student profile found for this account. Please contact admin.", status=403)

    return student_detail(request, student.id)

@login_required
def liveness_demo(request):
    """
    Liveness detection demo page
    """
    return render(request, 'attendance/liveness_demo.html')

