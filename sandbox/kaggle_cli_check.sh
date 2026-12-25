#!/usr/bin/env bash
set -x
mkdir -p ~/.kaggle
printf '{"username":"%s","key":"%s"}' "$KAGGLE_USERNAME" "$KAGGLE_KEY" > ~/.kaggle/kaggle.json
chmod 600 ~/.kaggle/kaggle.json
kaggle kernels list --user "$KAGGLE_USERNAME" --page-size 20 || true
echo ----
kaggle kernels status nnajilumenchristi/dream || true
echo ----
kaggle kernels files nnajilumenchristi/dream || true
