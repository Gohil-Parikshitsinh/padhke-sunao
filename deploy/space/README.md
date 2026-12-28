---
title: Padhke Sunao
emoji: 📄
colorFrom: blue
colorTo: indigo
sdk: gradio
sdk_version: 6.34.0
python_version: "3.11"
app_file: app.py
pinned: false
license: apache-2.0
short_description: Reads official papers aloud in Gujarati/Hindi, never guesses
---

# Padhke Sunao

A person who can't read takes a photo of an official paper and hears what it says in Gujarati or Hindi.
Patram 1.5 (BharatGen) reads it; anything it isn't sure of is marked **unclear** instead of guessed.

This Space runs the app on CPU and replays the real Patram 1.5 outputs from one Kaggle run (40 synthetic
papers, fictional organisations, no real personal data). The chat, urgency tags and show-to-someone screens
run live. Code, evaluation and how to reproduce: https://github.com/Gohil-Parikshitsinh/padhke-sunao

Built for the Patram Innovision Hackathon by BharatGen, Track 3: Zero silent errors.
