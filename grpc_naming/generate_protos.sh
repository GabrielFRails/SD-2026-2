#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

mkdir -p "${SCRIPT_DIR}/generated"
touch "${SCRIPT_DIR}/generated/__init__.py"

"${PYTHON_BIN}" -m grpc_tools.protoc \
    -I "${SCRIPT_DIR}/protos" \
    --python_out="${SCRIPT_DIR}/generated" \
    --grpc_python_out="${SCRIPT_DIR}/generated" \
    "${SCRIPT_DIR}/protos/SimpleNamingService.proto" \
    "${SCRIPT_DIR}/protos/UnitConverterService.proto" \
    "${SCRIPT_DIR}/protos/CalculatorService.proto"

echo "Stubs gRPC gerados em ${SCRIPT_DIR}/generated"
