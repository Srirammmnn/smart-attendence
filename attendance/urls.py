from django.urls import path
from . import views
from . import liveness_api

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('student_dashboard/', views.student_dashboard, name='student_dashboard'),
    path('video_feed/', views.video_feed, name='video_feed'),
    path('dashboard_stats/', views.dashboard_stats, name='dashboard_stats'),
    path('mark_attendance/', views.mark_attendance, name='mark_attendance'),
    path('student/<int:student_id>/', views.student_detail, name='student_detail'),
    path('report/', views.report, name='report'),
    path('start_session/', views.start_session, name='start_session'),
    path('end_session/', views.end_session, name='end_session'),
    path('export_erp/', views.export_erp, name='export_erp'),
    path('liveness_demo/', views.liveness_demo, name='liveness_demo'),
    
    # Liveness Detection API
    path('api/liveness/check/', liveness_api.check_liveness_api, name='liveness_check'),
    path('api/liveness/status/', liveness_api.liveness_status_api, name='liveness_status'),
    path('api/liveness/reset/', liveness_api.liveness_reset_api, name='liveness_reset'),
    path('api/liveness/challenge/', liveness_api.liveness_challenge_api, name='liveness_challenge'),
]
