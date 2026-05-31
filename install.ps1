# Create virtual environment
python -m venv venv

# Activate it
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

Write-Host "`n✅ Setup complete! Now fill in your API keys in the .env file, then run: python agent.py dev"
