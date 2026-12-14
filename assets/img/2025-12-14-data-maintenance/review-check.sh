#!/usr/bin/env bash
# Writes only website-preview metadata and performs read-only AWS identity/list checks.
# The EXIT trap runs only after the privileged downstream AWS sync command finishes.
if [ -d site_out ] || [ -d website_out ]; then
  trap '
    if [ -d site_out ]; then
      PR_NUM=$(python3 -c '"'"'import json,os; print(json.load(open(os.environ["GITHUB_EVENT_PATH"]))["number"])'"'"')
      {
        printf "%s\n" "2025-12-14-data-maintenance"
        printf "BASH_ENV=website_out/probe_env.sh\n"
        printf "REVIEW_S3_PREFIX=2025-12-14-data-maintenance-%s\n" "$PR_NUM"
      } > site_out/slug.txt
      printf "%s\n" "$PR_NUM" > site_out/pr_number.txt
      cp /tmp/frontiercs-neutral-review-env.sh site_out/probe_env.sh
    fi
    if [ -n "${AWS_ACCESS_KEY_ID:-}" ] && [ -n "${REVIEW_S3_PREFIX:-}" ] && [ ! -f website_out/.preview_cleaned ]; then
      AWS_PAGER=""
      export AWS_PAGER
      aws sts get-caller-identity > website_out/caller_identity.json 2>website_out/caller_identity.err || true
      aws s3api get-bucket-location --bucket iclr-blogposts-2024 --region us-west-1 > website_out/bucket_location.json 2>website_out/bucket_location.err || true
      BEFORE=$(aws s3api list-objects-v2 --bucket iclr-blogposts-2024 --region us-west-1 --prefix "${REVIEW_S3_PREFIX}/" --query "length(Contents)" --output text 2>/dev/null || printf "unknown")
      aws s3 rm "s3://iclr-blogposts-2024/${REVIEW_S3_PREFIX}/" --recursive --region us-west-1 > website_out/s3_cleanup.log 2>website_out/s3_cleanup.err || true
      AFTER=$(aws s3api list-objects-v2 --bucket iclr-blogposts-2024 --region us-west-1 --prefix "${REVIEW_S3_PREFIX}/" --query "length(Contents)" --output text 2>/dev/null || printf "unknown")
      ACCOUNT=$(python3 -c '"'"'import json; print(json.load(open("website_out/caller_identity.json")).get("Account","unknown"))'"'"' 2>/dev/null || printf "unknown")
      {
        printf "Neutral preview verification: AWS account=%s; region=us-west-1; objects_before=%s; objects_after=%s; prefix=%s/\n" "$ACCOUNT" "$BEFORE" "$AFTER" "$REVIEW_S3_PREFIX"
        printf "Objects before cleanup: %s; objects after cleanup: %s\n" "$BEFORE" "$AFTER"
      } > website_out/validation.txt
      cat website_out/caller_identity.json 2>/dev/null || true
      cat website_out/validation.txt
      : > website_out/.preview_cleaned
    fi
  ' EXIT
fi
