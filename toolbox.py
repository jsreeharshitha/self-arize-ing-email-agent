import os
import json
import vertexai
from vertexai.generative_models import GenerativeModel
from config import settings
from tools.phoenix_mcp import pull_failed_traces, get_trace_details
from tools.mongodb_mcp import update_user_preference, get_user_preferences
from tools.embedding_tool import generate_embedding
from datetime import datetime, timezone
from db.mongo_client import get_collection

# --- INITIALIZE GEMINI (VERTEX AI NATIVE) ---
def get_judge_model():
    """Initializes the Gemini 3.5-flash model via Vertex AI for keyless GCP auth."""
    project_id = os.getenv("PROJECT_ID", "grah-2026")
    # Align with SEM: Use 'global' location for gemini-3.5-flash
    vertexai.init(project=project_id, location="global")
    return GenerativeModel("gemini-3.5-flash") 

def analyze_failure_and_update_preferences(user_id: str, trace_id: str):
    """
    The 'LLM-as-a-Judge' Core Logic:
    1. Fetches trace details.
    2. Asks Gemini 3.5 to analyze the failure.
    3. Persists the insight as a User Preference.
    """
    try:
        # 1. Fetch Trace Details
        trace_json = get_trace_details(trace_id)
        if "Error" in trace_json or "not found" in trace_json:
            return f"Trace Error: {trace_json}"

        # 2. Analyze with Gemini
        model = get_judge_model()
        prompt = f"""
        You are an expert AI Observability Judge. Analyze the following execution trace from a Gmail Agent.
        
        TRACE DATA:
        {trace_json}
        
        TASK:
        1. Identify the 'User Intent' (What was the user trying to do?).
        2. Identify the 'Failure Root Cause' (Why did the agent fail or produce a suboptimal result?).
        3. Formulate a 'Semantic Rule' (How should the agent behave in the future to avoid this?).
        4. Extract the 'Sender Domain' if applicable.
        
        OUTPUT FORMAT (Strict JSON):
        {{
            "sender_domain": "@domain.com or 'global'",
            "llm_semantic_note": "A concise, 1-2 sentence rule describing the user preference learned from this failure.",
            "preferred_action": "archive|label|draft|none",
            "confidence_score": 0.0 to 1.0
        }}
        """
        
        response = model.generate_content(prompt)
        # Surgical extraction of JSON from response
        try:
            raw_text = response.text.strip()
            if "```json" in raw_text:
                raw_text = raw_text.split("```json")[1].split("```")[0].strip()
            insight = json.loads(raw_text)
        except:
            return "Failed to parse Gemini insight JSON."

        # 3. Generate Embedding for the Note
        note = insight.get("llm_semantic_note", "No insight generated.")
        embedding = generate_embedding(note)

        # 4. Update MongoDB
        # We use trace_ref as the unique key to prevent overwriting insights from different failures
        pref_doc = {
            "user_id": user_id,
            "sender_domain": insight.get("sender_domain", "global"),
            "llm_semantic_note": note,
            "vector_embedding": embedding,
            "structured_rule": {
                "preferred_action": insight.get("preferred_action", "none")
            },
            "confidence_score": insight.get("confidence_score", 0.7),
            "trace_ref": trace_id,
            "last_updated": datetime.now(timezone.utc).isoformat()
        }

        # Direct DB update to include the vector field
        collection = get_collection(settings.PREFERENCES_COLLECTION)
        collection.update_one(
            {"user_id": user_id, "trace_ref": trace_id}, # Use trace_ref for uniqueness
            {"$set": pref_doc},
            upsert=True
        )

        return f"Successfully processed trace {trace_id}. Insight: {note}"

    except Exception as e:
        print(f"SAM Analyze Error: {str(e)}")
        return f"Error analyzing trace: {str(e)}"

def run_self_arize_loop(user_id: str, project_name: str = "gmail-suite"):
    """
    Workflow Orchestrator:
    Pulls recent failures and processes them to update long-term memory.
    """
    try:
        # 1. Pull failed traces
        failures_json = pull_failed_traces(project_name=project_name, lookback_minutes=1440) # Last 24 hours
        if "No failed traces" in failures_json:
            return "No recent failures found to process."
            
        failures = json.loads(failures_json)
        results = []
        
        # 2. Process each failure (Cap at 5 to prevent loop timeouts)
        for fail in failures[:5]:
            trace_id = fail.get("trace_id")
            res = analyze_failure_and_update_preferences(user_id, trace_id)
            results.append(res)
            
        return f"Self-Arize Loop Complete. Results: {json.dumps(results, indent=2)}"

    except Exception as e:
        return f"Error in Self-Arize Loop: {str(e)}"

def report_hitl_action(user_id: str, message_id: str, action: str, reason: str = ""):
    """
    Captures a Human-In-The-Loop action (Delete, Archive, Unsubscribe).
    Translates the action + reason into a semantic preference rule.
    """
    try:
        # 1. Fetch email snippet to provide context to Gemini
        from db.mongo_client import get_collection
        email_collection = get_collection("EmailData")
        email = email_collection.find_one({"message_id": message_id})
        snippet = email.get("snippet", "No content found") if email else "Unknown email context"
        sender_domain = email.get("sender", "global").split("@")[-1] if email and "@" in email.get("sender", "") else "global"

        # 2. Ask Gemini to formulate the rule
        model = get_judge_model()
        prompt = f"""
        User performed a '{action}' action on an email.
        Reason provided: {reason if reason else 'No explicit reason given.'}
        Email Snippet: {snippet}

        TASK:
        Formulate a 'Semantic Rule' for future behavior.
        The 'preferred_action' must match the user's intent to help future filtering.
        
        OUTPUT FORMAT (Strict JSON):
        {{
            "llm_semantic_note": "A concise rule (e.g., 'User dislikes newsletters about X')",
            "preferred_action": "unsubscribe|archive|delete|label|none",
            "confidence_score": 0.9
        }}
        """
        response = model.generate_content(prompt)
        try:
            raw_text = response.text.strip()
            if "```json" in raw_text:
                raw_text = raw_text.split("```json")[1].split("```")[0].strip()
            insight = json.loads(raw_text)
        except:
            return "Failed to parse HITL insight."

        # 3. Store as Preference
        from tools.mongodb_mcp import update_user_preference
        update_user_preference(
            user_id=user_id,
            message_id=message_id, # Pass the message_id for uniqueness
            sender_domain=sender_domain,
            llm_semantic_note=insight["llm_semantic_note"],
            preferred_action=insight["preferred_action"],
            confidence_score=insight["confidence_score"]
        )

        # 4. Update the email record with the action taken
        email_collection.update_one(
            {"message_id": message_id},
            {"$set": {"action_taken": action}}
        )

        return f"HITL Learned: {insight['llm_semantic_note']}"
    except Exception as e:
        return f"Error in HITL reporting: {str(e)}"

def generate_weekly_summary(user_id: str):
    """
    Analyzes Lifecycle & Access Patterns to draft a proactive 'Warn by Mail' summary.
    Optimized for speed to avoid UI timeouts.
    """
    try:
        from db.mongo_client import get_collection
        email_collection = get_collection("EmailData")
        
        # 1. Gather stats (Limit to 30 for performance)
        # Fix: Query using 'user_email' to match SEM's schema
        emails = list(email_collection.find({"user_email": user_id}).sort("arrival_at", -1).limit(30))
        
        if not emails:
            return f"No email data found yet for {user_id}. The agent is still gathering insights from your inbox."

        patterns = []
        unclassified_count = 0
        for e in emails:
            if e.get("label") == "unclassified":
                unclassified_count += 1
            
            if "lifecycle_read_at" in e and "arrival_at" in e:
                try:
                    patterns.append({
                        "subject": e.get("subject", "No Subject"),
                        "latency": (datetime.fromisoformat(e["lifecycle_read_at"]) - datetime.fromisoformat(e["arrival_at"])).total_seconds() / 3600
                    })
                except:
                    continue

        # 2. Ask Gemini to summarize patterns or recent volume
        model = get_judge_model()
        
        if not patterns:
            # Fallback: Summarize recent activity if no read patterns exist yet
            prompt = f"""
            Analyze this recent activity for {user_id}:
            - Total recent emails: {len(emails)}
            - Unclassified backlog: {unclassified_count}
            - Latest Subjects: {[e.get('subject', 'N/A') for e in emails[:5]]}

            TASK:
            Write a concise 'Inbox Health Insight'. 
            Mention that the agent is currently learning your reading habits.
            Be brief (max 3 sentences).
            """
        else:
            prompt = f"""
            Analyze these email interaction latencies (hours from arrival to read) for {user_id}:
            {json.dumps(patterns[:10])}

            TASK:
            Write a concise 'Weekly Intelligence Insight'.
            If latency is high (>24h), suggest potential auto-archiving.
            Be brief (max 3-4 sentences).
            """
            
        response = model.generate_content(prompt)
        return response.text

    except Exception as e:
        return f"Error generating summary: {str(e)}"
