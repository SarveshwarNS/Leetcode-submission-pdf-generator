# LeetCode Revision PDF Exporter

Lightweight, pure-Python CLI tool that compiles your accepted LeetCode solutions and problem descriptions into a clean, syntax-highlighted revision PDF.

## Features
- **Incremental Sync:** Tracks already-exported problems in `exported_state.json` so subsequent runs process only newly solved problems.
- **Difficulty Filtering:** Filter with `--difficulty <all|easy|medium|hard>`. Specific difficulties export to `leetcode_revision_<difficulty>.pdf` (e.g., `leetcode_revision_easy.pdf`), while `all` writes to `leetcode_revision.pdf`.
- **Syntax-Highlighted PDFs & Navigation:** Strips HTML cleanly with BeautifulSoup, highlights code with Pygments + `fpdf2`, keeps short solutions together across page breaks, and adds PDF sidebar outline bookmarks for every problem.
- **Batch Mode:** Pass `--output-mode batch` to write dated snapshots (`revision_YYYYMMDD.pdf`).

## Setup (Windows, Linux, macOS)

```bash
git clone https://github.com/SarveshwarNS/Leetcode-submission-pdf-generator.git
cd Leetcode-submission-pdf-generator
python -m venv .venv
```

Activate the virtual environment and install dependencies:

- **Windows (PowerShell):**
  ```powershell
  .\.venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  ```
- **Linux / macOS:**
  ```bash
  source .venv/bin/activate
  pip install -r requirements.txt
  ```

## Usage

1. **Export your submissions from LeetCode:**
   - Log in to [leetcode.com](https://leetcode.com) in your browser and open **DevTools Console** (`F12` -> Console).
   - Copy the contents of [`export_leetcode.js`](export_leetcode.js), paste it into the console, and press **Enter** to download `submissions_dump.json`.
2. **Place the export file:**
   - Move `submissions_dump.json` into the `raw_exports/` directory (`raw_exports/submissions_dump.json`).
3. **Generate your revision PDF:**
   ```bash
   python main.py --difficulty all
   ```
   Optional flags:
   - `--difficulty {all,easy,medium,hard}` (default: `all`)
   - `--output-mode {append,batch}` (default: `append`)
