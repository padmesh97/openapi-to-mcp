import streamlit as st
import json
import yaml
import threading
import time
import asyncio
from openapi_spec_validator import validate_spec
from openapi_spec_validator.validation.exceptions import OpenAPIValidationError
from fastmcp import FastMCP
import httpx
import socket

MCP_HOST = "127.0.0.1"
MCP_PORT = 3333
MCP_ENDPOINT = "/sse"

# ------------------------------
# Streamlit Page Config
# ------------------------------
st.set_page_config(
    page_title="OpenAPI → MCP Server",
    layout="wide"
)

st.title("OpenAPI → MCP Server Generator")
st.caption("Upload an OpenAPI spec, explore it, and spin up an MCP server.")

# ------------------------------
# Session State
# ------------------------------
if "openapi_spec" not in st.session_state:
    st.session_state.openapi_spec = None

if "mcp_server_running" not in st.session_state:
    st.session_state.mcp_server_running = False

if "server_error" not in st.session_state:
    st.session_state.server_error = None

# ------------------------------
# Helpers
# ------------------------------
def load_openapi(file):
    raw = file.read()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return yaml.safe_load(raw)

def check_port_available(host, port):
    """Check if a port is available"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            result = s.connect_ex((host, port))
            return result != 0  # Port is available if connection fails
    except:
        return False

def check_server_running(host, port, path):
    """Check if server is actually responding"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(2)
            result = s.connect_ex((host, port))
            return result == 0  # Server is running if connection succeeds
    except:
        return False

def start_mcp_server(openapi_spec):
    """Run MCP server in background thread"""
    try:
        # Create new event loop for this thread
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        client = httpx.AsyncClient(base_url="http://localhost/synflow/synflow_be/index.php")

        mcp = FastMCP.from_openapi(
            openapi_spec=openapi_spec,
            client=client,
            name="openapi-mcp-server"
        )

        # Run the server (this blocks)
        mcp.run(transport="sse", host=MCP_HOST, port=MCP_PORT)

    except Exception as e:
        st.session_state.server_error = str(e)
        st.session_state.mcp_server_running = False
        print(f"MCP server error: {e}")

# ------------------------------
# File Upload
# ------------------------------
uploaded_file = st.file_uploader(
    "Upload OpenAPI spec (JSON or YAML)",
    type=["json", "yaml", "yml"]
)

if uploaded_file:
    try:
        spec = load_openapi(uploaded_file)
        validate_spec(spec)

        st.session_state.openapi_spec = spec
        st.success("OpenAPI specification is valid ✔")

    except OpenAPIValidationError as e:
        st.session_state.openapi_spec = None
        st.error(f"Invalid OpenAPI specification: {e}")

    except Exception as e:
        st.session_state.openapi_spec = None
        st.error(f"Failed to parse file: {e}")

# ------------------------------
# Swagger-like Explorer (Read-Only)
# ------------------------------
if st.session_state.openapi_spec:
    st.subheader("API Explorer")

    paths = st.session_state.openapi_spec.get("paths", {})

    for path, methods in paths.items():
        with st.expander(path, expanded=False):
            for method, details in methods.items():
                st.markdown(f"### `{method.upper()}`")

                col1, col2 = st.columns(2)

                with col1:
                    st.markdown("**Summary**")
                    st.write(details.get("summary", "—"))

                    st.markdown("**Description**")
                    st.write(details.get("description", "—"))

                with col2:
                    st.markdown("**Parameters**")
                    st.json(details.get("parameters", []))

                st.markdown("**Responses**")
                st.json(details.get("responses", {}))

                st.divider()

# ------------------------------
# MCP Server Controls
# ------------------------------
st.subheader("MCP Server")

if st.session_state.openapi_spec:
    # Show any server errors
    if st.session_state.server_error:
        st.error(f"Server Error: {st.session_state.server_error}")
    
    # Check current server status
    server_actually_running = check_server_running(MCP_HOST, MCP_PORT, MCP_ENDPOINT)
    
    if server_actually_running:
        st.success(f"✅ MCP server is running on http://{MCP_HOST}:{MCP_PORT}{MCP_ENDPOINT}")
        
        # Test connection button
        if st.button("🔍 Test Connection"):
            try:
                import requests
                response = requests.get(f"http://{MCP_HOST}:{MCP_PORT}{MCP_ENDPOINT}", timeout=5)
                st.info(f"Server responded with status: {response.status_code}")
            except Exception as e:
                st.error(f"Connection test failed: {e}")
        
        st.caption("Restart the app to stop the server.")

        # ------------------------------
        # MCP Connection Details
        # ------------------------------
        st.subheader("MCP Connection Details")

        mcp_url = f"http://{MCP_HOST}:{MCP_PORT}{MCP_ENDPOINT}"

        st.code(mcp_url, language="text")

        st.markdown("**Use this endpoint for MCP-compatible clients.**")

        # ------------------------------
        # Claude Desktop Configuration
        # ------------------------------
        claude_config = {
            "mcpServers": {
                "openapi-mcp-server": {
                    "url": mcp_url
                }
            }
        }

        st.subheader("Claude Desktop Configuration")

        st.json(claude_config)

        st.download_button(
            label="⬇ Download claude_desktop_config.json",
            data=json.dumps(claude_config, indent=2),
            file_name="claude_desktop_config.json",
            mime="application/json"
        )

        
    else:

        # ------------------------------
        # Start MCP Server
        # ------------------------------
        
        # Check if port is available
        if not check_port_available(MCP_HOST, MCP_PORT):
            st.warning(f"⚠️ Port {MCP_PORT} appears to be in use. Choose a different port or stop the existing service.")
        
        if st.button("🚀 Start MCP Server"):
            if not check_port_available(MCP_HOST, MCP_PORT):
                st.error(f"Port {MCP_PORT} is already in use!")
            else:
                try:
                    st.session_state.server_error = None
                    
                    thread = threading.Thread(
                        target=start_mcp_server,
                        args=(st.session_state.openapi_spec,),
                        daemon=True
                    )
                    thread.start()

                    # Wait for server to start
                    max_wait = 5  # seconds
                    start_time = time.time()
                    
                    with st.spinner("Starting MCP server..."):
                        while time.time() - start_time < max_wait:
                            if check_server_running(MCP_HOST, MCP_PORT, MCP_ENDPOINT):
                                st.session_state.mcp_server_running = True
                                st.success("MCP server started successfully! ✅")
                                time.sleep(0.5)
                                st.rerun()
                                break
                            time.sleep(0.5)
                        else:
                            st.error("Server failed to start within timeout period")
                            if st.session_state.server_error:
                                st.error(f"Error: {st.session_state.server_error}")

                except Exception as e:
                    st.error(f"Failed to start MCP server: {e}")

else:
    st.info("Upload a valid OpenAPI spec to enable MCP server controls.")