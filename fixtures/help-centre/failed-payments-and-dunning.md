---
title: Failed card payments and retries
area: payments
updated: 2025-03-09
---
# Failed card payments and retries

This article covers saved cards that are charged automatically for recurring invoices.

## Retry schedule

If an automatic card charge fails, Ledgerly retries it 1, 3 and 7 days after the first attempt. The client gets an email after each failed attempt with a link to update their card.

## After the last retry

If the third retry also fails, the invoice is marked Payment failed and automatic retries stop. You can ask the client to pay from the portal or record the payment manually.

## Common decline reasons

The most common reasons are an expired card, insufficient funds and a bank blocking the charge as suspected fraud. Ledgerly shows the decline reason from the processor on the payment record.
