# Export Features - Quick Reference Guide

## 📊 Available Export Formats

### 1. CSV Format (ERP Integration)
**Best for:** Importing into other systems, spreadsheet analysis

**URL:** `http://localhost:8000/export_erp/?format=csv`

**Contents:**
- Student ID
- Full Name
- Roll Number
- Session Name
- Date
- Time
- Status (PRESENT/ABSENT/LATE)

**Use Cases:**
- Import into ERP systems
- Excel/Google Sheets analysis
- Database imports
- Automated processing

---

### 2. PDF Report (Professional Documentation)
**Best for:** Official records, printing, sharing with management

**URL:** `http://localhost:8000/export_erp/?format=pdf`

**Contents:**
1. **Title Page**
   - Report title
   - Generation timestamp

2. **Summary Statistics**
   - Total Students
   - Total Sessions
   - Total Attendance Records

3. **Student-wise Attendance**
   - Roll Number
   - Name
   - Classes Attended
   - Attendance Percentage

4. **Defaulters Section**
   - Students below 75%
   - Status (WARNING/CRITICAL)
   - Highlighted in red

**Features:**
- Professional formatting
- Color-coded tables
- Print-ready layout
- A4 page size
- Proper margins and spacing

**Use Cases:**
- Official documentation
- Management reports
- Parent-teacher meetings
- Academic records
- Printing and archiving

---

### 3. Excel Workbook (Detailed Analysis)
**Best for:** Advanced analysis, pivot tables, detailed reporting

**URL:** `http://localhost:8000/export_erp/?format=excel`

**Contents:**

#### Sheet 1: Summary
- Report metadata
- Key statistics
- Generation timestamp

#### Sheet 2: Student Attendance
- Roll Number
- Full Name
- Department
- Classes Attended
- Total Sessions
- Attendance Percentage

#### Sheet 3: Defaulters
- Students with <75% attendance
- Status classification
- Color-coded (red for critical)

#### Sheet 4: Detailed Logs
- Recent 500 attendance records
- Student ID
- Name
- Roll Number
- Session
- Date & Time
- Status

**Features:**
- Multiple worksheets
- Professional styling
- Color-coded headers
- Borders and formatting
- Ready for pivot tables
- Sortable and filterable

**Use Cases:**
- Advanced data analysis
- Pivot tables and charts
- Department-wise reports
- Trend analysis
- Custom calculations
- Data visualization

---

## 🎯 How to Access Exports

### From Dashboard
1. Navigate to the Teacher Dashboard
2. Click the "📊 Export Report" dropdown button
3. Select your desired format:
   - **CSV Format** - Quick data export
   - **PDF Report** - Professional document
   - **Excel Workbook** - Detailed analysis

### Direct URLs
You can also access exports directly:

```
# CSV Export
http://localhost:8000/export_erp/?format=csv

# PDF Export
http://localhost:8000/export_erp/?format=pdf

# Excel Export
http://localhost:8000/export_erp/?format=excel
```

---

## 💡 Tips & Best Practices

### When to Use Each Format

**Use CSV when:**
- Importing into another system
- Need simple, lightweight format
- Working with programming scripts
- Automating data processing

**Use PDF when:**
- Creating official reports
- Printing documents
- Sharing with non-technical users
- Archiving records
- Presenting to management

**Use Excel when:**
- Need advanced analysis
- Creating custom reports
- Using pivot tables
- Generating charts
- Filtering and sorting data
- Sharing with data analysts

### File Naming Convention
All exports are automatically named with the current date:
- CSV: `attendance_erp_YYYY-MM-DD.csv`
- PDF: `attendance_report_YYYY-MM-DD.pdf`
- Excel: `attendance_report_YYYY-MM-DD.xlsx`

### Data Freshness
All exports contain real-time data at the moment of generation. For the most current data, generate exports just before you need them.

---

## 🔧 Technical Details

### Dependencies
- **CSV**: Built-in Python `csv` module
- **PDF**: ReportLab library
- **Excel**: OpenPyXL library

### Performance
- **CSV**: Instant (all records)
- **PDF**: 1-2 seconds (includes formatting)
- **Excel**: 2-3 seconds (multiple sheets with styling)

### File Sizes (approximate)
- **CSV**: 1-5 KB per 100 records
- **PDF**: 50-200 KB (includes formatting)
- **Excel**: 20-100 KB (multiple sheets)

### Browser Compatibility
All export formats work with:
- Chrome/Edge
- Firefox
- Safari
- Opera

---

## 📋 Sample Use Cases

### Scenario 1: Monthly Report to Principal
**Format:** PDF
**Why:** Professional appearance, easy to print and share

### Scenario 2: ERP System Integration
**Format:** CSV
**Why:** Standard format for system imports

### Scenario 3: Department Performance Analysis
**Format:** Excel
**Why:** Need pivot tables and custom charts

### Scenario 4: Identifying At-Risk Students
**Format:** Excel (Defaulters sheet)
**Why:** Can sort, filter, and analyze patterns

### Scenario 5: Parent-Teacher Meeting
**Format:** PDF
**Why:** Professional document to share with parents

---

## 🚀 Advanced Usage

### Automating Exports
You can automate exports using scripts:

```python
import requests

# Download CSV
response = requests.get('http://localhost:8000/export_erp/?format=csv')
with open('attendance.csv', 'wb') as f:
    f.write(response.content)

# Download PDF
response = requests.get('http://localhost:8000/export_erp/?format=pdf')
with open('attendance.pdf', 'wb') as f:
    f.write(response.content)

# Download Excel
response = requests.get('http://localhost:8000/export_erp/?format=excel')
with open('attendance.xlsx', 'wb') as f:
    f.write(response.content)
```

### Scheduled Reports
Set up cron jobs (Linux/Mac) or Task Scheduler (Windows) to generate reports automatically:

```bash
# Daily report at 6 PM
0 18 * * * curl "http://localhost:8000/export_erp/?format=pdf" -o "/reports/attendance_$(date +\%Y-\%m-\%d).pdf"
```

---

## ❓ Troubleshooting

### Export Button Not Working
- Ensure you're logged in
- Check if you have teacher/admin permissions
- Verify the server is running

### Empty Reports
- Check if there are attendance records in the database
- Verify sessions have been created
- Ensure students are registered

### PDF/Excel Not Downloading
- Verify ReportLab and OpenPyXL are installed
- Check server logs for errors
- Ensure sufficient disk space

---

## 📞 Support

For issues or questions:
1. Check the main documentation: `TEACHER_DASHBOARD_FEATURES.md`
2. Review server logs for errors
3. Verify all dependencies are installed
4. Contact system administrator

---

**Last Updated:** February 2026
**Version:** 1.0
