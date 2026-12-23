# Installation & Local Execution Guide — AI Negotiation Coach

## Prerequisites
- **Python 3.10+** (tested locally on Python 3.14)
- **Git** (optional, for cloning/updates)
- A **Google AI Studio Gemini API key** *(optional — Offline Demo Mode works without one)*

## 1. Clone the Repository
```powershell
git clone https://github.com/vamshikatta2004/python_project.git
cd python_project
```

## 2. Create & Activate a Virtual Environment (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

## 3. Install Dependencies
```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 4. Configure Environment Variables (Optional for Live Gemini AI)
Copy the template file:
```powershell
Copy-Item .env.example .env
```
Edit `.env` locally (never commit it to Git):
```ini
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
DEMO_MODE=false
AI_MODE=live
GEMINI_TIMEOUT_SECONDS=25
GEMINI_MAX_CALLS_PER_SESSION=60
```
Leave `GEMINI_API_KEY` blank (or set `AI_MODE=demo`) to run in **Offline Demo Mode**.

## 5. Run the Application Locally
```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501
```
Open **`http://localhost:8501`** in your browser.

## 6. Run Automated Tests
```powershell
.\.venv\Scripts\python.exe -m compileall -q app.py config.py database modules pages utils tests
.\.venv\Scripts\python.exe -m pytest tests\test_mvp.py -v
```
