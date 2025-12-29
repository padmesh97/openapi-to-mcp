
# openapi-to-mcp

This is a streamlit app which reads openapi specs(JSON and YAML both supported) and spawns a MCP server.

The MCP server maps all the REST endpoints as MCP Tools.




## Run Locally

Clone the project

```bash
  git clone https://github.com/padmesh97/openapi-to-mcp.git
```

Go to the project directory

```bash
  cd ../path/to/openapi-to-mcp
```

Create python virtual env

```bash
  python -m venv venv
```
```bash
  source venv/bin/activate
```
Install dependencies

```bash
  pip install -r requirements.txt
```

Start the server

```bash
  streamlit run app.py
```

