#!/bin/bash
# ProdHelp Setup Script for Linux/macOS
# Run: chmod +x setup.sh && ./setup.sh

set -e

echo -e "\033[36mSetting up ProdHelp MCP Server...\033[0m"

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo -e "\033[31mError: Python 3 is not installed\033[0m"
    echo -e "\033[33mPlease install Python 3.10+ from https://python.org\033[0m"
    exit 1
fi

PYTHON_VER=$(python3 --version)
echo -e "\033[32mFound $PYTHON_VER\033[0m"

# Create virtual environment
VENV_PATH=".venv"
if [ -d "$VENV_PATH" ]; then
    echo -e "\033[33mVirtual environment already exists at $VENV_PATH\033[0m"
    read -p "Do you want to recreate it? (y/N): " response
    if [[ "$response" =~ ^[Yy]$ ]]; then
        echo -e "\033[33mRemoving existing virtual environment...\033[0m"
        rm -rf "$VENV_PATH"
    else
        echo -e "\033[32mUsing existing virtual environment\033[0m"
    fi
fi

if [ ! -d "$VENV_PATH" ]; then
    echo -e "\033[36mCreating virtual environment...\033[0m"
    python3 -m venv "$VENV_PATH"
    echo -e "\033[32mVirtual environment created at $VENV_PATH\033[0m"
fi

# Activate virtual environment
echo -e "\033[36mActivating virtual environment...\033[0m"
source "$VENV_PATH/bin/activate"

# Upgrade pip
echo -e "\033[36mUpgrading pip...\033[0m"
python -m pip install --upgrade pip

# Install the package in editable mode
echo -e "\033[36mInstalling prodhelp and dependencies...\033[0m"
pip install -e ".[dev]"

echo ""
echo -e "\033[32m========================================\033[0m"
echo -e "\033[32mSetup complete!\033[0m"
echo -e "\033[32m========================================\033[0m"
echo ""
echo -e "\033[36mTo activate the virtual environment, run:\033[0m"
echo "  source .venv/bin/activate"
echo ""
echo -e "\033[36mTo run the MCP server:\033[0m"
echo "  python -m src.server"
echo ""
echo -e "\033[36mTo run tests:\033[0m"
echo "  pytest"
echo ""
echo -e "\033[33mDon't forget to set environment variables:\033[0m"
echo "  export NEW_RELIC_API_KEY=your-key"
echo "  export NEW_RELIC_ACCOUNT_ID=your-account"
echo "  export SPLUNK_HOST=splunk.example.com"
echo "  export SPLUNK_TOKEN=your-token"
echo "  export KUBECONFIG=~/.kube/config"
