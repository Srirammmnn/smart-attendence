import os
import django
import sys
from django.utils import timezone

sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_attendance.settings')
django.setup()

from attendance.models import ClassSession, AttendanceLog
from students.models import Student

def debug_db():
    print(f"Timezone Now: {timezone.now()}")
    print(f"Local Time: {timezone.localtime(timezone.now())}")
    
    print("\n--- ACTIVE SESSIONS ---")
    active_sessions = ClassSession.objects.filter(is_active=True)
    if not active_sessions.exists():
        print("No active sessions found.")
    for s in active_sessions:
        print(f"Session: {s.course_name}")
        print(f"  Start: {s.start_time} (Local: {timezone.localtime(s.start_time)})")
        print(f"  End:   {s.end_time} (Local: {timezone.localtime(s.end_time)})")
        # Check query logic manually
        now = timezone.now()
        is_current = s.start_time <= now <= s.end_time
        print(f"  Time Match: {is_current}")

    print("\n--- ATTENDANCE LOGS (Last 5) ---")
    logs = AttendanceLog.objects.all().order_by('-timestamp')[:5]
    if not logs.exists():
        print("No attendance logs found.")
    for log in logs:
        print(f"Log: {log.student.first_name} - {log.status}")
        print(f"  Timestamp: {log.timestamp} (Local: {timezone.localtime(log.timestamp)})")
        print(f"  Date: {log.timestamp.date()} | Local Date: {timezone.localtime(log.timestamp).date()}")

if __name__ == "__main__":
    debug_db()
