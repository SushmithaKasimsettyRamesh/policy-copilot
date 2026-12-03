#!/usr/bin/env bash
# 5-minute demo path (offline mode).
set -e
python data_gen/make_corpus.py
python data_gen/make_golden.py
python data_gen/make_10k.py
python -m pytest tests/ -q
python -m eval.run_eval
python -m eval.generation_eval
python -m eval.topk_sweep
echo "Now: uvicorn app.api:app --reload   and   streamlit run ui/streamlit_app.py"
