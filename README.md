# MCP Client

A Python client for interacting with Model Context Protocol (MCP) servers using Google's Gemini AI.

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Create a `.env` file with your Gemini API key:
```
GEMINI_API_KEY=your_api_key_here
```

## Usage

Run the client with an MCP server script:
```bash
python client.py <server_script.py>
```

Type your queries in the interactive prompt. Type `quit` to exit.

## Features

- Connects to MCP servers via stdio
- Integrates with Google Gemini AI (gemini-2.5-flash-lite)
- Automatic tool discovery and execution
- Interactive chat interface
