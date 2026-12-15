# Insurance Claim Agent

AI agents that investigate rejected Indian health insurance claims ("hospitalisation not required"),
decide whether to contest, and back every argument with a quote from the policy, the regulations or
the case records. See CLAUDE.md for the rules and PROGRESS.md for status and results.

## First-time setup (Windows)
1. Install Python 3.12 (3.14 works) and Git.
2. In this folder:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```
3. Put your Gemini API key in `.env` (free from https://aistudio.google.com/apikey).
4. Build the search index (not stored in git):
   ```
   python scripts\ingest.py         # PDFs -> citable sections (seconds)
   python scripts\build_index.py    # meaning-search index (about 8 minutes on the free tier)
   ```
5. Check everything: `python scripts\check_setup.py`

## Everyday commands
```
python -m pytest tests evals -q                                    # all tests
python -m evals.run_eval --system single_agent --limit 3           # try the agent on 3 cases
python -m evals.run_eval --system single_agent                     # dev set (2010 Ombudsman awards)
python -m evals.run_eval --system single_agent --set heldout       # held-out set (court judgments)
python -m evals.run_eval --system single_agent --resume            # continue a stopped run
```
Reports are saved in `evals\runs\`.

## Layout
- `backend/` the application: document reading, search, agents, rules worked out by code, shared vocabulary
- `evals/` test cases loader, scorer and runner
- `data/` source PDFs, test cases (`cases/` dev, `heldout_cases/` held-out), search index (`processed/`)
- `tests/` automated tests
