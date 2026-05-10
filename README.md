![Coworker logo](assets/coworkers-logo.png)

# Coworker Skill Ecosystem

A high-rigor, distributed Agent Mesh ecosystem designed to turn your AI agents into a unified "Technical Brain" across multiple repositories.

## 🚀 Core Value
Coworker Skill provides the infrastructure for agents to share **Technical Memory** (Consensus), enforce **Engineering Standards**, and coordinate across complex project boundaries using multiple AI providers (Gemini, Codex, Ollama, Opencode).

## 🛠 Features
- **Federated Ledger**: A Merkle-DAG based decision log that syncs across repositories, ensuring a tamper-proof "Ground Truth."
- **Integrity Sentinel**: Runtime enforcement that prevents agents from bypassing the vault or skipping the "Search First" rule.
- **Universal Portability**: Natively compatible with Mac, Linux, and Windows.
- **Industrial Hardening**: Event-driven polling, smart context truncation, and XML generation gates.
- **Ultra-Easy Mode**: A zero-config, stateless command line for immediate interaction.

## ⚡ Quick Start (Natural Language Setup)

The most frictionless way to get started is to simply tell your agent to initialize the vault for you. Paste this into your chat:

> **"Please initialize the Coworker vault in this project. Use the existing `coworker_lib.py` in the `skills/coworker-main/scripts/` directory to run the `ensure_cowork_init()` function. Once initialized, start the background worker using `coworker-worker.py start`. Finally, use the `coworker-config` skill to help me set up our project models."**

This will create the `.cowork/` infrastructure, generate a unique repository identity, start the background auditor, and guide you through an interactive model setup.

---

### Optional: Universal Command Installers
If you prefer a global `coworker` command and a standard installation into your agent's global skills directory, you can use these optional installers:
- **Mac/Linux/Bash**: `bash install.sh`
- **Windows PowerShell**: `.\install.ps1`

---

## 💬 Natural Language Prompts

You can trigger high-rigor workflows by simply talking to your agent. Here are some examples of how to use the ecosystem in your daily chat:

**Feature Implementation**
"I need to add a new module for user analytics. Please use the coworker-task skill to generate the code and provide a full verification transcript to confirm the logic is sound."

**Technical Discovery**
"I'm planning a major architectural change. Could you run a coworker-brainstorm with Goose and Codex to compare a few different approaches and give me a synthesized design document?"

**Team Consensus**
"We need to settle on a database schema for the new service. Use coworker-vote to get a weighted decision from Gemini and Ollama so we have a formal consensus in the ledger."

**Knowledge Sharing**
"I want to incorporate the lessons learned from our other projects. Please use coworker-sync to pull the latest technical memory from our shared standards repository on GitHub."

**Project Health**
"It feels like we're losing focus on the core requirements. Can you use coworker-vision-check to audit the current state of the repo against our primary vision and identify any scope creep?"

**Bug Investigation**
"This integration error is driving me crazy. Use coworker-grillme to deeply interrogate the codebase, find the root cause, and ask me only the most critical clarifying questions."

**Quick Analysis**
"I just joined this project and need a high-level overview. Use the universal coworker command to summarize the main components and recent activity for me."

---

## 📂 Included Skills
...
| Skill | Function |
| :--- | :--- |
| **coworker-ask** | Targeted analysis of specific files. |
| **coworker-task** | High-rigor code generation with mandatory verification transcripts. |
| **coworker-brainstorm** | Parallel exploration of multiple technical approaches. |
| **coworker-vote** | Multi-agent weighted consensus gathering. |
| **coworker-sync** | Cross-repository consensus synchronization. |
| **coworker-vision-check** | Automated project health audit against `VISION.md`. |
| **coworker-grillme** | Deep feature interrogation and question tree preparation. |
| **coworker-iterate** | Sequential refinement loops until convergence. |
| **coworker-meeting** | Multi-agent dialogue and structured debate. |
| **coworker-search** | FTS5-powered technical memory retrieval. |

## ⚡ Ultra-Easy Mode (Frictionless)
For quick interactions without the vault infrastructure, use the universal `coworker` command:
```bash
coworker "summarize this repository"
coworker "write a test for src/auth.py" --context src/auth.py
```
*Zero setup. Zero ledger. Pure speed.*

## ⚙️ Setup Instructions

### 1. The "Drop" Release
Copy the contents of the `DROP_TO_SKILLS_FOLDER/` directory into your global agent skills folder (e.g., `~/.gemini/skills/` or `~/.agent/skills/`).

### 2. Configure Providers
Ensure at least one AI backend is installed and available on your `%PATH%`:
- **Gemini**: `npm install -g @google/gemini-cli`
- **Ollama**: Download from https://ollama.com
- **Opencode**: `brew install opencode-go/tap/opencode`
- **Codex**: `npm install -g @openai/codex-cli`

### 3. Initialize a Vault
In any project repository, run:
```bash
python3 scripts/coworker-worker.py start
```
This creates the `.cowork/` directory and starts the background auditor.

### 4. Enforce the Mesh
Copy the template from `AGENTS-coworker.md` into your project's root `AGENTS.md`. This instructs your primary agent to use the high-rigor coworker flows.

## 🛤 Next Steps
- **Semantic Memory**: Integration of FastEmbed for high-precision vector search.
- **Federated Swarms**: Multi-machine coordination via SSH/mTLS.
- **Autonomous Retrospectives**: Self-learning loops that refine agent behavior based on past failures.

---
*Built for industrial-grade agent orchestration.*
