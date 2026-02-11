
import csv
import io
from django.db.models import Count, Q
from django.utils import timezone
from attendance.models import AttendanceLog, ClassSession
from students.models import Student
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

class AnalyticsService:
    def __init__(self):
        self.TOTAL_SEMESTER_SESSIONS = 50 # Assumption for predictive analysis

    def get_attendance_shortage_prediction(self):
        """
        Identify students who are at risk of falling below 75% attendance.
        """
        students = Student.objects.all()
        completed_sessions = ClassSession.objects.count()
        remaining_sessions = max(0, self.TOTAL_SEMESTER_SESSIONS - completed_sessions)
        
        at_risk_students = []
        
        for student in students:
            attended_count = AttendanceLog.objects.filter(student=student, status='PRESENT').count()
            current_percentage = (attended_count / completed_sessions * 100) if completed_sessions > 0 else 0
            
            # Predict max possible percentage
            max_possible_attendance = attended_count + remaining_sessions
            max_possible_percentage = (max_possible_attendance / self.TOTAL_SEMESTER_SESSIONS * 100)
            
            if max_possible_percentage < 75:
                status = "CRITICAL" # Even if they attend all, they will fail
            elif current_percentage < 75:
                status = "WARNING" # Currently low, but recoverable
            else:
                status = "SAFE"

            if status != "SAFE":
                at_risk_students.append({
                    'student': {
                        'name': f"{student.first_name} {student.last_name}",
                        'id': student.id,
                        'roll': student.roll_number
                    },
                    'attended': attended_count,
                    'current_pct': round(current_percentage, 1),
                    'max_possible_pct': round(max_possible_percentage, 1),
                    'status': status
                })
                
        return at_risk_students

    def export_attendance_csv(self):
        """
        Generate CSV content for ERP Integration.
        """
        logs = AttendanceLog.objects.select_related('student', 'session').all().order_by('-timestamp')
        
        # In a real scenario, this would rely on the `csv` module writing to a buffer or response
        header = ['Student ID', 'Name', 'Roll Number', 'Session', 'Date', 'Time', 'Status']
        rows = []
        for log in logs:
            rows.append([
                log.student.id,
                f"{log.student.first_name} {log.student.last_name}",
                log.student.roll_number,
                log.session.course_name,
                log.timestamp.date(),
                log.timestamp.time(),
                log.status
            ])
        return header, rows
    
    def export_attendance_pdf(self):
        """
        Generate PDF report with attendance data and statistics.
        """
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=18)
        
        # Container for the 'Flowable' objects
        elements = []
        
        # Define styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#1a1a1a'),
            spaceAfter=30,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#2c3e50'),
            spaceAfter=12,
            spaceBefore=12,
            fontName='Helvetica-Bold'
        )
        
        # Title
        title = Paragraph("Attendance Report", title_style)
        elements.append(title)
        
        # Date and time
        date_text = Paragraph(f"Generated on: {timezone.now().strftime('%B %d, %Y at %H:%M')}", styles['Normal'])
        elements.append(date_text)
        elements.append(Spacer(1, 20))
        
        # Summary Statistics
        total_students = Student.objects.count()
        total_sessions = ClassSession.objects.count()
        total_logs = AttendanceLog.objects.filter(status='PRESENT').count()
        
        summary_heading = Paragraph("Summary Statistics", heading_style)
        elements.append(summary_heading)
        
        summary_data = [
            ['Metric', 'Value'],
            ['Total Students', str(total_students)],
            ['Total Sessions', str(total_sessions)],
            ['Total Attendance Records', str(total_logs)],
        ]
        
        summary_table = Table(summary_data, colWidths=[3*inch, 2*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        elements.append(summary_table)
        elements.append(Spacer(1, 20))
        
        # Student-wise Attendance
        students_heading = Paragraph("Student-wise Attendance Summary", heading_style)
        elements.append(students_heading)
        
        student_data = [['Roll No', 'Name', 'Classes Attended', 'Attendance %']]
        
        for student in Student.objects.all():
            attended = AttendanceLog.objects.filter(student=student, status='PRESENT').count()
            percentage = (attended / total_sessions * 100) if total_sessions > 0 else 0
            student_data.append([
                student.roll_number,
                f"{student.first_name} {student.last_name}",
                str(attended),
                f"{percentage:.1f}%"
            ])
        
        student_table = Table(student_data, colWidths=[1.2*inch, 2.5*inch, 1.5*inch, 1.3*inch])
        student_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2ecc71')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
        ]))
        elements.append(student_table)
        elements.append(Spacer(1, 20))
        
        # Defaulters Section
        defaulters_heading = Paragraph("Defaulters (< 75% Attendance)", heading_style)
        elements.append(defaulters_heading)
        
        defaulter_data = [['Roll No', 'Name', 'Attendance %', 'Status']]
        has_defaulters = False
        
        for student in Student.objects.all():
            attended = AttendanceLog.objects.filter(student=student, status='PRESENT').count()
            percentage = (attended / total_sessions * 100) if total_sessions > 0 else 0
            if percentage < 75:
                has_defaulters = True
                status = "CRITICAL" if percentage < 60 else "WARNING"
                defaulter_data.append([
                    student.roll_number,
                    f"{student.first_name} {student.last_name}",
                    f"{percentage:.1f}%",
                    status
                ])
        
        if has_defaulters:
            defaulter_table = Table(defaulter_data, colWidths=[1.2*inch, 2.5*inch, 1.5*inch, 1.3*inch])
            defaulter_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e74c3c')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ffcccc')),
                ('GRID', (0, 0), (-1, -1), 1, colors.grey),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
            ]))
            elements.append(defaulter_table)
        else:
            no_defaulters = Paragraph("No defaulters found! All students have attendance ≥ 75%", styles['Normal'])
            elements.append(no_defaulters)
        
        # Build PDF
        doc.build(elements)
        buffer.seek(0)
        return buffer
    
    def export_attendance_excel(self):
        """
        Generate Excel report with attendance data in multiple sheets.
        """
        wb = Workbook()
        
        # Define styles
        header_fill = PatternFill(start_color="3498db", end_color="3498db", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF", size=12)
        center_alignment = Alignment(horizontal="center", vertical="center")
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # Sheet 1: Summary
        ws_summary = wb.active
        ws_summary.title = "Summary"
        
        ws_summary['A1'] = "Attendance Report Summary"
        ws_summary['A1'].font = Font(bold=True, size=16)
        ws_summary.merge_cells('A1:B1')
        
        ws_summary['A3'] = "Generated On:"
        ws_summary['B3'] = timezone.now().strftime('%B %d, %Y at %H:%M')
        
        ws_summary['A5'] = "Metric"
        ws_summary['B5'] = "Value"
        ws_summary['A5'].fill = header_fill
        ws_summary['B5'].fill = header_fill
        ws_summary['A5'].font = header_font
        ws_summary['B5'].font = header_font
        
        total_students = Student.objects.count()
        total_sessions = ClassSession.objects.count()
        total_logs = AttendanceLog.objects.filter(status='PRESENT').count()
        
        summary_data = [
            ["Total Students", total_students],
            ["Total Sessions", total_sessions],
            ["Total Attendance Records", total_logs],
        ]
        
        for idx, row in enumerate(summary_data, start=6):
            ws_summary[f'A{idx}'] = row[0]
            ws_summary[f'B{idx}'] = row[1]
            ws_summary[f'A{idx}'].border = border
            ws_summary[f'B{idx}'].border = border
        
        # Adjust column widths
        ws_summary.column_dimensions['A'].width = 30
        ws_summary.column_dimensions['B'].width = 20
        
        # Sheet 2: Student-wise Attendance
        ws_students = wb.create_sheet("Student Attendance")
        
        headers = ["Roll Number", "Name", "Department", "Classes Attended", "Total Sessions", "Attendance %"]
        ws_students.append(headers)
        
        for cell in ws_students[1]:
            cell.fill = PatternFill(start_color="2ecc71", end_color="2ecc71", fill_type="solid")
            cell.font = header_font
            cell.alignment = center_alignment
            cell.border = border
        
        for student in Student.objects.all():
            attended = AttendanceLog.objects.filter(student=student, status='PRESENT').count()
            percentage = (attended / total_sessions * 100) if total_sessions > 0 else 0
            
            row = [
                student.roll_number,
                f"{student.first_name} {student.last_name}",
                student.department,
                attended,
                total_sessions,
                f"{percentage:.1f}%"
            ]
            ws_students.append(row)
        
        # Style data rows
        for row in ws_students.iter_rows(min_row=2, max_row=ws_students.max_row, min_col=1, max_col=6):
            for cell in row:
                cell.border = border
                cell.alignment = center_alignment
        
        # Adjust column widths
        for col in range(1, 7):
            ws_students.column_dimensions[get_column_letter(col)].width = 20
        
        # Sheet 3: Defaulters
        ws_defaulters = wb.create_sheet("Defaulters")
        
        defaulter_headers = ["Roll Number", "Name", "Classes Attended", "Attendance %", "Status"]
        ws_defaulters.append(defaulter_headers)
        
        for cell in ws_defaulters[1]:
            cell.fill = PatternFill(start_color="e74c3c", end_color="e74c3c", fill_type="solid")
            cell.font = header_font
            cell.alignment = center_alignment
            cell.border = border
        
        for student in Student.objects.all():
            attended = AttendanceLog.objects.filter(student=student, status='PRESENT').count()
            percentage = (attended / total_sessions * 100) if total_sessions > 0 else 0
            
            if percentage < 75:
                status = "CRITICAL" if percentage < 60 else "WARNING"
                row = [
                    student.roll_number,
                    f"{student.first_name} {student.last_name}",
                    attended,
                    f"{percentage:.1f}%",
                    status
                ]
                ws_defaulters.append(row)
        
        # Style defaulter rows
        for row in ws_defaulters.iter_rows(min_row=2, max_row=ws_defaulters.max_row, min_col=1, max_col=5):
            for cell in row:
                cell.border = border
                cell.alignment = center_alignment
                # Highlight critical cases
                if cell.column == 5 and cell.value == "CRITICAL":
                    cell.fill = PatternFill(start_color="ffcccc", end_color="ffcccc", fill_type="solid")
        
        # Adjust column widths
        for col in range(1, 6):
            ws_defaulters.column_dimensions[get_column_letter(col)].width = 20
        
        # Sheet 4: Detailed Logs
        ws_logs = wb.create_sheet("Detailed Logs")
        
        log_headers = ["Student ID", "Name", "Roll Number", "Session", "Date", "Time", "Status"]
        ws_logs.append(log_headers)
        
        for cell in ws_logs[1]:
            cell.fill = PatternFill(start_color="9b59b6", end_color="9b59b6", fill_type="solid")
            cell.font = header_font
            cell.alignment = center_alignment
            cell.border = border
        
        logs = AttendanceLog.objects.select_related('student', 'session').all().order_by('-timestamp')[:500]  # Limit to recent 500
        
        for log in logs:
            row = [
                log.student.id,
                f"{log.student.first_name} {log.student.last_name}",
                log.student.roll_number,
                log.session.course_name,
                log.timestamp.date().strftime('%Y-%m-%d'),
                log.timestamp.time().strftime('%H:%M:%S'),
                log.status
            ]
            ws_logs.append(row)
        
        # Style log rows
        for row in ws_logs.iter_rows(min_row=2, max_row=ws_logs.max_row, min_col=1, max_col=7):
            for cell in row:
                cell.border = border
                cell.alignment = center_alignment
        
        # Adjust column widths
        for col in range(1, 8):
            ws_logs.column_dimensions[get_column_letter(col)].width = 18
        
        # Save to buffer
        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        return buffer
    
    def get_dashboard_charts(self):
        """
        Get data for charts.
        """
        # 1. Daily Attendance Trend (Last 7 days)
        from datetime import timedelta
        today = timezone.now().date()
        last_7_days = [today - timedelta(days=i) for i in range(6, -1, -1)]
        
        labels = []
        present_data = []
        
        for date in last_7_days:
            # This is rough if there are multiple sessions per day, we sum them or average?
            # Let's count unique students present per day
            count = AttendanceLog.objects.filter(
                timestamp__date=date, 
                status='PRESENT'
            ).values('student').distinct().count()
            
            labels.append(date.strftime("%a"))
            present_data.append(count)
            
        return {
            'daily_trend': {
                'labels': labels,
                'data': present_data
            }
        }
