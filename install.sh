#!/bin/bash

# Install streamyard-align script to ~/.local/bin

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="$HOME/.local/bin"

# Create install directory if it doesn't exist
mkdir -p "$INSTALL_DIR"

# Create symlink
ln -sf "$SCRIPT_DIR/align_videos.py" "$INSTALL_DIR/streamyard-align"

echo "✓ Installed streamyard-align to $INSTALL_DIR"
echo "Make sure $INSTALL_DIR is in your PATH"
echo ""
echo "Usage:"
echo "  streamyard-align *-StreamYard.mp4"
echo "  streamyard-align /path/to/videos/*-StreamYard.mp4"
