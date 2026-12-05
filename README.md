
## Architecture & Execution Flow

VoiceGuard follows a modular architecture in which the Flask application handles incoming requests, the audit engine analyses conversation transcripts, and SQLite stores the audit results.

### System Architecture

```mermaid
flowchart TD
    A[User] --> B[Flask Web Interface]
    B --> C[Transcript / CSV Input]
    C --> D[Transcript Processing]
    D --> E[Audit Engine]
    E --> F[Violation Detection Modules]
    F --> G[Severity Classification]
    G --> H[Risk Scoring]
    H --> I[SQLite Database]
    I --> J[Audit Results]
    J --> K[Dashboard / History / Reports]
```

### Execution Flow

1. **Input:** The user submits a conversation transcript or supported CSV data.
2. **Request Handling:** Flask receives the request and forwards the input for processing.
3. **Transcript Processing:** The transcript is parsed to identify user and agent messages.
4. **Safety Analysis:** The audit engine runs the available detection modules.
5. **Finding Classification:** Detected issues are assigned categories and severity levels.
6. **Risk Calculation:** The system calculates an overall risk score.
7. **Persistence:** Audit results are stored in SQLite.
8. **Output:** Results, explanations and risk levels are displayed through the web interface.

## Running the Project

### Prerequisites

- Python 3.11 or later
- Git

### Setup

Clone the repository:

```bash
git clone https://github.com/Anjanilasya/voiceguard-yubi-challenge
cd voiceguard-yubi-challenge
```

Create and activate a virtual environment:

```bash
python -m venv venv
```

For Git Bash on Windows:

```bash
source venv/Scripts/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### Start the Application

```bash
python run.py
```

Open:

```text
http://127.0.0.1:5000
```

### Run Automated Tests

```bash
pytest
```

### Run Performance Benchmark

```bash
python scripts/benchmark.py
```

Benchmark results are saved in `benchmark_results.json`.


