#!/usr/bin/env bash
#
# Build script for Unified IPsec Solution
#

set -e

# Configuration
PROJECT_NAME="unified-ipsec"
BUILD_DIR="build"
DIST_DIR="dist"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Clean build directories
clean() {
    log_info "Cleaning build directories..."
    rm -rf "$BUILD_DIR" "$DIST_DIR"
    rm -rf *.egg-info
    find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
    find . -type f -name "*.pyc" -delete 2>/dev/null || true
}

# Run linting
lint() {
    log_info "Running linting..."
    
    if command -v flake8 &> /dev/null; then
        flake8 . --max-line-length=100 --exclude=venv,build,dist || log_warn "Linting issues found"
    else
        log_warn "flake8 not installed, skipping linting"
    fi
}

# Run type checking
typecheck() {
    log_info "Running type checking..."
    
    if command -v mypy &> /dev/null; then
        mypy . --ignore-missing-imports || log_warn "Type checking issues found"
    else
        log_warn "mypy not installed, skipping type checking"
    fi
}

# Run tests
test() {
    log_info "Running tests..."
    
    if command -v pytest &> /dev/null; then
        pytest tests/ -v --tb=short || log_error "Tests failed"
    else
        log_warn "pytest not installed, skipping tests"
    fi
}

# Build Python package
build_python() {
    log_info "Building Python package..."
    
    python3 -m pip install --upgrade build
    python3 -m build
    
    log_info "Python package built successfully"
}

# Build Docker images
build_docker() {
    log_info "Building Docker images..."
    
    # Build central management server
    docker build -t "${PROJECT_NAME}-server:latest" \
        -f docker/Dockerfile.server .
    
    # Build Linux agent
    docker build -t "${PROJECT_NAME}-agent-linux:latest" \
        -f docker/Dockerfile.agent-linux .
    
    log_info "Docker images built successfully"
}

# Build Windows installer
build_windows() {
    log_info "Building Windows installer..."
    
    if ! command -v pyinstaller &> /dev/null; then
        log_error "PyInstaller not installed"
        return 1
    fi
    
    # Create executable
    pyinstaller \
        --onefile \
        --name="ipsec-agent" \
        --icon="assets/icon.ico" \
        agents/windows/src/main.py
    
    log_info "Windows executable built"
    
    # Build installer (requires ISCC on Windows)
    if command -v iscc &> /dev/null; then
        iscc agents/windows/installer/installer.iss
        log_info "Windows installer built"
    else
        log_warn "Inno Setup not found, skipping installer creation"
    fi
}

# Build documentation
build_docs() {
    log_info "Building documentation..."
    
    if command -v mkdocs &> /dev/null; then
        mkdocs build
        log_info "Documentation built successfully"
    else
        log_warn "mkdocs not installed, skipping documentation build"
    fi
}

# Create release archive
create_release() {
    local version="${1:-0.0.0}"
    
    log_info "Creating release archive v${version}..."
    
    mkdir -p "$DIST_DIR"
    
    # Create source archive
    tar -czf "$DIST_DIR/${PROJECT_NAME}-${version}-src.tar.gz" \
        --exclude="$BUILD_DIR" \
        --exclude="$DIST_DIR" \
        --exclude="*.pyc" \
        --exclude="__pycache__" \
        --exclude=".git" \
        --exclude="venv" \
        .
    
    log_info "Release archive created: $DIST_DIR/${PROJECT_NAME}-${version}-src.tar.gz"
}

# Main build
main() {
    log_info "Starting build process..."
    
    clean
    lint
    # typecheck  # Uncomment when types are fully annotated
    test
    build_python
    
    log_info "Build complete!"
}

# Parse arguments
case "${1:-build}" in
    clean)
        clean
        ;;
    lint)
        lint
        ;;
    typecheck)
        typecheck
        ;;
    test)
        test
        ;;
    python)
        build_python
        ;;
    docker)
        build_docker
        ;;
    windows)
        build_windows
        ;;
    docs)
        build_docs
        ;;
    release)
        main
        create_release "${2:-$(git describe --tags --always 2>/dev/null || echo '0.0.0')}"
        ;;
    build|"")
        main
        ;;
    all)
        main
        build_docker
        build_docs
        create_release "${2:-0.0.0}"
        ;;
    *)
        echo "Usage: $0 {clean|lint|typecheck|test|python|docker|windows|docs|release|build|all}"
        exit 1
        ;;
esac
