# Self-Arizeing Manager (SAM) Agent

The **Self-Arizeing Manager (SAM)** is a specialized, autonomous agent part of the Rapid Agent Gmail Suite. It is responsible for multi-agent orchestration, self-healing through trace analysis, and generating high-level inbox intelligence.

## 🚀 Key Features

- **Self-Healing Loop:** Analyzes failed traces from Arize Phoenix to understand processing errors and update user preferences for future accuracy.
- **Inbox Intelligence:** Generates weekly "Inbox Health" and "Lifecycle" reports using Gemini 3.5 Flash.
- **HITL Learning:** Processes "Delete & Learn" (Human-In-The-Loop) actions to convert user corrections into persistent semantic rules.
- **Cross-Agent Orchestration:** Standardized `/mcp/call` endpoint allowing other agents (like the Smart Email Manager) to delegate specialized tasks via REST.
- **Enterprise Security:** Native Vertex AI integration for keyless authentication via Cloud Run Service Accounts.

## 🛠 Tech Stack

- **Framework:** FastAPI
- **Model:** Gemini 3.5 Flash (via Vertex AI)
- **Vectors:** Voyage AI (`voyage-3`)
- **Database:** MongoDB Atlas
- **Observability:** Arize Phoenix
- **Orchestration:** MCP (Model Context Protocol) via `FastMCP`

## 📡 API Endpoints

- `POST /mcp/call`: standardized tool execution (Proxy).
- `GET /api/verify-sam`: Dedicated health and infrastructure diagnostic check.
- `GET /`: Status check.

## Screenshots

| Home Menu | Weekly Learning Report |
| :---: | :---: |
| ![Home Menu](screenshots/1.Self_Arizeing_Home_Menu.png) | ![Weekly Learning Report](screenshots/2.Self_Arizeing_Weekly_Report_of_Agent_Learning.png) |
| **Mail-Specific Actions** | **Delete-and-Learn Action** |
| ![Mail-Specific Actions](screenshots/3.Self_Arizeing_Mail-Specific_Learning_Actions.png) | ![Delete-and-Learn Action](screenshots/4.Self_Arizeing_Delete-and-Learn_Action.png) |

## 📦 Deployment

SAM is designed to run on **Google Cloud Run**. 

### **Windows (PowerShell)**
From the `agents/self-arizeing-manager` directory:
```powershell
powershell.exe -File deploy/deploy_sam.ps1
```

### **Linux/macOS (Bash)**
From the `agents/self-arizeing-manager` directory:
```bash
chmod +x deploy/deploy_sam.sh
./deploy/deploy_sam.sh
```

## Architecture

![Architecture](self-arizeing-manager-agent-architecture.jpg)

---
*Built for the Google Rapid Agent Hackathon.*
