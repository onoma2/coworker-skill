#!/usr/bin/env bash
# Coworker Skill Ecosystem - Universal Installer
# Works on Mac, Linux, and Windows (via Git Bash/WSL).

set -euo pipefail

# 1. Detect Environment
OS_TYPE="$(uname -s)"
case "$OS_TYPE" in
    Darwin*)  SKILLS_DIR="$HOME/.gemini/skills" ;;
    Linux*)   SKILLS_DIR="$HOME/.gemini/skills" ;;
    MINGW*)   SKILLS_DIR="$HOME/.gemini/skills" ;;
    *)        SKILLS_DIR="$HOME/.gemini/skills" ;;
esac

echo "=== Coworker Installer ==="
echo "Detected OS: $OS_TYPE"

# 2. Install Skills
echo "Installing skills to $SKILLS_DIR..."
mkdir -p "$SKILLS_DIR"
cp -r DROP_TO_SKILLS_FOLDER/* "$SKILLS_DIR/"

# 3. Setup Universal 'coworker' Command
COWORKER_SRC="$SKILLS_DIR/coworker-main/scripts/coworker.py"

# On Windows (MINGW), we create a .bat or .sh wrapper
if [[ "$OS_TYPE" == MINGW* ]]; then
    BIN_DIR="/c/Windows/System32" # Or local user path
    echo "Windows detected. Use 'python \"$COWORKER_SRC\"' to run coworker, or add the scripts folder to your PATH."
else
    BIN_DIR="/usr/local/bin"
    WRAPPER_PATH="$BIN_DIR/coworker"
    
    echo "Setting up universal 'coworker' command in $BIN_DIR..."
    cat << EOF > ./coworker_wrapper
#!/usr/bin/env bash
python3 "$COWORKER_SRC" "\$@"
EOF
    chmod +x ./coworker_wrapper
    
    if [ -w "$BIN_DIR" ]; then
        mv ./coworker_wrapper "$WRAPPER_PATH"
    else
        echo "Warning: $BIN_DIR is not writable. Installing to $HOME/.local/bin..."
        mkdir -p "$HOME/.local/bin"
        mv ./coworker_wrapper "$HOME/.local/bin/coworker"
        echo "Please ensure $HOME/.local/bin is in your PATH."
    fi
fi

echo "=== Installation Complete ==="
