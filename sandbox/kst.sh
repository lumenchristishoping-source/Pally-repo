#!/usr/bin/env bash
export KAGGLE_API_TOKEN="$KAGGLE_KEY"
unset KAGGLE_KEY
kaggle kernels status nnajilumenchristi/dream || true
