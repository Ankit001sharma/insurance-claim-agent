# Insurance Claim Agent

Multi-agent system that fights rejected Indian health insurance claims. See CLAUDE.md for rules
and PROGRESS.md for status.

## First-time setup (Windows)
1. Install Python 3.12, Git, and Docker Desktop.
2. In this folder:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```
3. Put your Gemini API key in `.env` (free from https://aistudio.google.com/apikey).
4. Check everything: `python scripts/check_setup.py`
5. Database (needed from week 2): `docker compose up -d`
