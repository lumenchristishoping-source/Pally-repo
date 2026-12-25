#!/usr/bin/env bash
export KAGGLE_API_TOKEN="$KAGGLE_KEY"
unset KAGGLE_KEY
mkdir -p ~/.kaggle
printf '%s' "$KAGGLE_API_TOKEN" > ~/.kaggle/access_token
chmod 600 ~/.kaggle/access_token
echo '== list'
kaggle kernels list --user "$KAGGLE_USERNAME" --page-size 20 || true
echo '== status'
kaggle kernels status nnajilumenchristi/dream || true
echo '== files'
kaggle kernels files nnajilumenchristi/dream || true
