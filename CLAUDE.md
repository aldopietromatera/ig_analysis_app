# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A single-file Streamlit app ([app.py](app.py)) that takes an Instagram data export (ZIP, JSON format) and lists the accounts you follow that don't follow you back. It can also diff the result against a previously downloaded CSV to show newly detected non-followers.

## Commands

Dependencies are managed with `uv` (Python 3.12, see `.python-version`); `uv.lock` is committed.

```bash
uv sync                      # create/update .venv from pyproject.toml + uv.lock
uv run streamlit run app.py  # run the app (default http://localhost:8501)
```

There is no test suite, linter, or formatter configured, and `README.md` is empty.

## Architecture

All logic lives in the top-level script of `app.py`. Streamlit re-executes the whole script on every widget interaction, and the flow is gated with `st.stop()` and `if` blocks:

1. Consent checkbox. `st.stop()` until it is ticked.
2. ZIP uploader. Shows export instructions until a file is uploaded.
3. `load_export()` reads the ZIP in memory (nothing is written to disk). It matches these paths from Instagram's JSON export layout by regex:
   - `connections/followers_and_following/followers_N.json` (all parts, since big accounts are split into several files): the username is `string_list_data[0].value`.
   - `connections/followers_and_following/following.json`: the username is `relationships_following[*].title`.
   - A bad ZIP or missing files gives the "make sure the ZIP file you uploaded is correct" error.
   - If the oldest follower is more than 90 days newer than the oldest followed account, the app warns that the export probably isn't "All time". Instagram truncates `followers_*.json` to the chosen date range, which makes the result wrong.
4. Result = `set(following) - set(followers)`, sorted into a DataFrame, shown with a CSV download button. The CSV has a single `username` column and a timestamped filename.
5. Optional comparison. A second uploader takes a previous CSV, and the app shows usernames in the current list that are absent from it. This relies on the CSV `username` column.
6. `st.cache_*.clear()` runs at the end of the script.

## Things to know when changing it

- The UI promises that user data is deleted after the analysis. This holds because uploaded data is only read in memory. Don't add code paths that write uploaded data to disk without cleaning them up.
- The Instagram export schema is the main fragility. Parsing is hard-coded to the paths and keys above, in `load_export()`. If Instagram changes its layout, the "make sure the ZIP file you uploaded is correct" error is the symptom.
- The in-app export instructions (the `st.info` text) must keep telling users to pick the "All time" date range and the JSON format.
- `.streamlit/config.toml` disables Streamlit usage stats (`gatherUsageStats = false`). Keep that when editing the config.
