@echo off
echo Setting up Export Software Suite Backend...

echo Creating Python virtual environment...
python -m venv venv

echo Activating virtual environment...
call venv\Scripts\activate

echo Installing Python dependencies...
cd backend
pip install -r requirements.txt

echo Backend setup complete!
echo To activate the virtual environment, run: venv\Scripts\activate
echo To start the backend server, run: python backend/main.py