---
title: API rate limits
area: developers
updated: 2025-04-15
---
# API rate limits

## Limits

Each API key can make 120 requests per minute on Starter and Growth. On the Scale plan the limit is 600 requests per minute per key.

## When you hit the limit

Requests over the limit get an HTTP 429 response with a Retry-After header that tells you how many seconds to wait. Use exponential backoff in your client.

## Bulk endpoints

List endpoints return up to 100 records per page. Use the bulk invoice endpoint to create up to 50 invoices in one request; it counts as one request toward the limit.
