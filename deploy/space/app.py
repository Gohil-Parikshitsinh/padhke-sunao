"""Hugging Face Space entry point: the Padhke Sunao demo app on CPU, replaying the real Patram 1.5 results
saved from one Kaggle run (data/kaggle_results). Chat questions, urgency and show-to-someone run live here.
Agent access: the MCP server is on at /gradio_api/mcp/ (read_document needs a GPU and returns an error here)."""
import os

os.environ.setdefault("GRADIO_SERVER_NAME", "0.0.0.0")

from app.demo import main

main(["--results", "data/kaggle_results", "--mcp"])
