import phoenix as px
from phoenix.trace.dsl import SpanQuery
from mcp.server.fastmcp import FastMCP
from config import settings
import json
import pandas as pd
from datetime import datetime, timedelta, timezone

# Initialize FastMCP for Phoenix Operations
mcp = FastMCP("PhoenixInspector")

def get_phoenix_client():
    """Returns a Phoenix Client instance."""
    return px.Client(endpoint=settings.PHOENIX_COLLECTOR_ENDPOINT)

@mcp.tool()
def pull_failed_traces(project_name: str = "default", lookback_minutes: int = 60) -> str:
    """
    Queries Arize Phoenix for spans that have a status_code of 'ERROR'.
    
    Args:
        project_name (str): The name of the Phoenix project to query.
        lookback_minutes (int): How many minutes back to look for errors.
        
    Returns:
        str: A JSON string containing a list of failed trace summaries.
    """
    try:
        client = get_phoenix_client()
        
        # Define the query for failed spans
        query = SpanQuery().where("status_code == 'ERROR'")
        
        # Set time range
        start_time = datetime.now(timezone.utc) - timedelta(minutes=lookback_minutes)
        
        # Execute query
        failed_spans_df = client.query_spans(query, project_name=project_name, start_time=start_time)
        
        if failed_spans_df.empty:
            return "No failed traces found in the specified period."
            
        # Format results for the LLM Judge
        results = []
        # Get unique trace IDs
        trace_ids = failed_spans_df.index.get_level_values("trace_id").unique()
        
        for tid in trace_ids:
            # Get spans for this specific trace
            trace_spans = failed_spans_df.xs(tid, level="trace_id")
            # Get the first error span to summarize
            error_msg = trace_spans["status_message"].iloc[0] if "status_message" in trace_spans.columns else "Unknown Error"
            
            results.append({
                "trace_id": tid,
                "timestamp": trace_spans.index.get_level_values("start_time")[0].isoformat(),
                "error_summary": str(error_msg)[:200]
            })
            
        return json.dumps(results, indent=2)
    except Exception as e:
        return f"Error pulling failed traces: {str(e)}"

@mcp.tool()
def get_trace_details(trace_id: str) -> str:
    """
    Fetches full inputs, outputs, and metadata for a specific trace.
    Used by the Judge to understand the context of a failure.
    """
    try:
        client = get_phoenix_client()
        # Get all spans for this trace
        spans_df = client.get_spans_dataframe(filter_condition=f"trace_id == '{trace_id}'")
        
        if spans_df.empty:
            return f"Trace ID {trace_id} not found."
            
        # Focus on input/output/error attributes
        # Converting to dict for JSON serialization
        trace_data = spans_df.to_dict(orient="records")
        return json.dumps(trace_data, indent=2, default=str)
    except Exception as e:
        return f"Error fetching trace details: {str(e)}"
