#!/bin/bash
# Build script for Unified IPsec Agent PKG installer

set -e

echo "=============================================="
echo "Building Unified IPsec Agent PKG installer..."
echo "=============================================="

VERSION="1.0.0"
IDENTIFIER="com.unified.ipsec.agent"
PKG_NAME="UnifiedIPsecAgent-${VERSION}.pkg"

# Create temporary build directory
BUILD_DIR="$(pwd)/build"
PAYLOAD_DIR="${BUILD_DIR}/payload"
SCRIPTS_DIR="${BUILD_DIR}/scripts"

echo "🧹 Cleaning old build..."
rm -rf "${BUILD_DIR}"
mkdir -p "${PAYLOAD_DIR}/tmp/unified-ipsec"
mkdir -p "${SCRIPTS_DIR}"

echo "📦 Copying agent files..."
# Copy agent
cp src/ipsec_agent_macos.py "${PAYLOAD_DIR}/tmp/unified-ipsec/"

echo "📝 Copying installation scripts..."
# Copy scripts
cp scripts/postinstall "${SCRIPTS_DIR}/"
chmod +x "${SCRIPTS_DIR}/postinstall"

echo "🔨 Building component package..."
# Build component package
pkgbuild \
    --root "${PAYLOAD_DIR}" \
    --scripts "${SCRIPTS_DIR}" \
    --identifier "${IDENTIFIER}" \
    --version "${VERSION}" \
    --install-location / \
    "${BUILD_DIR}/component.pkg"

echo "🎁 Building product package..."
# Build product package (simple version without GUI customization)
productbuild \
    --identifier "${IDENTIFIER}" \
    --version "${VERSION}" \
    --package "${BUILD_DIR}/component.pkg" \
    "${PKG_NAME}"

echo ""
echo "=============================================="
echo "✅ PKG installer created successfully!"
echo "=============================================="
echo ""
echo "📦 Package: ${PKG_NAME}"
echo "📏 Size: $(du -h "${PKG_NAME}" | cut -f1)"
echo ""
echo "To install:"
echo "  sudo installer -pkg ${PKG_NAME} -target /"
echo ""
echo "Or double-click the PKG file to use GUI installer"
echo "=============================================="
