from django.db import models
from django.conf import settings
from students.models import Student

class ClassSession(models.Model):
    faculty = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    course_name = models.CharField(max_length=100)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.course_name} - {self.start_time.date()}"

class AttendanceLog(models.Model):
    STATUS_CHOICES = (
        ('PRESENT', 'Present'),
        ('LATE', 'Late'),
        ('ABSENT', 'Absent'), # Maybe calculated, but good to store manual overrides
        ('EARLY_EXIT', 'Early Exit'),
    )

    session = models.ForeignKey(ClassSession, on_delete=models.CASCADE, related_name='logs')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attendance_logs')
    timestamp = models.DateTimeField(auto_now_add=True) # First seen time
    last_seen = models.DateTimeField(auto_now=True) # Updated continuously
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PRESENT')
    confidence_score = models.FloatField(default=0.0)

    class Meta:
        unique_together = ('session', 'student') # One record per student per session (updated via last_seen)

    def __str__(self):
        return f"{self.student} - {self.status}"
