import asyncio
from typing import Optional
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters, Tool
from mcp.client.stdio import stdio_client
from google.genai import types, Client
from dotenv import load_dotenv
import os
import json

load_dotenv()

# Claude model constant
GEMINI_MODEL = "gemini-2.5-flash-lite"

class MCPClient:
    def __init__(self):
        self.session: Optional[ClientSession] = None
        self.exit_stack = AsyncExitStack()
        self._client: Client | None = None
        self.tools: Optional[list[Tool]] =  None

    @property
    def client(self) -> Client:
        """Lazy-initialize GEMINI client when needed"""
        if self._client is None:
            self._client = Client(api_key=os.getenv("GEMINI_API_KEY"))
        return self._client

    async def connect_to_server(self, server_script_path: str):
        """Connect to an MCP server

        Args:
            server_script_path: Path to the server script (.py)
        """
        
        is_python = server_script_path.endswith('.py')
        
        if not is_python:
            raise ValueError('Server script must be a .py file')
        
        server_param = StdioServerParameters(
            command='python',
            args=[server_script_path],
            env=None
        )
        
        stdio_transport = await self.exit_stack.enter_async_context(stdio_client(server_param))
        self.stdio, self.write = stdio_transport
        self.session = await self.exit_stack.enter_async_context(ClientSession(self.stdio, self.write))
        
        await self.session.initialize()
        
        # Fetch list of tools
        response = await self.session.list_tools()
        
        tools = response.tools
        print('\nConnected with with tool name: ', [tool.name for tool in tools])
        
    async def process_query(self, query: str) -> str:
        """Process a query using Claude and available tools"""
        mcp_tools = await self.session.list_tools()

        tools = [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name=tool.name,
                        description=tool.description,
                        parameters=tool.inputSchema
                    )
                ]
            )
            for tool in mcp_tools.tools
        ]

        response = self.client.models.generate_content(
            model=GEMINI_MODEL,
            contents=query,
            config=types.GenerateContentConfig(
                tools=tools,
                temperature=0,
                tool_config=types.ToolConfig(
                    function_calling_config=types.FunctionCallingConfig(
                        mode="ANY"
                    )
                )
            ),
        )

        function_call = None

        for part in response.candidates[0].content.parts:
            if part.function_call:
                function_call = part.function_call
                break

        if not function_call:
            print(response.text)
            return

        result = await self.session.call_tool(
            function_call.name,
            arguments=dict(function_call.args)
        )

        tool_result = result.content[0].text

        final_response = self.client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[
                types.Content(role="user", parts=[types.Part(text=query)]),
                types.Content(role="model", parts=[types.Part.from_function_response(name= function_call.name, response={ "result": tool_result })]),
            ],
        )
        
        return final_response.text

    
    async def chat_loop(self):
        """Run an interactive chat loop"""
        print("\nMCP Client Started!")
        print("Type your queries or 'quit' to exit.")

        while True:
            try:
                query = input("\nQuery: ").strip()

                if query.lower() == 'quit':
                    break

                response = await self.process_query(query)
                print("\n" + response)

            except Exception as e:
                print(f"\nError: {str(e)}")

    async def cleanup(self):
        """Clean up resources"""
        await self.exit_stack.aclose()
        

async def main():
    if len(sys.argv) < 2:
        print("Usage: python client.py <server_script.py>")
        sys.exit(1)
    
    client = MCPClient()
    
    try:
        await client.connect_to_server(sys.argv[1])
        
        # Check if we have a valid API key to continue
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            print("\nNo GEMINI_API_KEY found. To query these tools with Claude, set your API key:")
            print("  export GEMINI_API_KEY=your-api-key-here")
            return
        
        await client.chat_loop()
    finally:
        await client.cleanup()
        

if __name__ == '__main__':
    import sys
    asyncio.run(main())