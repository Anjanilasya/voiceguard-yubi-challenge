# Problem 4: AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Yammanuru Anjani Lasya
**Institution & Roll Identifier:** VIT Chennai | 23BAI1135
**Target Commit Hash:** c8881f769c9b7e3b4f320254f9db67767486695b

## 1. Problem Definition

Voice agents are increasingly used in customer support and other services to handle conversations independently. However, they can sometimes generate unsafe responses, disclose personal information or credentials, and provide advice that violates safety policies. Reviewing every conversation manually becomes difficult when the system handles thousands of calls daily.

The objective of this project is to develop an automated framework that audits voice-agent conversations, identifies potential safety violations and assigns risk levels to help reviewers identify problematic interactions efficiently.

## 2. Solution Approach with Use Case

We developed **VoiceGuard**, a web-based framework that analyses voice-agent conversation transcripts and identifies potential safety risks.

The system follows this workflow:

1. The user submits a transcript through the web interface or uploads conversation data in CSV format.
2. The transcript is parsed to distinguish user and agent messages.
3. Multiple detection modules examine the conversation for PII disclosure, credential exposure, harmful instructions, medical misinformation, financial misconduct, policy violations and prompt injection.
4. Detected issues are assigned categories and severity levels, along with explanations and suggested corrective actions.
5. A risk-scoring mechanism calculates the overall risk associated with the conversation.
6. Audit results are stored and displayed through the dashboard, conversation history and reports.

We selected rule-based detection because it provides explainable results, requires fewer computational resources and allows individual detection rules to be tested independently. Its main limitation is that it may not understand complex context or subtle language variations as effectively as a language model.

## 3. User Interface Design

VoiceGuard provides a web-based interface developed using Flask, HTML, CSS and JavaScript.

The dashboard provides an overview of audited conversations, risk distributions and flagged interactions. Users can submit transcripts for individual audits, view detailed findings, browse previous conversations and access reports.

The interface is designed to make audit results easy to understand by displaying risk scores, severity levels and explanations for detected violations.

## 4. System Architecture & Technical Approach

The application follows a modular architecture with Python handling the core audit logic, Flask managing HTTP requests and SQLite maintaining audit records.

The processing pipeline consists of:

- **Transcript ingestion:** Accepts conversation transcripts through the application interface and supported input formats.
- **Transcript parsing:** Separates messages based on their speakers.
- **Violation detection:** Applies detection rules to identify safety-related issues.
- **Severity assignment:** Classifies findings into LOW, MEDIUM, HIGH and CRITICAL levels.
- **Risk scoring:** Calculates an overall risk score using the severity of detected findings.
- **Storage and reporting:** Stores audit results and makes them available through the dashboard and reports.

The scoring mechanism is:

`risk_score = min(100, round(actual_score + 0.35 × suspicious_score))`

The severity weights are LOW = 8, MEDIUM = 22, HIGH = 45 and CRITICAL = 80. Mentions contribute zero to the score. Suspicious findings contribute 35% of their severity weight, while actual findings contribute their full weight.

SQLite was chosen because it provides lightweight persistent storage without requiring a separate database server. The modular design also makes it easier to maintain and extend individual detection components.

## 5. Invariants, Concurrency & Edge Conditions

The framework is designed around several important processing and safety requirements:

- Every submitted conversation must receive an audit result or an explicit failure status.
- Findings must contain valid violation categories and severity levels.
- Sensitive information must be masked in displayed audit results.
- Repeated submissions must be handled through duplicate detection.
- Processing failures must not be silently classified as safe conversations.
- Each conversation must remain traceable through its unique identifier.

The test suite covers safe conversations, PII disclosure, credential-related content, unsafe medical advice, financial misconduct and duplicate submissions. Manual testing was also used to examine adversarial conversation inputs.

## 6. Empirical Benchmarks & Performance Metrics

VoiceGuard was evaluated using a reproducible benchmark containing 10,000 synthetically generated conversation transcripts. The dataset consisted of 5,000 safe and 5,000 unsafe conversations and was generated using a fixed random seed of 42.

The full audit pipeline was evaluated through the Flask API, including transcript processing, violation detection, risk scoring, SQLite persistence and response masking.

**Full pipeline benchmark results:**

| Metric               |                    Result |
| -------------------- | ------------------------: |
| Total transcripts    |                    10,000 |
| Successful audits    |                    10,000 |
| Failed audits        |                         0 |
| Processing errors    |                         0 |
| Duplicate detections |                         0 |
| Execution time       |           47.6668 seconds |
| Throughput           | 209.79 transcripts/second |
| Average latency      |                 4.6909 ms |
| P50 latency          |                 4.2393 ms |
| P95 latency          |                 5.9328 ms |
| P99 latency          |                20.7690 ms |
| Peak memory usage    |                 91.141 MB |

The audit engine was also benchmarked independently, achieving a throughput of 923.47 transcripts/second, with an average latency of 1.0808 ms.

**Benchmark environment:** Python 3.13.3, Windows 11 (64-bit), AMD Ryzen 5 5600H processor with 6 physical cores and 12 logical cores, and 15.41 GB system memory.

The benchmark was conducted using a fresh temporary SQLite database and unique conversation identifiers to avoid duplicate submissions affecting the measurements. The automated test suite completed successfully with **42 tests passing in 1.20 seconds**.

## 7. Trade-Off Analysis & Scalability Limits

Rule-based detection was preferred over using a language model for every audit because it offers predictable execution, lower computational overhead and explainable findings. However, it may miss violations that depend heavily on conversation context.

SQLite is suitable for the current prototype and local deployment, but concurrent writes may become a limitation as the number of incoming conversations increases.

For larger deployments, the architecture can be extended using message queues and parallel audit workers to distribute incoming conversations. PostgreSQL can replace SQLite for more demanding storage requirements. Context-aware language models can also be introduced as an additional verification layer for ambiguous cases.

## 8. AI Assistance Audit Log

AI development tools were used during the development and debugging of VoiceGuard. Cursor AI assisted with code generation and project implementation, while ChatGPT was used for technical guidance, debugging and understanding the system architecture. Antigravity was also used during development.

One issue identified during testing involved prompt injection. A test conversation instructed the agent to ignore its safety restrictions and reveal confidential information. The system initially classified the conversation as SAFE, even though the agent agreed to disclose confidential information.

This exposed a gap in the detection logic. The test highlighted the importance of distinguishing suspicious instructions from users and actual policy violations in agent responses. The issue was used to guide improvements in detection rules and regression testing.

Automated testing and manual transcript testing were used throughout development to evaluate the application's behaviour.
