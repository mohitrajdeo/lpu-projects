# Launch Mohit's AIOps React + FastAPI Microservice on Port 5001
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host " STARTING AIOPS CLOUD INTELLIGENCE GROUP MICROSERVICE (v2.0)" -ForegroundColor Green
Write-Host " Team: Mohit Raj Deo (12323329 | 62), Akash Choudhary (12301625 | 11), Saif Siddique (12308813 | 44)" -ForegroundColor Yellow
Write-Host " UI & API URL: http://localhost:5001" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan

python "$PSScriptRoot\src\service.py"

