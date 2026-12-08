# Claude Code + Grok MCP Server Setup Script for Windows
# Usage: .\setup.ps1 -ApiKey "YOUR_XAI_API_KEY"
# Installs with 'user' scope (available in all your projects)

param(
    [Parameter(Mandatory=$true)]
    [string]$ApiKey
)

$ErrorActionPreference = "Stop"

Write-Host "Claude Code + Grok MCP Server Setup" -ForegroundColor Blue
Write-Host ""

# Check Python version
Write-Host "Checking requirements..." -ForegroundColor Yellow
try {
    $pythonVersion = python --version 2>&1
    if ($pythonVersion -match "Python (\d+)\.(\d+)") {
        $major = [int]$Matches[1]
        $minor = [int]$Matches[2]
        if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 10)) {
            Write-Host "Python 3.10+ is required. Found: $pythonVersion" -ForegroundColor Red
            exit 1
        }
        Write-Host "Python $major.$minor found" -ForegroundColor Green
    }
} catch {
    Write-Host "Python is not installed or not in PATH" -ForegroundColor Red
    exit 1
}

# Check Claude Code CLI
try {
    $claudeVersion = claude --version 2>&1
    Write-Host "Claude Code CLI found" -ForegroundColor Green
} catch {
    Write-Host "Claude Code CLI not found. Please install it first:" -ForegroundColor Red
    Write-Host "npm install -g @anthropic-ai/claude-code" -ForegroundColor Yellow
    exit 1
}

# Get the directory where this script is located
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$serverPath = Join-Path $scriptDir "server.py"

# Install Python dependencies
Write-Host ""
Write-Host "Installing Python dependencies..." -ForegroundColor Yellow
pip install -r (Join-Path $scriptDir "requirements.txt") --quiet

# Remove any existing MCP configuration
Write-Host ""
Write-Host "Configuring Claude Code..." -ForegroundColor Yellow
try {
    claude mcp remove Grok 2>$null
} catch {
    # Ignore if not exists
}

# Add MCP server with user scope and API key as environment variable
claude mcp add -s user -t stdio Grok python $serverPath -e "XAI_API_KEY=$ApiKey"

Write-Host ""
Write-Host "Setup complete!" -ForegroundColor Green
Write-Host ""
Write-Host "You can now use Grok in Claude Code from any directory!" -ForegroundColor Cyan
Write-Host ""
Write-Host "IMPORTANT: Restart Claude Code for changes to take effect." -ForegroundColor Yellow
Write-Host ""
Write-Host "Available tools (21):" -ForegroundColor White
Write-Host "  - ask              - General questions (web/X search, files, Collections, remote MCP)" -ForegroundColor Gray
Write-Host "  - code_review      - Code analysis" -ForegroundColor Gray
Write-Host "  - brainstorm       - Creative ideation" -ForegroundColor Gray
Write-Host "  - search_web       - Web search with citations" -ForegroundColor Gray
Write-Host "  - search_x         - X/Twitter search" -ForegroundColor Gray
Write-Host "  - run_code         - Python code execution" -ForegroundColor Gray
Write-Host "  - upload_file      - File analysis" -ForegroundColor Gray
Write-Host "  - generate_image   - Image generation" -ForegroundColor Gray
Write-Host "  - edit_image       - Image editing (up to 5 source images)" -ForegroundColor Gray
Write-Host "  - generate_video   - Video generation (text/image/reference-to-video)" -ForegroundColor Gray
Write-Host "  - edit_video       - Video editing" -ForegroundColor Gray
Write-Host "  - extend_video     - Video extension" -ForegroundColor Gray
Write-Host "  - analyze_image    - Image analysis (vision)" -ForegroundColor Gray
Write-Host "  - text_to_speech   - Text-to-speech (28 built-in voices)" -ForegroundColor Gray
Write-Host "  - speech_to_text   - Speech-to-text transcription" -ForegroundColor Gray
Write-Host "  - list_voices      - List built-in and cloned voices" -ForegroundColor Gray
Write-Host "  - create_voice     - Voice cloning" -ForegroundColor Gray
Write-Host "  - delete_voice     - Delete a cloned voice" -ForegroundColor Gray
Write-Host "  - chat             - Multi-turn conversations" -ForegroundColor Gray
Write-Host "  - list_sessions    - List active chat sessions" -ForegroundColor Gray
Write-Host "  - end_session      - End a chat session" -ForegroundColor Gray
Write-Host ""
Write-Host "To change the default model, run:" -ForegroundColor Gray
Write-Host "  python $serverPath config --list-models" -ForegroundColor Gray
Write-Host "  python $serverPath config --model grok-4.7" -ForegroundColor Gray
