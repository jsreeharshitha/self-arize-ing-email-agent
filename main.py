import os
from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from mcp.server.fastmcp import FastMCP
from telemetry import init_telemetry
from toolbox import run_self_arize_loop, analyze_failure_and_update_preferences
from tools.phoenix_mcp import mcp as phoenix_mcp
from tools.mongodb_mcp import mcp as mongo_mcp
import uvicorn

import os
from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from mcp.server.fastmcp import FastMCP
from telemetry import init_telemetry
from toolbox import run_self_arize_loop, analyze_failure_and_update_preferences
from tools.phoenix_mcp import mcp as phoenix_mcp
from tools.mongodb_mcp import mcp as mongo_mcp
import uvicorn

# --- 1. INITIALIZE FastMCP ---
mcp = FastMCP("SelfArizeingManager")

# Manually register the tools from the sub-modules
@mcp.tool()
def pull_failed_traces(project_name: str = "default", lookback_minutes: int = 60) -> str:
    from tools.phoenix_mcp import pull_failed_traces as pft
    return pft(project_name, lookback_minutes)

@mcp.tool()
def get_trace_details(trace_id: str) -> str:
    from tools.phoenix_mcp import get_trace_details as gtd
    return gtd(trace_id)

@mcp.tool()
def update_user_preference(user_id: str, sender_domain: str, llm_semantic_note: str, preferred_action: str = "none", confidence_score: float = 0.5) -> str:
    from tools.mongodb_mcp import update_user_preference as uup
    return uup(user_id, sender_domain, llm_semantic_note, preferred_action, confidence_score)

@mcp.tool()
def get_user_preferences(user_id: str) -> str:
    from tools.mongodb_mcp import get_user_preferences as gup
    return gup(user_id)

@mcp.tool()
def analyze_failure_and_update_preferences(user_id: str, trace_id: str) -> str:
    from toolbox import analyze_failure_and_update_preferences as afup
    return afup(user_id, trace_id)

@mcp.tool()
def run_self_arize_loop(user_id: str, project_name: str = "gmail-suite") -> str:
    from toolbox import run_self_arize_loop as rsal
    return rsal(user_id, project_name)

@mcp.tool()
def report_hitl_action(user_id: str, message_id: str, action: str, reason: str = "") -> str:
    from toolbox import report_hitl_action as rha
    return rha(user_id, message_id, action, reason)

@mcp.tool()
def generate_weekly_summary(user_id: str) -> str:
    from toolbox import generate_weekly_summary as gws
    return gws(user_id)

# --- 2. INITIALIZE FastAPI ---
app = FastAPI(title="Self-Arizeing Manager Agent")

# Mount the static demo folder
if os.path.exists("demo"):
    app.mount("/demo", StaticFiles(directory="demo", html=True), name="demo")

# --- 3. INITIALIZE TELEMETRY ---
init_telemetry()

@app.post("/mcp/call")
async def call_mcp_tool(request: Request):
    """
    Standardizes tool calling for multi-agent orchestration.
    Allows SEM to delegate tasks to SAM via REST.
    """
    tool_name = "unknown"
    try:
        body = await request.json()
        tool_name = body.get("tool")
        arguments = body.get("arguments", {})
        
        # Discover tool in FastMCP instance
        # We manually map since we are running in a FastAPI context
        tools_map = {
            "pull_failed_traces": pull_failed_traces,
            "get_trace_details": get_trace_details,
            "update_user_preference": update_user_preference,
            "get_user_preferences": get_user_preferences,
            "analyze_failure_and_update_preferences": analyze_failure_and_update_preferences,
            "run_self_arize_loop": run_self_arize_loop,
            "report_hitl_action": report_hitl_action,
            "generate_weekly_summary": generate_weekly_summary
        }

        if tool_name not in tools_map:
            raise HTTPException(status_code=404, detail=f"Tool {tool_name} not found.")
        
        # FastMCP tools are usually sync, but we should handle async if needed
        # In this specific SAM implementation, they are sync.
        result = tools_map[tool_name](**arguments)
        return {"status": "success", "result": result}
    except Exception as e:
        print(f"SAM Tool Execution Error ({tool_name}): {str(e)}")
        # Log full traceback for Internal Server Error diagnostics
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": str(e)}

@app.get("/api/verify-sam")
async def verify_sam_system(project_id: str):
    """
    Diagnostic endpoint for SAM infrastructure.
    """
    results = {
        "database": {"status": "error", "message": "Not tested"},
        "vertex_ai": {"status": "error", "message": "Not tested"}
    }

    # 1. Test MongoDB
    try:
        from db.mongo_client import get_client
        client = get_client()
        client.admin.command('ping', serverSelectionTimeoutMS=2000)
        results["database"] = {"status": "ok", "message": "SAM connected to MongoDB Atlas."}
    except Exception as e:
        results["database"] = {"status": "error", "message": f"DB Connection Failed: {str(e)}"}

    # 2. Test Vertex AI access
    try:
        from toolbox import get_judge_model
        model = get_judge_model()
        # Small lightweight generation test
        response = model.generate_content("ping", generation_config={"max_output_tokens": 1})
        # Robust check: If we have prompt tokens, the API is working and processed our request
        if response.usage_metadata.prompt_token_count > 0:
            results["vertex_ai"] = {"status": "ok", "message": "Gemini 3.5 Flash accessible."}
    except Exception as e:
        results["vertex_ai"] = {"status": "error", "message": f"Vertex AI Error: {str(e)}"}

    return results

@app.get("/api/emails")
async def get_emails():
    """Fetches emails from MongoDB for the SAM Demo UI."""
    from db.mongo_client import get_collection
    try:
        from config import settings
        collection = get_collection(settings.EMAIL_COLLECTION)
        emails_cursor = collection.find(
            {},
            {"subject": 1, "snippet": 1, "label": 1, "message_id": 1, "email_semantic_score": 1, "classification_attempts": 1, "action_taken": 1}
        ).sort("arrival_at", -1).limit(20)
        
        # Convert list of docs and stringify the ObjectId
        results = []
        for doc in emails_cursor:
            # Explicitly include fields even if they might be missing to prevent UI undefined
            doc["id"] = str(doc.pop("_id"))
            doc["subject"] = doc.get("subject", "No Subject")
            doc["snippet"] = doc.get("snippet", "No Snippet")
            doc["label"] = doc.get("label", "Unclassified")
            doc["action_taken"] = doc.get("action_taken", None)
            results.append(doc)
            
        return results
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/")
async def root():
    return {"message": "SAM Agent is active with MCP SSE support."}

# This will be used by 'mcp dev' or standard transport
if __name__ == "__main__":
    # In a real production deployment with Cloud Run, 
    # you might use: mcp.run(transport="sse")
    # Here we'll let the user decide if they want the standalone MCP server or FastAPI.
    # For the tutorial, we'll serve via FastMCP's built-in SSE handler.
    mcp.run(transport="sse")
