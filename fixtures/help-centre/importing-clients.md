---
title: Importing clients from a CSV file
area: account
updated: 2025-01-19
---
# Importing clients from a CSV file

Go to Clients > Import and upload a CSV file.

## File requirements

Each file can have up to 5,000 rows. The name and email columns are required. Optional columns are phone, address, currency, tax ID and payment terms. The file must be UTF-8 encoded.

## Duplicates

If a row has the same email as an existing client, Ledgerly updates that client instead of creating a new one.

## Errors

Rows with errors are skipped. After the import you can download an error report that lists each skipped row and the reason.
